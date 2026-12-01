from pathlib import Path
from unittest.mock import MagicMock

import pytest

from launcher import cli, navigator


def test_resolve_key_valid():
    vk, sc, ext = navigator.resolve_key("ENTER")
    assert vk == 0x0D
    assert sc == 0x1C
    assert not ext

    vk, sc, ext = navigator.resolve_key("DOWN")
    assert vk == 0x28
    assert sc == 0x50
    assert ext

    vk, sc, ext = navigator.resolve_key("RIGHT")
    assert vk == 0x27
    assert sc == 0x4D
    assert ext

    vk, sc, ext = navigator.resolve_key("ESC")
    assert vk == 0x1B
    assert sc == 0x01
    assert not ext


def test_resolve_key_invalid():
    with pytest.raises(ValueError, match="Tecla desconhecida"):
        navigator.resolve_key("TECLA_INEXISTENTE_XYZ")


def test_send_key_hardware_invocation(monkeypatch):
    # Mocks Win32 SendInput so running pytest never dispatches real keypresses to the OS
    if navigator._user32 is not None:
        mock_user32 = MagicMock()
        mock_user32.SendInput.return_value = 1
        monkeypatch.setattr(navigator, "_user32", mock_user32)
    res = navigator.send_key("ENTER", hold_seconds=0.01, dry_run=False)
    assert res is True
    if navigator._user32 is not None:
        assert navigator._user32.SendInput.call_count == 2


def test_send_key_uipi_failure_aborts_sequence(monkeypatch):
    monkeypatch.setattr(navigator, "send_key", lambda **kwargs: False)
    seq = navigator.create_f125_time_trial_brazil_sequence()
    config = navigator.NavigationConfig(
        start_delay_seconds=0.0,
        step_interval_seconds=0.0,
        key_repeat_interval_seconds=0.0,
        require_focus=False,
        dry_run=False,
    )
    result = navigator.run_navigation_sequence(seq, config=config, logger=lambda m: None)
    assert result.success is False
    assert result.aborted is False
    assert "UIPI" in result.reason


def test_verify_udp_session_receives_expected_track(monkeypatch):
    import socket
    import struct

    pkt = struct.pack("<HBBBBBQfIIBB", 2025, 25, 1, 0, 1, 1, 123, 1.0, 1, 1, 0, 255) + struct.pack(
        "<BbbBHBb", 0, 30, 25, 0, 4309, 14, 16
    )

    class FakeSock:
        def setsockopt(self, *a):
            pass

        def settimeout(self, t):
            pass

        def bind(self, addr):
            pass

        def recvfrom(self, bufsize):
            return pkt, ("127.0.0.1", 20777)

        def close(self):
            pass

    monkeypatch.setattr(socket, "socket", lambda *a, **kw: FakeSock())
    ok, msg = navigator.verify_udp_session(expected_track_id=16, timeout_seconds=2.0)
    assert ok is True
    assert "ID 16" in msg


def test_sequence_to_and_from_dict():
    step1 = navigator.NavStep(key="ENTER", repeat=1, description="Passo 1")
    step2 = navigator.NavStep(key="DOWN", repeat=3, wait_before=0.5, wait_after=0.2, description="Passo 2")
    seq = navigator.NavigationSequence(name="Teste", steps=[step1, step2])

    data = seq.to_dict()
    assert data["name"] == "Teste"
    assert len(data["steps"]) == 2

    restored = navigator.NavigationSequence.from_dict(data)
    assert restored.name == "Teste"
    assert len(restored.steps) == 2
    assert restored.steps[1].repeat == 3
    assert restored.steps[1].wait_before == 0.5
    assert restored.steps[1].wait_after == 0.2


def test_sequence_save_and_load_json(tmp_path: Path):
    seq = navigator.create_f125_time_trial_brazil_sequence()
    json_path = tmp_path / "seq.json"
    seq.save_json(json_path)

    loaded = navigator.NavigationSequence.load_json(json_path)
    assert loaded.name == seq.name
    assert len(loaded.steps) == len(seq.steps)
    assert loaded.steps[2].repeat == 3  # DOWN x 3
    assert loaded.steps[6].repeat == 8  # RIGHT x 8
    assert loaded.steps[12].repeat == 23  # RIGHT x 23


def test_default_sequence_structure():
    seq = navigator.create_f125_time_trial_brazil_sequence()
    assert len(seq.steps) == 14

    # Passo 1: avançar tela inicial (18s de espera pós-enter para conexao EA)
    assert seq.steps[0].key == "ENTER"
    assert seq.steps[0].repeat == 1
    assert seq.steps[0].wait_after == 18.0

    # Passo 2: Menu principal -> Modos (20s de carregamento F1 World)
    assert seq.steps[1].key == "ENTER"
    assert seq.steps[1].wait_after == 20.0

    # Passo 3: DOWN x 3
    assert seq.steps[2].key == "DOWN"
    assert seq.steps[2].repeat == 3

    # Passo 6: espera de 0.5s + Enter
    assert seq.steps[5].key == "ENTER"
    assert seq.steps[5].wait_before == 0.5

    # Passo 7: RIGHT x 8
    assert seq.steps[6].key == "RIGHT"
    assert seq.steps[6].repeat == 8

    # Passo 13: RIGHT x 23 (Brasil)
    assert seq.steps[12].key == "RIGHT"
    assert seq.steps[12].repeat == 23

    # Passo 14: ENTER final
    assert seq.steps[13].key == "ENTER"


def test_run_navigation_sequence_dry_run(monkeypatch):
    monkeypatch.setattr(navigator, "cancellable_sleep", lambda *a, **k: True)
    seq = navigator.create_f125_time_trial_brazil_sequence()
    config = navigator.NavigationConfig(
        start_delay_seconds=0.0,
        step_interval_seconds=0.0,
        key_repeat_interval_seconds=0.0,
        key_hold_seconds=0.0,
        dry_run=True,
    )
    logs = []
    result = navigator.run_navigation_sequence(seq, config=config, logger=logs.append)
    assert result.success is True
    assert result.completed_steps == 14
    assert result.total_steps == 14
    assert result.aborted is False
    assert any("[14/14]" in msg for msg in logs)


def test_emergency_interruption_during_start_delay(monkeypatch):
    monkeypatch.setattr(navigator, "is_emergency_key_pressed", lambda k: True)
    seq = navigator.create_f125_time_trial_brazil_sequence()
    config = navigator.NavigationConfig(start_delay_seconds=2.0, dry_run=True)
    result = navigator.run_navigation_sequence(seq, config=config, logger=lambda m: None)
    assert result.success is False
    assert result.aborted is True
    assert result.completed_steps == 0
    assert "Cancelado pelo usuário" in result.reason


def test_emergency_interruption_during_steps(monkeypatch):
    call_count = 0

    def mock_emergency(k):
        nonlocal call_count
        call_count += 1
        # Triggers emergency abort on 3rd call
        return call_count >= 3

    monkeypatch.setattr(navigator, "is_emergency_key_pressed", mock_emergency)
    seq = navigator.create_f125_time_trial_brazil_sequence()
    config = navigator.NavigationConfig(
        start_delay_seconds=0.0,
        step_interval_seconds=0.0,
        key_repeat_interval_seconds=0.0,
        dry_run=True,
    )
    result = navigator.run_navigation_sequence(seq, config=config, logger=lambda m: None)
    assert result.success is False
    assert result.aborted is True
    assert result.completed_steps < 14


def test_focus_lost_aborts_automation(monkeypatch):
    monkeypatch.setattr(navigator, "find_game_window", lambda p: 12345)
    monkeypatch.setattr(navigator, "is_game_window_focused", lambda process_name, target_hwnd: False)
    monkeypatch.setattr(navigator, "focus_game_window", lambda h: False)

    seq = navigator.create_f125_time_trial_brazil_sequence()
    config = navigator.NavigationConfig(
        start_delay_seconds=0.0,
        step_interval_seconds=0.0,
        key_repeat_interval_seconds=0.0,
        focus_timeout_seconds=0.01,
        require_focus=True,
        auto_focus=True,
        dry_run=False,
    )
    result = navigator.run_navigation_sequence(seq, config=config, logger=lambda m: None)
    assert result.success is False
    assert result.aborted is True
    assert "Foco na janela do F1 25 perdido" in result.reason


def test_cli_list_sequence(capsys):
    ret = cli.main(["--list-sequence"])
    assert ret == 0
    captured = capsys.readouterr()
    assert "F1 25 Time Trial Brasil (Interlagos)" in captured.out
    assert "Total de passos: 14" in captured.out


def test_cli_dry_run_navigation(monkeypatch, capsys):
    monkeypatch.setattr(navigator, "cancellable_sleep", lambda *a, **k: True)
    ret = cli.main([
        "--navigate",
        "--dry-run",
        "--start-delay", "0",
        "--step-interval", "0",
        "--key-interval", "0",
    ])
    assert ret == 0
    captured = capsys.readouterr()
    assert "Automação concluída com sucesso!" in captured.out


def test_cli_navigate_auto_launches_when_game_not_running(monkeypatch, capsys):
    monkeypatch.setattr(cli, "is_game_running", lambda: False)
    monkeypatch.setattr(cli, "launch_game", lambda inst: (True, "Lançamento solicitado à Steam."))
    monkeypatch.setattr(cli, "wait_for_game", lambda timeout: True)
    monkeypatch.setattr(cli, "run_navigation_sequence", lambda sequence, config: navigator.NavigationResult(True, 14, 14, False, "OK"))

    ret = cli.main(["--navigate", "--start-delay", "0"])
    assert ret == 0
    captured = capsys.readouterr()
    assert "Solicitando inicialização à Steam" in captured.out
    assert "Processo F1_25.exe detectado." in captured.out

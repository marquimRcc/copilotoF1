"""Command line entry point for the F1 25 launcher and menu navigator."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from launcher.navigator import (
    NavigationConfig,
    NavigationSequence,
    create_f125_time_trial_brazil_sequence,
    run_navigation_sequence,
    verify_udp_session,
)
from launcher.steam import (
    discover_installation,
    get_game_pids,
    is_game_running,
    launch_game,
    wait_for_game,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="copiloto-f1-launcher",
        description="Descobre a instalação Steam do F1 25, gerencia inicialização e navega até Time Trial > Brasil.",
    )
    # Steam and diagnostics
    parser.add_argument("--diagnose", action="store_true", help="Mostra Steam, instalação e estado do processo.")
    parser.add_argument("--launch", action="store_true", help="Solicita à Steam a inicialização do F1 25.")
    parser.add_argument(
        "--wait",
        type=int,
        default=0,
        metavar="SEGUNDOS",
        help="Após --launch, aguarda o processo F1_25.exe por até N segundos.",
    )
    parser.add_argument("--json", action="store_true", help="Imprime o diagnóstico em JSON.")

    # Navigation automation
    parser.add_argument(
        "--navigate",
        "--auto-nav",
        action="store_true",
        dest="navigate",
        help="Executa a sequência de navegação de menus (Time Trial Brasil / Interlagos).",
    )
    parser.add_argument(
        "--start-delay",
        type=float,
        default=28.0,
        metavar="SEGUNDOS",
        help="Tempo de espera inicial após a janela ser detectada antes do 1º Enter (padrão: 28.0s).",
    )
    parser.add_argument(
        "--step-interval",
        type=float,
        default=4.0,
        metavar="SEGUNDOS",
        help="Intervalo padrão entre passos/telas de navegação (padrão: 4.0s).",
    )
    parser.add_argument(
        "--key-interval",
        type=float,
        default=0.25,
        metavar="SEGUNDOS",
        help="Intervalo entre repetições consecutivas de tecla (padrão: 0.25s).",
    )
    parser.add_argument(
        "--key-hold",
        type=float,
        default=0.08,
        metavar="SEGUNDOS",
        help="Duração de pressão de cada tecla para DirectInput (padrão: 0.08s).",
    )
    parser.add_argument(
        "--emergency-key",
        type=str,
        default="ESC",
        metavar="TECLA",
        help="Tecla de emergência para interromper a automação a qualquer instante (padrão: ESC).",
    )
    parser.add_argument(
        "--no-require-focus",
        action="store_true",
        help="Desativa a verificação obrigatória de foco da janela do F1 25.",
    )
    parser.add_argument(
        "--no-auto-focus",
        action="store_true",
        help="Não tenta restaurar o foco da janela do jogo caso esteja desfocada.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula a sequência sem enviar teclas reais nem exigir foco da janela.",
    )
    parser.add_argument(
        "--sequence",
        type=str,
        default=None,
        metavar="ARQUIVO.json",
        help="Caminho para arquivo JSON contendo uma sequência de navegação customizada.",
    )
    parser.add_argument(
        "--list-sequence",
        action="store_true",
        help="Lista os passos da sequência configurada e sai.",
    )
    parser.add_argument(
        "--verify-udp",
        action="store_true",
        help="Após --navigate, aguarda pacote Session UDP confirmando chegada em Interlagos (ID 16).",
    )
    return parser


def load_sequence(sequence_path: str | None) -> NavigationSequence:
    if sequence_path:
        path = Path(sequence_path)
        if not path.is_file():
            raise FileNotFoundError(f"Arquivo de sequência não encontrado: {sequence_path}")
        return NavigationSequence.load_json(path)
    return create_f125_time_trial_brazil_sequence()


def print_sequence_details(sequence: NavigationSequence) -> None:
    print(f"=== Sequência: {sequence.name} ===")
    print(f"Total de passos: {len(sequence.steps)}")
    for idx, step in enumerate(sequence.steps, start=1):
        wait_b = f"[espera {step.wait_before:.1f}s] " if step.wait_before > 0 else ""
        wait_a = f" [espera pós: {step.wait_after:.1f}s]" if step.wait_after is not None else ""
        rep = f" x {step.repeat}" if step.repeat > 1 else ""
        desc = f" ({step.description})" if step.description else ""
        print(f"  {idx:02d}. {wait_b}{step.key or 'WAIT'}{rep}{wait_a}{desc}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    installation = discover_installation()
    running = is_game_running()

    # 1. Sequence listing
    if args.list_sequence:
        try:
            seq = load_sequence(args.sequence)
            print_sequence_details(seq)
            return 0
        except Exception as exc:
            print(f"Erro ao carregar sequência: {exc}")
            return 1

    # 2. Diagnostics
    if args.json or args.diagnose:
        payload = installation.to_dict()
        payload["game_running"] = running
        payload["game_pids"] = get_game_pids()
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print("=== Diagnóstico F1 25 ===")
            for key, value in payload.items():
                if isinstance(value, list):
                    val_str = ", ".join(str(v) for v in value) if value else "nenhum"
                    print(f"{key}: {val_str}")
                else:
                    print(f"{key}: {value or 'não encontrado'}")

    # 3. Launch via Steam
    if args.launch:
        ok, message = launch_game(installation)
        print(message)
        if not ok and not is_game_running():
            return 2
        if args.wait > 0 and not is_game_running():
            print(f"Aguardando F1_25.exe por até {args.wait}s...")
            if wait_for_game(args.wait):
                print("Processo F1_25.exe detectado.")
                running = True
            else:
                print("Tempo esgotado: processo do jogo ainda não detectado.")
                return 3
        elif is_game_running():
            running = True

    # 4. Menu Navigation
    if args.navigate:
        if not running and not args.dry_run:
            # Recheck if game process just appeared
            running = is_game_running()
            if not running:
                print("F1 25 não está em execução. Solicitando inicialização à Steam...")
                ok, message = launch_game(installation)
                print(message)
                if not ok:
                    return 2
                wait_time = args.wait if args.wait > 0 else 240
                print(f"Aguardando F1_25.exe por até {wait_time}s...")
                if wait_for_game(wait_time):
                    print("Processo F1_25.exe detectado.")
                    running = True
                else:
                    print("Tempo esgotado: processo do jogo ainda não detectado.")
                    return 3

        try:
            sequence = load_sequence(args.sequence)
        except Exception as exc:
            print(f"Erro ao carregar sequência: {exc}")
            return 1

        config = NavigationConfig(
            start_delay_seconds=args.start_delay,
            step_interval_seconds=args.step_interval,
            key_repeat_interval_seconds=args.key_interval,
            key_hold_seconds=args.key_hold,
            emergency_key=args.emergency_key,
            require_focus=not args.no_require_focus,
            auto_focus=not args.no_auto_focus,
            dry_run=args.dry_run,
        )

        result = run_navigation_sequence(sequence=sequence, config=config)
        if not result.success:
            print(f"Falha na automação: {result.reason}")
            return 5

        if args.verify_udp and not args.dry_run:
            ok_udp, msg_udp = verify_udp_session(
                expected_track_id=16,
                timeout_seconds=25.0,
                emergency_key=args.emergency_key,
            )
            print(msg_udp)
            if not ok_udp:
                return 6

    if not (args.diagnose or args.launch or args.json or args.navigate or args.list_sequence):
        parser.print_help()

    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Keyboard automation and menu navigation module for F1 25.

Provides robust Win32 SendInput automation with hardware scancodes,
window focus verification, configurable sequences and intervals,
and an emergency kill-switch key (default: ESC).
"""
from __future__ import annotations

import json
import os
import socket
import struct
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from launcher.steam import get_game_pids

DESKTOP_ENUMERATE = 0x0040

# Win32 Constants
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

# Virtual Key and Hardware Scancode mappings (DirectX / IBM PC scan code set 1)
KEY_MAPPINGS: dict[str, tuple[int, int, bool]] = {
    # Key name: (Virtual Key, Scan Code, is_extended)
    "ENTER": (0x0D, 0x1C, False),
    "RETURN": (0x0D, 0x1C, False),
    "DOWN": (0x28, 0x50, True),
    "UP": (0x26, 0x48, True),
    "LEFT": (0x25, 0x4B, True),
    "RIGHT": (0x27, 0x4D, True),
    "SPACE": (0x20, 0x39, False),
    "ESC": (0x1B, 0x01, False),
    "ESCAPE": (0x1B, 0x01, False),
    "TAB": (0x09, 0x0F, False),
    "BACKSPACE": (0x08, 0x0E, False),
    "DELETE": (0x2E, 0x53, True),
    "HOME": (0x24, 0x47, True),
    "END": (0x23, 0x4F, True),
    "PAGEUP": (0x21, 0x49, True),
    "PAGEDOWN": (0x22, 0x51, True),
    "F1": (0x70, 0x3B, False),
    "F2": (0x71, 0x3C, False),
    "F3": (0x72, 0x3D, False),
    "F4": (0x73, 0x3E, False),
    "F5": (0x74, 0x3F, False),
    "F6": (0x75, 0x40, False),
    "F7": (0x76, 0x41, False),
    "F8": (0x77, 0x42, False),
    "F9": (0x78, 0x43, False),
    "F10": (0x79, 0x44, False),
    "F11": (0x7A, 0x57, False),
    "F12": (0x7B, 0x58, False),
    "PAUSE": (0x13, 0x45, False),
}

# Win32 ctypes structures setup
_user32 = None
_kernel32 = None
_INPUT_STRUCT = None
_KEYBDINPUT_STRUCT = None

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", _MOUSEINPUT),
            ("ki", _KEYBDINPUT),
            ("hi", _HARDWAREINPUT),
        ]

    class _INPUT(ctypes.Structure):
        _anonymous_ = ("_u",)
        _fields_ = [
            ("type", wintypes.DWORD),
            ("_u", _INPUT_UNION),
        ]

    _INPUT_STRUCT = _INPUT
    _KEYBDINPUT_STRUCT = _KEYBDINPUT
    _user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
    _user32.SendInput.restype = wintypes.UINT


@dataclass
class NavStep:
    """A single step in a navigation sequence."""

    key: str | None = None
    repeat: int = 1
    wait_before: float = 0.0
    wait_after: float | None = None
    description: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> NavStep:
        return cls(
            key=data.get("key"),
            repeat=int(data.get("repeat", 1)),
            wait_before=float(data.get("wait_before", 0.0)),
            wait_after=float(data["wait_after"]) if data.get("wait_after") is not None else None,
            description=str(data.get("description", "")),
        )


@dataclass
class NavigationSequence:
    """A named sequence of navigation steps."""

    name: str
    steps: list[NavStep] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "steps": [s.to_dict() for s in self.steps],
        }

    @classmethod
    def from_dict(cls, data: dict) -> NavigationSequence:
        steps = [NavStep.from_dict(s) for s in data.get("steps", [])]
        return cls(name=data.get("name", "Custom Sequence"), steps=steps)

    def save_json(self, path: str | Path) -> None:
        target = Path(path)
        target.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load_json(cls, path: str | Path) -> NavigationSequence:
        target = Path(path)
        content = json.loads(target.read_text(encoding="utf-8"))
        return cls.from_dict(content)


@dataclass
class NavigationConfig:
    """Configuration parameters for running a navigation sequence."""

    start_delay_seconds: float = 28.0
    key_hold_seconds: float = 0.08
    key_repeat_interval_seconds: float = 0.25
    step_interval_seconds: float = 4.0
    require_focus: bool = True
    auto_focus: bool = True
    focus_timeout_seconds: float = 5.0
    emergency_key: str = "ESC"
    dry_run: bool = False
    verbose: bool = True


@dataclass
class NavigationResult:
    """Outcome of running a navigation sequence."""

    success: bool
    completed_steps: int
    total_steps: int
    aborted: bool
    reason: str


def resolve_key(key_name: str) -> tuple[int, int, bool]:
    """Resolve key name into (VK_CODE, SCAN_CODE, IS_EXTENDED)."""
    normalized = key_name.strip().upper()
    if normalized in KEY_MAPPINGS:
        return KEY_MAPPINGS[normalized]

    # Fallback to dynamic resolution via user32 if available
    if _user32:
        try:
            vk = getattr(ctypes.wintypes, f"VK_{normalized}", None)
            if vk is None and len(normalized) == 1:
                vk = ord(normalized)
            if vk:
                sc = _user32.MapVirtualKeyW(vk, 0)
                return (vk, sc, False)
        except Exception:
            pass

    raise ValueError(f"Tecla desconhecida ou não mapeada: {key_name}")


def is_emergency_key_pressed(emergency_key: str = "ESC") -> bool:
    """Non-blocking check if the emergency kill-switch key is currently pressed."""
    if os.name != "nt" or not _user32:
        return False
    try:
        vk, _, _ = resolve_key(emergency_key)
        state = _user32.GetAsyncKeyState(vk)
        return bool(state & 0x8000)
    except Exception:
        return False


def cancellable_sleep(
    duration_seconds: float,
    emergency_key: str = "ESC",
    check_interval: float = 0.05,
) -> bool:
    """Sleep for duration_seconds while polling the emergency key.

    Returns True if completed naturally, or False if interrupted by emergency key.
    """
    deadline = time.monotonic() + max(0.0, duration_seconds)
    while time.monotonic() < deadline:
        if is_emergency_key_pressed(emergency_key):
            return False
        remaining = deadline - time.monotonic()
        time.sleep(min(check_interval, max(0.005, remaining)))
    return True


def send_key_scancode(
    scan_code: int,
    extended: bool = False,
    hold_seconds: float = 0.08,
    dry_run: bool = False,
) -> bool:
    """Send a hardware scancode key press and release using Win32 SendInput."""
    if dry_run or os.name != "nt" or not _user32 or not _INPUT_STRUCT or not _KEYBDINPUT_STRUCT:
        return True

    flags_down = KEYEVENTF_SCANCODE
    if extended:
        flags_down |= KEYEVENTF_EXTENDEDKEY

    flags_up = KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP
    if extended:
        flags_up |= KEYEVENTF_EXTENDEDKEY

    # 1. Key Down
    ki_down = _KEYBDINPUT_STRUCT(wVk=0, wScan=scan_code, dwFlags=flags_down, time=0, dwExtraInfo=0)
    inp_down = _INPUT_STRUCT(
        type=INPUT_KEYBOARD,
        ki=ki_down,
    )
    sent_down = _user32.SendInput(1, ctypes.byref(inp_down), ctypes.sizeof(_INPUT_STRUCT))

    # 2. Hold key for engine frame detection
    time.sleep(max(0.02, hold_seconds))

    # 3. Key Up
    ki_up = _KEYBDINPUT_STRUCT(wVk=0, wScan=scan_code, dwFlags=flags_up, time=0, dwExtraInfo=0)
    inp_up = _INPUT_STRUCT(
        type=INPUT_KEYBOARD,
        ki=ki_up,
    )
    sent_up = _user32.SendInput(1, ctypes.byref(inp_up), ctypes.sizeof(_INPUT_STRUCT))
    return sent_down == 1 and sent_up == 1


def send_key(key_name: str, hold_seconds: float = 0.08, dry_run: bool = False) -> bool:
    """Send key input by name."""
    _, scan_code, extended = resolve_key(key_name)
    return send_key_scancode(scan_code=scan_code, extended=extended, hold_seconds=hold_seconds, dry_run=dry_run)


def find_game_window(process_name: str = "F1_25.exe") -> int | None:
    """Find the visible top-level window HWND for the game process."""
    if os.name != "nt" or not _user32:
        return None

    game_pids = set(get_game_pids(process_name))

    found_hwnd: list[int] = []

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _enum_callback(hwnd: int, lparam: int) -> bool:
        if not _user32.IsWindowVisible(hwnd):
            return True
        pid = ctypes.c_ulong()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if game_pids and pid.value in game_pids:
            length = _user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                found_hwnd.append(hwnd)
                return False  # stop enumeration
        return True

    cb = WNDENUMPROC(_enum_callback)

    # 1. Try desktop input window station if accessible
    hdesk = _user32.OpenInputDesktop(0, False, DESKTOP_ENUMERATE)
    if hdesk:
        try:
            _user32.EnumDesktopWindows(hdesk, cb, 0)
        finally:
            _user32.CloseDesktop(hdesk)

    # 2. Try standard EnumWindows if not found yet
    if not found_hwnd:
        _user32.EnumWindows(cb, 0)

    return found_hwnd[0] if found_hwnd else None


def wait_for_game_window(
    process_name: str = "F1_25.exe",
    timeout_seconds: float = 60.0,
    emergency_key: str = "ESC",
) -> int | None:
    """Aguardar a janela gráfica visível do jogo ser criada e detectada."""
    if os.name != "nt" or not _user32:
        return None
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() <= deadline:
        if is_emergency_key_pressed(emergency_key):
            return None
        hwnd = find_game_window(process_name)
        if hwnd:
            return hwnd
        time.sleep(0.5)
    return None


def get_foreground_process_id() -> int | None:
    """Return the PID of the window currently in foreground."""
    if os.name != "nt" or not _user32:
        return None
    hwnd = _user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = ctypes.c_ulong()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value if pid.value else None


def is_game_window_focused(process_name: str = "F1_25.exe", target_hwnd: int | None = None) -> bool:
    """Verify if the game window currently holds foreground input focus."""
    if os.name != "nt" or not _user32:
        return True  # Non-Windows or testing environments pass check
    fg_hwnd = _user32.GetForegroundWindow()
    if target_hwnd and fg_hwnd == target_hwnd:
        return True
    if not fg_hwnd:
        return False
    fg_pid = get_foreground_process_id()
    if fg_pid is None:
        return False
    game_pids = set(get_game_pids(process_name))
    return fg_pid in game_pids


def focus_game_window(hwnd: int) -> bool:
    """Attempt to restore and bring the game window to foreground."""
    if not hwnd or os.name != "nt" or not _user32 or not _kernel32:
        return False
    try:
        # SW_RESTORE = 9
        _user32.ShowWindow(hwnd, 9)
        cur_thread = _kernel32.GetCurrentThreadId()
        target_thread = _user32.GetWindowThreadProcessId(hwnd, None)
        _user32.AttachThreadInput(cur_thread, target_thread, True)
        res = _user32.SetForegroundWindow(hwnd)
        _user32.AttachThreadInput(cur_thread, target_thread, False)
        return bool(res)
    except Exception:
        return False


def create_f125_time_trial_brazil_sequence() -> NavigationSequence:
    """Create the mapped navigation sequence for F1 25: Time Trial -> Brasil (Interlagos)."""
    steps = [
        NavStep(
            key="ENTER",
            repeat=1,
            wait_after=18.0,
            description="Avançar da tela inicial até o menu principal (conectar servidores EA / 18s)",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            wait_after=20.0,
            description="Menu principal: confirmar / entrar nos modos de jogo (carregamento F1 World / 20s)",
        ),
        NavStep(
            key="DOWN",
            repeat=3,
            description="Navegar no menu até Tomada de Tempo (↓ x 3)",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            description="Confirmar seleção de Tomada de Tempo",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            description="Confirmar categoria de carros",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            wait_before=0.5,
            description="Aguardar 0.5s e confirmar seleção de categoria",
        ),
        NavStep(
            key="RIGHT",
            repeat=8,
            description="Navegar opções de equipe/carro (→ x 8)",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            description="Confirmar equipe/carro",
        ),
        NavStep(
            key="RIGHT",
            repeat=1,
            description="Avançar para opções de sessão (→)",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            description="Confirmar opções de sessão",
        ),
        NavStep(
            key="RIGHT",
            repeat=1,
            description="Avançar para seleção de circuitos (→)",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            description="Abrir lista de circuitos",
        ),
        NavStep(
            key="RIGHT",
            repeat=23,
            description="Navegar circuitos até Brasil / Interlagos (→ x 23)",
        ),
        NavStep(
            key="ENTER",
            repeat=1,
            description="Confirmar Brasil (Interlagos) e iniciar carregamento da sessão",
        ),
    ]
    return NavigationSequence(name="F1 25 Time Trial Brasil (Interlagos)", steps=steps)


def run_navigation_sequence(
    sequence: NavigationSequence,
    config: NavigationConfig | None = None,
    logger: Callable[[str], None] = print,
) -> NavigationResult:
    """Execute a navigation sequence with emergency check and window focus validation."""
    config = config or NavigationConfig()
    total_steps = len(sequence.steps)

    logger(f"=== Iniciando Automação de Menus: {sequence.name} ===")
    logger(f"Passos totais: {total_steps} | Tecla de emergência: {config.emergency_key}")
    if config.dry_run:
        logger("[MODO SIMULAÇÃO ATIVO] Nenhuma tecla real será enviada.")

    # 1. Localizar janela do jogo (se exigir foco)
    game_hwnd: int | None = None
    if config.require_focus and not config.dry_run:
        game_hwnd = wait_for_game_window("F1_25.exe", timeout_seconds=30.0, emergency_key=config.emergency_key)
        if game_hwnd:
            logger(f"Janela do F1 25 localizada (HWND: {game_hwnd}).")
            if config.auto_focus:
                focus_game_window(game_hwnd)
        else:
            logger("Aviso: Janela principal do F1 25 não foi localizada por HWND direto; monitorando por PID.")

    # 2. Espera para carregamento da tela inicial (após a janela estar pronta e em foco)
    if config.start_delay_seconds > 0:
        logger(f"Aguardando {config.start_delay_seconds:.0f}s para a tela inicial do F1 25 carregar...")
        logger(f"  [Dica] Pressione '{config.emergency_key}' a qualquer momento para cancelar.")
        remaining = config.start_delay_seconds
        while remaining > 0:
            step_wait = min(1.0, remaining)
            if not cancellable_sleep(step_wait, config.emergency_key):
                logger(f"Automação CANCELADA durante a espera inicial pelo usuário ('{config.emergency_key}').")
                return NavigationResult(
                    success=False,
                    completed_steps=0,
                    total_steps=total_steps,
                    aborted=True,
                    reason=f"Cancelado pelo usuário durante a espera inicial ('{config.emergency_key}')",
                )
            remaining -= step_wait
            if remaining > 0 and (int(remaining) % 5 == 0 or remaining <= 3):
                logger(f"  Aguardando tela inicial: {remaining:.0f}s restantes antes do 1º Enter...")

    # 3. Execute steps
    completed = 0
    for idx, step in enumerate(sequence.steps, start=1):
        # Emergency key check
        if is_emergency_key_pressed(config.emergency_key):
            logger(f"Automação INTERROMPIDA pelo usuário (tecla '{config.emergency_key}' acionada).")
            return NavigationResult(
                success=False,
                completed_steps=completed,
                total_steps=total_steps,
                aborted=True,
                reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
            )

        # Pre-step wait if requested
        if step.wait_before > 0:
            if not cancellable_sleep(step.wait_before, config.emergency_key):
                logger(f"Automação INTERROMPIDA pelo usuário durante espera do passo {idx}.")
                return NavigationResult(
                    success=False,
                    completed_steps=completed,
                    total_steps=total_steps,
                    aborted=True,
                    reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
                )

        # Focus verification
        if config.require_focus and not config.dry_run:
            if game_hwnd is None:
                game_hwnd = find_game_window("F1_25.exe")
            if not is_game_window_focused(process_name="F1_25.exe", target_hwnd=game_hwnd):
                if config.auto_focus and game_hwnd:
                    logger("Foco da janela ausente; tentando restaurar foco para o F1 25...")
                    focus_game_window(game_hwnd)
                    time.sleep(0.5)

                # Re-verify focus after focus attempt or timeout
                focused = is_game_window_focused(process_name="F1_25.exe", target_hwnd=game_hwnd)
                if not focused:
                    # Wait up to focus_timeout_seconds
                    deadline = time.monotonic() + config.focus_timeout_seconds
                    while time.monotonic() < deadline and not focused:
                        if is_emergency_key_pressed(config.emergency_key):
                            return NavigationResult(
                                success=False,
                                completed_steps=completed,
                                total_steps=total_steps,
                                aborted=True,
                                reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
                            )
                        time.sleep(0.2)
                        focused = is_game_window_focused(process_name="F1_25.exe", target_hwnd=game_hwnd)

                    if not focused:
                        logger(
                            f"SEGURANÇA: Foco na janela do F1 25 não detectado no passo {idx}. "
                            "Automação interrompida para proteger outras janelas."
                        )
                        return NavigationResult(
                            success=False,
                            completed_steps=completed,
                            total_steps=total_steps,
                            aborted=True,
                            reason="Foco na janela do F1 25 perdido ou não detectado",
                        )

        # Execute key presses
        desc = step.description or (f"{step.key} x {step.repeat}" if step.key else "Espera")
        rep_text = f" x {step.repeat}" if step.repeat > 1 else ""
        logger(f"[{idx}/{total_steps}] {step.key or 'WAIT'}{rep_text} - {desc}")

        if step.key:
            for r in range(step.repeat):
                if is_emergency_key_pressed(config.emergency_key):
                    logger(f"Automação INTERROMPIDA pelo usuário (tecla '{config.emergency_key}').")
                    return NavigationResult(
                        success=False,
                        completed_steps=completed,
                        total_steps=total_steps,
                        aborted=True,
                        reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
                    )

                sent = send_key(
                    key_name=step.key,
                    hold_seconds=config.key_hold_seconds,
                    dry_run=config.dry_run,
                )
                if not sent:
                    reason = "SendInput falhou (possível bloqueio de privilégio/UIPI pelo Windows)"
                    logger(f"ERRO no passo {idx}: {reason}")
                    return NavigationResult(
                        success=False,
                        completed_steps=completed,
                        total_steps=total_steps,
                        aborted=False,
                        reason=reason,
                    )

                if r < step.repeat - 1:
                    if not cancellable_sleep(config.key_repeat_interval_seconds, config.emergency_key):
                        logger(f"Automação INTERROMPIDA pelo usuário (tecla '{config.emergency_key}').")
                        return NavigationResult(
                            success=False,
                            completed_steps=completed,
                            total_steps=total_steps,
                            aborted=True,
                            reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
                        )

        completed += 1

        # Post-step interval
        post_wait = step.wait_after if step.wait_after is not None else config.step_interval_seconds
        if post_wait > 0 and idx < total_steps:
            if post_wait >= 6.0:
                logger(f"  Aguardando carregamento da tela ({post_wait:.0f}s)...")
                rem = post_wait
                interrupted = False
                while rem > 0:
                    chunk = min(1.0, rem)
                    if not cancellable_sleep(chunk, config.emergency_key):
                        interrupted = True
                        break
                    rem -= chunk
                    if rem > 0 and (int(rem) % 5 == 0 or rem <= 2):
                        logger(f"    Carregando tela... {rem:.0f}s restantes...")
                if interrupted:
                    logger(f"Automação INTERROMPIDA pelo usuário durante intervalo do passo {idx}.")
                    return NavigationResult(
                        success=False,
                        completed_steps=completed,
                        total_steps=total_steps,
                        aborted=True,
                        reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
                    )
            else:
                if not cancellable_sleep(post_wait, config.emergency_key):
                    logger(f"Automação INTERROMPIDA pelo usuário durante intervalo do passo {idx}.")
                    return NavigationResult(
                        success=False,
                        completed_steps=completed,
                        total_steps=total_steps,
                        aborted=True,
                        reason=f"Interrompido pelo usuário ('{config.emergency_key}')",
                    )

    logger("=== Automação concluída com sucesso! ===")
    logger(f"Sequência '{sequence.name}' finalizada.")
    return NavigationResult(
        success=True,
        completed_steps=completed,
        total_steps=total_steps,
        aborted=False,
        reason="Concluído com sucesso",
    )


def verify_udp_session(
    expected_track_id: int = 16,
    timeout_seconds: float = 20.0,
    port: int = 20777,
    host: str = "127.0.0.1",
    emergency_key: str = "ESC",
) -> tuple[bool, str]:
    """Escuta PacketSessionData (ID 1) na porta UDP para confirmar chegada no circuito esperado."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.settimeout(0.5)
        sock.bind((host, port))
    except OSError as exc:
        sock.close()
        return False, f"Não foi possível abrir porta UDP {port} para verificação: {exc}"

    deadline = time.monotonic() + max(1.0, timeout_seconds)
    try:
        while time.monotonic() < deadline:
            if is_emergency_key_pressed(emergency_key):
                return False, f"Verificação UDP cancelada pelo usuário ('{emergency_key}')."
            try:
                data, _ = sock.recvfrom(2048)
            except socket.timeout:
                continue
            if len(data) < 37:
                continue
            packet_format, _, _, _, _, packet_id = struct.unpack_from("<HBBBBB", data, 0)
            if packet_id != 1:
                continue
            header_size = 29 if packet_format >= 2023 else 24
            if len(data) < header_size + 8:
                continue
            _, _, _, _, track_len, session_type, track_id = struct.unpack_from("<BbbBHBb", data, header_size)
            if track_id == expected_track_id:
                return True, (
                    f"Sessão UDP confirmada no circuito ID {track_id} "
                    f"(extensão={track_len}m, sessionType={session_type})."
                )
        return False, f"Tempo esgotado ({timeout_seconds:.0f}s) aguardando sessão UDP do circuito ID {expected_track_id}."
    finally:
        sock.close()

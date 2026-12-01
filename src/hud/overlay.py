"""HUD Compacto em Tempo Real (450x230) com 3 Layouts, Temas de Cores e Otimização Win32."""

import argparse
import os
import sys
import threading
import time

_SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

# Garante localização correta dos scripts Tcl/Tk no Windows
if sys.platform == "win32":
    _tcl_dir = os.path.join(sys.base_prefix, "tcl", "tcl8.6")
    _tk_dir = os.path.join(sys.base_prefix, "tcl", "tk8.6")
    if os.path.exists(_tcl_dir) and "TCL_LIBRARY" not in os.environ:
        os.environ["TCL_LIBRARY"] = _tcl_dir
    if os.path.exists(_tk_dir) and "TK_LIBRARY" not in os.environ:
        os.environ["TK_LIBRARY"] = _tk_dir

import tkinter as tk
from typing import Optional

from core.settings import SettingsManager
from core.state import THEMES, CornerStateMachine, TelemetryState
from core.udp_listener import F1UdpListener
from core.csv_recorder import AsyncLapRecorder
from hud.layouts import HudLayouts
from hud.systray import SystrayController
from hud.win32_window import Win32WindowManager, enable_dpi_awareness
from tracks.circuits import CIRCUITS


class F1HudOverlay:
    """Orquestrador da janela HUD flutuante (estado, Win32, Systray, áudio e loop 60 FPS)."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 20777,
        initial_layout: Optional[int] = None,
        initial_theme: Optional[str] = None,
        record_csv: bool = True,
        settings_path: Optional[str] = None,
        data_dir: Optional[str] = None,
        enable_systray: bool = True,
        audio_cue: Optional[bool] = None,
    ):
        self.host = host
        self.port = port
        self.record_csv = record_csv
        self.enable_systray = enable_systray

        enable_dpi_awareness()

        self.settings_mgr = SettingsManager(config_path=settings_path)
        cfg = self.settings_mgr.settings

        self.active_layout: int = initial_layout if initial_layout in (1, 2, 3) else cfg.active_layout
        self.active_theme: str = initial_theme if initial_theme in THEMES else cfg.active_theme
        self.click_through_locked: bool = cfg.locked_click_through
        self.audio_cue_enabled: bool = cfg.audio_cue if audio_cue is None else bool(audio_cue)

        self.state = TelemetryState(initial_layout=self.active_layout, initial_theme=self.active_theme)
        if cfg.selected_track_id != -1:
            self.state.set_manual_track(cfg.selected_track_id)

        self.recorder: Optional[AsyncLapRecorder] = None
        if self.record_csv:
            self.recorder = AsyncLapRecorder(output_dir=data_dir, state=self.state)

        self.udp_listener: Optional[F1UdpListener] = None
        if self.port > 0:
            self.udp_listener = F1UdpListener(
                host=self.host,
                port=self.port,
                state=self.state,
                recorder=self.recorder,
                record_csv=self.record_csv,
            )

        self.running: bool = True
        self.win32_mgr: Optional[Win32WindowManager] = None
        self.systray: Optional[SystrayController] = None
        self._last_base_state: str = "reta"
        self._drag_start_x = 0
        self._drag_start_y = 0

        self.root = tk.Tk()
        self.setup_ui(cfg.window_x, cfg.window_y)
        self.setup_context_menu()
        self.set_theme(self.active_theme, persist=False)
        if self.enable_systray:
            self.setup_systray(cfg.selected_track_id)

    # --- Propriedades de compatibilidade para testes unitários ---
    @property
    def l1_lbl_best(self):
        return self.layouts.l1_lbl_best

    @property
    def l2_lbl_best(self):
        return self.layouts.l2_lbl_best

    @property
    def l3_lbl_best(self):
        return self.layouts.l3_lbl_best

    @property
    def lap_distance(self) -> float:
        return self.state.lap_distance

    @lap_distance.setter
    def lap_distance(self, value: float):
        self.state.lap_distance = value

    @property
    def speed(self) -> int:
        return self.state.speed

    @speed.setter
    def speed(self, value: int):
        self.state.speed = value

    @property
    def track_id(self) -> int:
        return self.state.track_id

    @track_id.setter
    def track_id(self, value: int):
        self.state.track_id = value

    @property
    def track_name(self) -> str:
        return self.state.track_name

    @track_name.setter
    def track_name(self, value: str):
        self.state.track_name = value

    @property
    def circuit(self):
        return self.state.circuit

    @circuit.setter
    def circuit(self, value):
        self.state.circuit = value

    @property
    def manual_track_override(self) -> bool:
        return self.state.manual_track_override

    @manual_track_override.setter
    def manual_track_override(self, value: bool):
        self.state.manual_track_override = value

    @property
    def current_state(self) -> str:
        return self.state.current_state

    @current_state.setter
    def current_state(self, value: str):
        self.state.current_state = value

    @property
    def dist_to_brake(self) -> float:
        return self.state.dist_to_brake

    @dist_to_brake.setter
    def dist_to_brake(self, value: float):
        self.state.dist_to_brake = value

    @property
    def dist_to_apex(self) -> float:
        return self.state.dist_to_apex

    @dist_to_apex.setter
    def dist_to_apex(self, value: float):
        self.state.dist_to_apex = value

    @property
    def next_corner(self):
        return self.state.next_corner

    @next_corner.setter
    def next_corner(self, value):
        self.state.next_corner = value

    def _update_corner_logic(self):
        """Atualiza a máquina de estados cinemática única sob lock do TelemetryState."""
        with self.state._lock:
            st, corner, d_brake, d_apex = CornerStateMachine.update(
                self.state.lap_distance,
                self.state.speed,
                self.state.circuit,
                self.state.lap_time_ms,
                self.state.driver_status,
                previous_state=self.state.current_state,
                ref_brake_distances=self.state._ref_brake_distances,
                ref_apex_speeds=self.state._ref_apex_speeds,
            )
            self.state.current_state = st
            self.state.next_corner = corner
            self.state.dist_to_brake = d_brake
            self.state.dist_to_apex = d_apex

    def setup_ui(self, win_x: int, win_y: int):
        """Inicializa a janela Tkinter compacta sem moldura e topmost."""
        self.root.title("Copiloto F1 - HUD")
        self.root.geometry(f"450x230+{win_x}+{win_y}")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.94)

        theme = THEMES[self.active_theme]
        self.root.configure(bg=theme["bg"])

        assets_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets"))
        icon_png = os.path.join(assets_dir, "icon.png")
        icon_ico = os.path.join(assets_dir, "icon.ico")
        if os.path.exists(icon_png):
            try:
                self.icon_photo = tk.PhotoImage(file=icon_png)
                self.root.iconphoto(False, self.icon_photo)
            except Exception:
                pass
        if os.path.exists(icon_ico) and sys.platform.startswith("win"):
            try:
                self.root.iconbitmap(icon_ico)
            except Exception:
                pass

        self.container = tk.Frame(self.root, bg=theme["bg"], highlightbackground=theme["accent"], highlightthickness=1)
        self.container.pack(fill=tk.BOTH, expand=True)

        self.layouts = HudLayouts(self.container, self.active_theme)
        self.set_layout(self.active_layout, persist=False)

        self.root.bind("<Key-1>", lambda e: self.set_layout(1))
        self.root.bind("<Key-2>", lambda e: self.set_layout(2))
        self.root.bind("<Key-3>", lambda e: self.set_layout(3))
        self.root.bind("<Escape>", lambda e: self.on_close())
        self.root.bind("<q>", lambda e: self.on_close())
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.container.bind("<Button-1>", self._start_drag)
        self.container.bind("<B1-Motion>", self._do_drag)
        self.container.bind("<ButtonRelease-1>", self._on_drag_release)

        self.win32_mgr = Win32WindowManager(self.root)
        self.win32_mgr.apply_overlay_styles()
        if self.click_through_locked:
            self.win32_mgr.set_click_through(True)

    def _start_drag(self, event):
        if not self.click_through_locked:
            self._drag_start_x = event.x
            self._drag_start_y = event.y

    def _do_drag(self, event):
        if not self.click_through_locked:
            x = self.root.winfo_x() + (event.x - self._drag_start_x)
            y = self.root.winfo_y() + (event.y - self._drag_start_y)
            self.root.geometry(f"+{x}+{y}")

    def _on_drag_release(self, event):
        if not self.click_through_locked:
            self.settings_mgr.update(
                window_x=self.root.winfo_x(),
                window_y=self.root.winfo_y(),
            )

    def set_layout(self, layout_id: int, persist: bool = True):
        """Alterna visibilidade entre os layouts 1, 2 e 3."""
        if layout_id not in (1, 2, 3):
            return
        self.active_layout = layout_id
        self.state.set_layout(layout_id)
        if persist:
            self.settings_mgr.update(active_layout=layout_id)
        if self.systray:
            self.systray.sync_state(layout=layout_id)
        self.layouts.show(layout_id)

    def set_theme(self, theme_id: str, persist: bool = True):
        """Aplica tema de cores ao HUD."""
        if theme_id not in THEMES:
            return
        self.active_theme = theme_id
        self.state.set_theme(theme_id)
        if persist:
            self.settings_mgr.update(active_theme=theme_id)
        if self.systray:
            self.systray.sync_state(theme=theme_id)

        t = THEMES[theme_id]
        self.container.configure(bg=t["bg"], highlightbackground=t["accent"])
        self.layouts.apply_theme(theme_id)

    def set_track(self, track_id: int, manual: bool = True):
        """Seleciona pista manual ou restaura automático."""
        if track_id == -1:
            self.state.set_auto_track_detection()
            self.settings_mgr.update(selected_track_id=-1)
        else:
            self.state.set_manual_track(track_id)
            self.settings_mgr.update(selected_track_id=track_id)
        if self.recorder:
            ctx = self.state.get_recording_context()
            self.recorder.reload_best_for_track_async(ctx["track_id"])
        if self.systray:
            self.systray.sync_state(track_id=track_id)
        self._update_corner_logic()
        self.layouts.clear_cache()

    def toggle_click_through(self, locked: bool):
        """Ativa/desativa modo Click-Through (ignora cliques no jogo)."""
        self.click_through_locked = locked
        self.state.set_click_through(locked)
        self.settings_mgr.update(locked_click_through=locked)
        if self.systray:
            self.systray.sync_state(click_through=locked)
        if self.win32_mgr:
            self.win32_mgr.set_click_through(locked)

    def toggle_audio_cue(self, enabled: bool):
        """Ativa/desativa alerta sonoro leve no momento de frenagem."""
        self.audio_cue_enabled = enabled
        self.settings_mgr.update(audio_cue=enabled)
        if self.systray:
            self.systray.sync_state(audio_cue=enabled)

    def _play_brake_cue(self):
        if not self.audio_cue_enabled or sys.platform != "win32":
            return

        def _beep():
            try:
                import winsound

                winsound.Beep(980, 70)
            except Exception:
                pass

        threading.Thread(target=_beep, daemon=True).start()

    def setup_context_menu(self):
        """Menu de contexto acionado pelo botão direito na janela."""
        self.context_menu = tk.Menu(self.root, tearoff=0)

        track_menu = tk.Menu(self.context_menu, tearoff=0)
        track_menu.add_command(label="🔄 Automático (Detectar do Jogo)", command=lambda: self.set_track(-1))
        track_menu.add_separator()
        for tid, cinfo in sorted(CIRCUITS.items(), key=lambda kv: kv[1].name):
            track_menu.add_command(
                label=f"{cinfo.name} [ID {tid}]",
                command=lambda t=tid: self.set_track(t, manual=True),
            )
        self.context_menu.add_cascade(label="Pistas", menu=track_menu)

        layout_menu = tk.Menu(self.context_menu, tearoff=0)
        layout_menu.add_command(label="Layout 1 (Cards)", command=lambda: self.set_layout(1))
        layout_menu.add_command(label="Layout 2 (Barras)", command=lambda: self.set_layout(2))
        layout_menu.add_command(label="Layout 3 (Minimalista)", command=lambda: self.set_layout(3))
        self.context_menu.add_cascade(label="Layouts", menu=layout_menu)

        theme_menu = tk.Menu(self.context_menu, tearoff=0)
        for k, v in THEMES.items():
            theme_menu.add_command(label=v["label"], command=lambda key=k: self.set_theme(key))
        self.context_menu.add_cascade(label="Temas de Cores", menu=theme_menu)

        self.context_menu.add_separator()
        self.context_menu.add_command(
            label="🔒 Travar Posição (Click-Through)",
            command=lambda: self.toggle_click_through(not self.click_through_locked),
        )
        self.context_menu.add_command(
            label="🔊 Alternar Alerta Sonoro",
            command=lambda: self.toggle_audio_cue(not self.audio_cue_enabled),
        )
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Fechar HUD", command=self.on_close)

        self.container.bind("<Button-3>", self._show_context_menu)

    def _show_context_menu(self, event):
        if not self.click_through_locked:
            self.context_menu.post(event.x_root, event.y_root)

    def _run_on_ui_thread(self, func, *args, **kwargs):
        """Executa callbacks vindos do Systray na thread principal do Tkinter."""
        if threading.current_thread() is threading.main_thread():
            func(*args, **kwargs)
        elif self.running and self.root:
            try:
                self.root.after(0, lambda: func(*args, **kwargs))
            except Exception:
                pass

    def setup_systray(self, selected_track_id: int = -1):
        """Inicializa ícone de bandeja isolado em thread."""
        assets_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets"))
        icon_path = os.path.join(assets_dir, "icon.png")

        self.systray = SystrayController(
            icon_path=icon_path,
            on_change_layout=lambda l: self._run_on_ui_thread(self.set_layout, l),
            on_change_theme=lambda t: self._run_on_ui_thread(self.set_theme, t),
            on_change_track=lambda tid, m: self._run_on_ui_thread(self.set_track, tid, m),
            on_toggle_click_through=lambda locked: self._run_on_ui_thread(self.toggle_click_through, locked),
            on_toggle_audio_cue=lambda enabled: self._run_on_ui_thread(self.toggle_audio_cue, enabled),
            on_quit=lambda: self._run_on_ui_thread(self.on_close),
            initial_layout=self.active_layout,
            initial_theme=self.active_theme,
            initial_click_through=self.click_through_locked,
            initial_track_id=selected_track_id,
            initial_audio_cue=self.audio_cue_enabled,
        )
        self.systray.start()

    @staticmethod
    def _format_lap_time(ms: Optional[int]) -> str:
        if not ms or ms <= 0:
            return "BEST: --:--.---"
        minutes = ms // 60000
        seconds = (ms % 60000) / 1000.0
        return f"BEST: {minutes:02d}:{seconds:06.3f}"

    @staticmethod
    def _format_delta(delta_ms: Optional[int]) -> tuple[str, str]:
        if delta_ms is None:
            return "", "#a3a3a3"
        sec = delta_ms / 1000.0
        color = "#22c55e" if delta_ms <= 0 else "#ef4444"
        return f"Δ {sec:+.3f}s", color

    def update_ui_loop(self):
        """Loop a ~60 FPS delegando renderização com dirty-checking ao módulo HudLayouts."""
        if not self.running:
            return

        try:
            snap = self.state.get_snapshot()
            base_state = snap.get("base_state", snap["current_state"])
            if base_state == "freia" and self._last_base_state != "freia":
                self._play_brake_cue()
            self._last_base_state = base_state

            self.layouts.render(
                active_layout=self.active_layout,
                snap=snap,
                active_theme=self.active_theme,
                host=self.host,
                port=self.port,
                format_lap_time=self._format_lap_time,
                format_delta=self._format_delta,
            )
        except Exception as e:
            print(f"HUD render error: {e}", file=sys.stderr)
        finally:
            if self.running:
                self.root.after(16, self.update_ui_loop)

    def _periodic_win32_topmost(self):
        """Garante que jogos em Borderless Windowed não cubram o HUD."""
        if self.running and self.win32_mgr:
            self.win32_mgr.force_topmost()
            self.root.after(2000, self._periodic_win32_topmost)

    def on_close(self):
        """Encerra a aplicação de forma graciosa e limpa."""
        self.running = False
        if self.udp_listener:
            self.udp_listener.stop()
        if self.recorder:
            self.recorder.stop()
        if self.systray:
            self.systray.stop()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self):
        """Inicia o listener UDP, as threads auxiliares e o loop do Tkinter."""
        if self.udp_listener:
            self.udp_listener.start()
        self.root.after(16, self.update_ui_loop)
        self.root.after(2000, self._periodic_win32_topmost)
        self.root.mainloop()


def run_demo_mode(initial_layout: int = 1, initial_theme: str = "padrao", audio_cue: bool = False):
    """Modo demonstrativo para visualização de layouts e animações sem o jogo aberto."""
    hud = F1HudOverlay(
        port=0,
        initial_layout=initial_layout,
        initial_theme=initial_theme,
        record_csv=False,
        audio_cue=audio_cue,
    )

    def _demo_loop():
        time.sleep(0.5)
        dist = 0.0
        while hud.running:
            dist = (dist + 25.0) % 5793.0
            speed = 330
            gear = 8
            throttle = 1.0
            brake = 0.0

            if 420.0 <= dist <= 620.0:
                speed = 85
                gear = 2
                throttle = 0.0
                brake = 0.95
            elif 620.0 < dist <= 820.0:
                speed = 140
                gear = 3
                throttle = 0.75
                brake = 0.0

            hud.state.update_telemetry(speed, throttle, brake, 0.0, gear, 11500, 0)
            hud.state.update_lap_data(dist, dist, 1, 45000, 0, True)
            time.sleep(0.05)

    th = threading.Thread(target=_demo_loop, daemon=True)
    th.start()
    hud.run()


def main():
    parser = argparse.ArgumentParser(description="HUD Copiloto F1 (3 Layouts + Temas + Systray)")
    parser.add_argument("--layout", type=int, default=None, choices=[1, 2, 3], help="Layout inicial (1, 2 ou 3)")
    parser.add_argument("--theme", default=None, choices=list(THEMES.keys()), help="Tema de cores inicial")
    parser.add_argument("--port", type=int, default=20777, help="Porta UDP (padrão: 20777)")
    parser.add_argument("--host", default="127.0.0.1", help="IP UDP (padrão: 127.0.0.1)")
    parser.add_argument("--no-record", action="store_true", help="Desativa a gravação de CSV")
    parser.add_argument("--audio", action="store_true", help="Ativa alerta sonoro leve no ponto de frenagem")
    parser.add_argument("--demo", action="store_true", help="Inicia em modo demonstração")
    args = parser.parse_args()

    if args.demo:
        run_demo_mode(initial_layout=args.layout or 1, initial_theme=args.theme or "padrao", audio_cue=args.audio)
    else:
        hud = F1HudOverlay(
            host=args.host,
            port=args.port,
            initial_layout=args.layout,
            initial_theme=args.theme,
            record_csv=not args.no_record,
            audio_cue=True if args.audio else None,
        )
        hud.run()


if __name__ == "__main__":
    main()

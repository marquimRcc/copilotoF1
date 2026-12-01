"""Layouts visuais Tkinter (1: Cards, 2: Barras/LEDs, 3: Cockpit Minimalista) com dirty-checking."""

import tkinter as tk
from typing import Callable, Dict, Tuple

from core.state import THEMES, CornerStateMachine


class HudLayouts:
    """Constrói, estiliza e renderiza os 3 layouts do HUD separadamente da janela principal."""

    def __init__(self, container: tk.Frame, initial_theme: str):
        self.container = container
        self.active_theme = initial_theme
        self._last_rendered: Dict = {}
        self.build_all()

    def build_all(self):
        self._build_layout_1()
        self._build_layout_2()
        self._build_layout_3()

    def clear_cache(self):
        self._last_rendered.clear()

    def show(self, layout_id: int):
        self.f1.pack_forget()
        self.f2.pack_forget()
        self.f3.pack_forget()

        if layout_id == 1:
            self.f1.pack(fill=tk.BOTH, expand=True)
        elif layout_id == 2:
            self.f2.pack(fill=tk.BOTH, expand=True)
        elif layout_id == 3:
            self.f3.pack(fill=tk.BOTH, expand=True)

        self._last_rendered.clear()

    def apply_theme(self, theme_id: str):
        self.active_theme = theme_id
        t = THEMES[theme_id]

        # Layout 2
        self.f2.configure(bg=t["bg"])
        self.f2_leds_frame.configure(bg=t["bg"])
        for c in self.f2_leds:
            c.configure(bg=t["track_bg"])
        self.f2_top.configure(bg=t["bg"])
        self.l2_lbl_corner.configure(fg=t["text"], bg=t["bg"])
        self.l2_lbl_dist.configure(fg=t["muted"], bg=t["bg"])
        self.f2_center.configure(bg=t["bg"])
        self.l2_lbl_action.configure(bg=t["bg"])
        self.l2_progress_canvas.configure(bg=t["track_bg"])
        self.f2_bottom.configure(bg=t["panel_alt"])
        self.l2_lbl_gear_val.configure(fg=t["text"], bg=t["panel_alt"])
        self.l2_lbl_apex_target.configure(fg=t["accent"], bg=t["panel_alt"])
        self.l2_lbl_speed_val.configure(fg=t["text"], bg=t["panel_alt"])

        # Layout 3
        self.f3.configure(bg=t["bg"])
        self.f3_top.configure(bg=t["bg"])
        self.l3_lbl_track.configure(fg=t["text"], bg=t["bg"])
        self.f3_center.configure(bg=t["bg"])
        self.f3_gear_box.configure(bg=t["panel"])
        self.l3_lbl_gear_title.configure(fg=t["dim"], bg=t["panel"])
        self.l3_lbl_gear_big.configure(fg=t["accent"], bg=t["panel"])
        self.f3_info_box.configure(bg=t["bg"])
        self.l3_lbl_action.configure(bg=t["bg"])
        self.l3_lbl_tip.configure(fg=t["muted"], bg=t["bg"])
        self.f3_bottom.configure(bg=t["bg"])
        self.f3_brake_frame.configure(bg=t["bg"])
        self.l3_lbl_brake_title.configure(bg=t["bg"])
        self.l3_canvas_brake.configure(bg=t["track_bg"])
        self.f3_throttle_frame.configure(bg=t["bg"])
        self.l3_lbl_throttle_title.configure(bg=t["bg"])
        self.l3_canvas_throttle.configure(bg=t["track_bg"])

        self._last_rendered.clear()

    # -------------------------------------------------------------
    # LAYOUT 1: CARDS COMPACTOS
    # -------------------------------------------------------------
    def _build_layout_1(self):
        t = THEMES[self.active_theme]
        self.f1 = tk.Frame(self.container, bg=t["reta"]["bg"], padx=16, pady=12)

        self.f1_top = tk.Frame(self.f1, bg=t["reta"]["bg"])
        self.f1_top.pack(fill=tk.X)
        self.l1_lbl_track = tk.Label(self.f1_top, text="MONZA • AGUARDANDO", font=("Helvetica", 10, "bold"), fg=t["reta"]["top"], bg=t["reta"]["bg"])
        self.l1_lbl_track.pack(side=tk.LEFT)
        self.l1_lbl_best = tk.Label(self.f1_top, text="BEST: --:--.---", font=("Courier", 10, "bold"), fg=t["reta"]["sub"], bg=t["reta"]["bg"])
        self.l1_lbl_best.pack(side=tk.LEFT, expand=True)
        self.l1_lbl_dist = tk.Label(self.f1_top, text="--", font=("Helvetica", 10, "bold"), fg=t["reta"]["top"], bg=t["reta"]["bg"])
        self.l1_lbl_dist.pack(side=tk.RIGHT)

        self.f1_center = tk.Frame(self.f1, bg=t["reta"]["bg"])
        self.f1_center.pack(fill=tk.BOTH, expand=True)
        self.l1_lbl_main = tk.Label(self.f1_center, text="RETA", font=("Helvetica", 36, "bold"), fg=t["reta"]["text"], bg=t["reta"]["bg"])
        self.l1_lbl_main.pack(expand=True, pady=(8, 0))
        self.l1_lbl_sub = tk.Label(self.f1_center, text="VELOCIDADE MÁXIMA", font=("Helvetica", 11, "bold"), fg=t["reta"]["sub"], bg=t["reta"]["bg"])
        self.l1_lbl_sub.pack(pady=(0, 8))

        self.f1_bottom = tk.Frame(self.f1, bg=t["reta"]["bg"])
        self.f1_bottom.pack(fill=tk.X)
        self.l1_lbl_speed = tk.Label(self.f1_bottom, text="0 km/h", font=("Courier", 10, "bold"), fg=t["reta"]["top"], bg=t["reta"]["bg"])
        self.l1_lbl_speed.pack(side=tk.LEFT)
        self.l1_lbl_delta = tk.Label(self.f1_bottom, text="", font=("Courier", 10, "bold"), fg=t["reta"]["top"], bg=t["reta"]["bg"])
        self.l1_lbl_delta.pack(side=tk.LEFT, expand=True)
        self.l1_lbl_gear = tk.Label(self.f1_bottom, text="MARCHA: N", font=("Courier", 10, "bold"), fg=t["reta"]["top"], bg=t["reta"]["bg"])
        self.l1_lbl_gear.pack(side=tk.RIGHT)

    # -------------------------------------------------------------
    # LAYOUT 2: BARRA PROGRESSIVA E LEDS
    # -------------------------------------------------------------
    def _build_layout_2(self):
        t = THEMES[self.active_theme]
        self.f2 = tk.Frame(self.container, bg=t["bg"], padx=14, pady=10)

        self.f2_leds_frame = tk.Frame(self.f2, bg=t["bg"])
        self.f2_leds_frame.pack(fill=tk.X, pady=(0, 6))
        self.f2_leds = []
        for _ in range(8):
            canvas = tk.Canvas(self.f2_leds_frame, width=44, height=8, bg=t["track_bg"], highlightthickness=0)
            canvas.pack(side=tk.LEFT, padx=3, expand=True, fill=tk.X)
            self.f2_leds.append(canvas)

        self.f2_top = tk.Frame(self.f2, bg=t["bg"])
        self.f2_top.pack(fill=tk.X)
        self.l2_lbl_corner = tk.Label(self.f2_top, text="C1: VARIANTE RETTIFILO", font=("Helvetica", 10, "bold"), fg=t["text"], bg=t["bg"])
        self.l2_lbl_corner.pack(side=tk.LEFT)
        self.l2_lbl_best = tk.Label(self.f2_top, text="BEST: --:--.---", font=("Courier", 10, "bold"), fg=t["accent"], bg=t["bg"])
        self.l2_lbl_best.pack(side=tk.LEFT, expand=True)
        self.l2_lbl_dist = tk.Label(self.f2_top, text="120m", font=("Courier", 10, "bold"), fg=t["muted"], bg=t["bg"])
        self.l2_lbl_dist.pack(side=tk.RIGHT)

        self.f2_center = tk.Frame(self.f2, bg=t["bg"])
        self.f2_center.pack(fill=tk.BOTH, expand=True, pady=4)
        self.l2_lbl_action = tk.Label(self.f2_center, text="ACELERAR", font=("Helvetica", 24, "bold"), fg=t["text"], bg=t["bg"])
        self.l2_lbl_action.pack(pady=(2, 2))

        self.l2_progress_canvas = tk.Canvas(self.f2_center, height=10, bg=t["track_bg"], highlightthickness=0)
        self.l2_progress_canvas.pack(fill=tk.X, padx=10, pady=2)
        self.l2_bar_rect = self.l2_progress_canvas.create_rectangle(0, 0, 0, 10, fill=t["accent"], width=0)

        self.f2_bottom = tk.Frame(self.f2, bg=t["panel_alt"], padx=8, pady=4)
        self.f2_bottom.pack(fill=tk.X)
        self.l2_lbl_gear_val = tk.Label(self.f2_bottom, text="MARCHA: 8", font=("Helvetica", 9, "bold"), fg=t["text"], bg=t["panel_alt"])
        self.l2_lbl_gear_val.pack(side=tk.LEFT, expand=True)
        self.l2_lbl_apex_target = tk.Label(self.f2_bottom, text="ALVO: 74 km/h", font=("Helvetica", 9, "bold"), fg=t["accent"], bg=t["panel_alt"])
        self.l2_lbl_apex_target.pack(side=tk.LEFT, expand=True)
        self.l2_lbl_speed_val = tk.Label(self.f2_bottom, text="334 km/h", font=("Helvetica", 9, "bold"), fg=t["text"], bg=t["panel_alt"])
        self.l2_lbl_speed_val.pack(side=tk.RIGHT, expand=True)

    # -------------------------------------------------------------
    # LAYOUT 3: COCKPIT MINIMALISTA + FEEDBACK PÓS-VOLTA
    # -------------------------------------------------------------
    def _build_layout_3(self):
        t = THEMES[self.active_theme]
        self.f3 = tk.Frame(self.container, bg=t["bg"], padx=14, pady=10)

        self.f3_top = tk.Frame(self.f3, bg=t["bg"])
        self.f3_top.pack(fill=tk.X, pady=(0, 4))
        self.l3_lbl_track = tk.Label(self.f3_top, text="MONZA • CURVA 1", font=("Helvetica", 10, "bold"), fg=t["text"], bg=t["bg"])
        self.l3_lbl_track.pack(side=tk.LEFT)
        self.l3_lbl_best = tk.Label(self.f3_top, text="BEST: --:--.---", font=("Courier", 10, "bold"), fg=t["accent"], bg=t["bg"])
        self.l3_lbl_best.pack(side=tk.LEFT, expand=True)
        self.l3_badge_status = tk.Label(self.f3_top, text="RETA", font=("Helvetica", 8, "bold"), fg=t["muted"], bg=t["track_bg"], padx=6, pady=1)
        self.l3_badge_status.pack(side=tk.RIGHT)

        self.f3_center = tk.Frame(self.f3, bg=t["bg"])
        self.f3_center.pack(fill=tk.BOTH, expand=True, pady=2)

        self.f3_gear_box = tk.Frame(self.f3_center, bg=t["panel"], padx=14, pady=4, relief=tk.RIDGE, bd=1)
        self.f3_gear_box.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        self.l3_lbl_gear_title = tk.Label(self.f3_gear_box, text="ENGATE", font=("Helvetica", 8), fg=t["dim"], bg=t["panel"])
        self.l3_lbl_gear_title.pack()
        self.l3_lbl_gear_big = tk.Label(self.f3_gear_box, text="8", font=("Helvetica", 32, "bold"), fg=t["accent"], bg=t["panel"])
        self.l3_lbl_gear_big.pack()

        self.f3_info_box = tk.Frame(self.f3_center, bg=t["bg"])
        self.f3_info_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.l3_lbl_action = tk.Label(self.f3_info_box, text="100% ACELERADOR", font=("Helvetica", 16, "bold"), fg=t["text"], bg=t["bg"], anchor="w")
        self.l3_lbl_action.pack(fill=tk.X, pady=(4, 2))
        self.l3_lbl_tip = tk.Label(self.f3_info_box, text="Aguardando 1ª volta...", font=("Helvetica", 9), fg=t["muted"], bg=t["bg"], anchor="w")
        self.l3_lbl_tip.pack(fill=tk.X)

        self.f3_bottom = tk.Frame(self.f3, bg=t["bg"])
        self.f3_bottom.pack(fill=tk.X, pady=(4, 0))

        self.f3_brake_frame = tk.Frame(self.f3_bottom, bg=t["bg"])
        self.f3_brake_frame.pack(fill=tk.X, pady=1)
        self.l3_lbl_brake_title = tk.Label(self.f3_brake_frame, text="FREIO", font=("Courier", 8, "bold"), fg="#ef4444", bg=t["bg"], width=7, anchor="w")
        self.l3_lbl_brake_title.pack(side=tk.LEFT)
        self.l3_canvas_brake = tk.Canvas(self.f3_brake_frame, height=8, bg=t["track_bg"], highlightthickness=0)
        self.l3_canvas_brake.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.l3_brake_rect = self.l3_canvas_brake.create_rectangle(0, 0, 0, 8, fill="#ef4444", width=0)

        self.f3_throttle_frame = tk.Frame(self.f3_bottom, bg=t["bg"])
        self.f3_throttle_frame.pack(fill=tk.X, pady=1)
        self.l3_lbl_throttle_title = tk.Label(self.f3_throttle_frame, text="ACEL.", font=("Courier", 8, "bold"), fg="#22c55e", bg=t["bg"], width=7, anchor="w")
        self.l3_lbl_throttle_title.pack(side=tk.LEFT)
        self.l3_canvas_throttle = tk.Canvas(self.f3_throttle_frame, height=8, bg=t["track_bg"], highlightthickness=0)
        self.l3_canvas_throttle.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.l3_throttle_rect = self.l3_canvas_throttle.create_rectangle(0, 0, 0, 8, fill="#22c55e", width=0)

    def render(
        self,
        active_layout: int,
        snap: Dict,
        active_theme: str,
        host: str,
        port: int,
        format_lap_time: Callable[[int | None], str],
        format_delta: Callable[[int | None], Tuple[str, str]],
    ):
        """Renderiza o layout ativo usando dirty-checking por chave de estado."""
        state = snap["current_state"]
        speed = snap["speed"]
        gear = snap["gear"]
        dist_to_brake = snap["dist_to_brake"]
        next_corner = snap["next_corner"]
        theme = THEMES[active_theme]

        gear_str = "R" if gear == -1 else ("N" if gear == 0 else str(gear))
        corner_num = f"C{next_corner.number}" if next_corner else "RETA"
        corner_name = next_corner.name if next_corner else "RETA DOS BOXES"
        target_gear = next_corner.gear_reference if (next_corner and next_corner.gear_reference) else 3
        is_flat = target_gear >= 8
        dist_str = f"{dist_to_brake:.0f}m" if dist_to_brake < 800 else "--"
        best_str = format_lap_time(snap.get("best_session_lap_ms"))
        delta_str, delta_color = format_delta(snap.get("live_delta_ms"))
        is_invalid = (not snap["is_lap_valid"]) and snap["lap_time_ms"] > 0
        udp_ok = snap.get("udp_connected", False) or port <= 0

        if active_layout == 1:
            self._render_layout_1(
                snap, state, speed, gear, gear_str, dist_to_brake, dist_str,
                corner_num, best_str, delta_str, delta_color, is_invalid, udp_ok,
                active_theme, theme, is_flat, port,
            )
        elif active_layout == 2:
            self._render_layout_2(
                snap, state, speed, gear, gear_str, dist_to_brake, dist_str,
                corner_num, corner_name, next_corner, target_gear, best_str,
                delta_str, delta_color, is_invalid, udp_ok, active_theme, theme, is_flat,
            )
        elif active_layout == 3:
            self._render_layout_3(
                snap, state, gear_str, dist_to_brake, dist_str,
                corner_num, corner_name, target_gear, best_str, delta_str,
                delta_color, is_invalid, udp_ok, active_theme, theme, is_flat, host, port,
            )

    def _render_layout_1(
        self, snap, state, speed, gear, gear_str, dist_to_brake, dist_str,
        corner_num, best_str, delta_str, delta_color, is_invalid, udp_ok,
        active_theme, theme, is_flat, port,
    ):
        color_cfg = theme.get(state, theme["reta"])
        l1_key = (state, speed, gear, dist_str, corner_num, best_str, delta_str, is_invalid, udp_ok, active_theme, is_flat)
        if self._last_rendered.get("l1") == l1_key:
            return
        self._last_rendered["l1"] = l1_key

        self.f1.configure(bg=color_cfg["bg"])
        self.f1_top.configure(bg=color_cfg["bg"])
        self.f1_center.configure(bg=color_cfg["bg"])
        self.f1_bottom.configure(bg=color_cfg["bg"])

        if not udp_ok:
            track_banner = f"{snap['track_name'].upper()} • AGUARDANDO UDP"
        elif is_invalid:
            track_banner = f"{snap['track_name'].upper()} • ✖ INVÁLIDA"
        elif state == "lancamento":
            track_banner = f"{snap['track_name'].upper()} • ABRINDO VOLTA"
        else:
            track_banner = f"{snap['track_name'].upper()} • {corner_num}"

        self.l1_lbl_track.config(text=track_banner, fg="#ef4444" if is_invalid else color_cfg["top"], bg=color_cfg["bg"])
        self.l1_lbl_best.config(text=best_str, fg="#facc15", bg=color_cfg["bg"])
        self.l1_lbl_dist.config(text=dist_str if not is_flat else "--", fg=color_cfg["top"], bg=color_cfg["bg"])
        self.l1_lbl_speed.config(text=f"{speed} km/h", fg=color_cfg["top"], bg=color_cfg["bg"])
        self.l1_lbl_delta.config(text=delta_str, fg=delta_color if state == "reta" else color_cfg["sub"], bg=color_cfg["bg"])
        self.l1_lbl_gear.config(text=f"MARCHA: {gear_str}", fg=color_cfg["top"], bg=color_cfg["bg"])

        target_gear = snap["next_corner"].gear_reference if (snap["next_corner"] and snap["next_corner"].gear_reference) else 3
        if not udp_ok:
            main_txt, sub_txt = "SEM SINAL UDP", f"PORTA {port} • ABRA O F1 25"
        elif is_flat and state in ("reta", "apice", "acelera"):
            main_txt = "CONTORNO A FUNDO" if state in ("apice", "acelera") else "RETA"
            sub_txt = "PÉ EMBAIXO (8ª MARCHA)" if state in ("apice", "acelera") else "ACELERAÇÃO PLENA"
        else:
            state_labels = {
                "reta": ("RETA", f"FRENAGEM EM {dist_str}" if dist_to_brake < 800 else "ACELERAÇÃO PLENA"),
                "preparo": (f"PREPARAR! ({dist_str})", f"ALVO: {target_gear}ª MARCHA"),
                "freia": ("FREIA AGORA!", f"REDUZIR P/ {target_gear}ª MARCHA"),
                "freia_pulse": ("FREIA AGORA!", f"REDUZIR P/ {target_gear}ª MARCHA"),
                "apice": ("ÁPICE / CONTORNO", "SOLTAR FREIO / VIRAR"),
                "acelera": ("ACELERAÇÃO!", "TRACIONAR NA SAÍDA"),
                "lancamento": ("ABRINDO VOLTA", f"PÉ EMBAIXO • LARGADA EM {dist_str}"),
            }
            main_txt, sub_txt = state_labels.get(state, ("RETA", ""))

        self.l1_lbl_main.config(text=main_txt, fg=color_cfg["text"], bg=color_cfg["bg"])
        self.l1_lbl_sub.config(text=sub_txt, fg=color_cfg["sub"], bg=color_cfg["bg"])

    def _render_layout_2(
        self, snap, state, speed, gear, gear_str, dist_to_brake, dist_str,
        corner_num, corner_name, next_corner, target_gear, best_str,
        delta_str, delta_color, is_invalid, udp_ok, active_theme, theme, is_flat,
    ):
        l2_key = (state, speed, gear, dist_str, corner_num, best_str, delta_str, is_invalid, udp_ok, active_theme, is_flat)
        if self._last_rendered.get("l2") == l2_key:
            return
        self._last_rendered["l2"] = l2_key

        corner_banner = f"{corner_num}: {corner_name}".upper()
        if is_invalid:
            corner_banner = f"✖ INV • {corner_banner}"
        self.l2_lbl_corner.config(text=corner_banner, fg="#ef4444" if is_invalid else theme["text"])
        best_txt = f"{best_str} {delta_str}".strip()
        self.l2_lbl_best.config(text=best_txt, fg=delta_color if delta_str else "#facc15", bg=theme["bg"])
        self.l2_lbl_dist.config(text=dist_str if (state in ("reta", "preparo") and not is_flat) else "--")
        self.l2_lbl_gear_val.config(text=f"MARCHA: {gear_str}")
        self.l2_lbl_speed_val.config(text=f"{speed} km/h")

        target_speed = CornerStateMachine.estimate_apex_speed(next_corner) if next_corner else 120
        if is_flat:
            self.l2_lbl_apex_target.config(text=f"ALVO: {target_gear}ª (A FUNDO)")
        else:
            self.l2_lbl_apex_target.config(text=f"ALVO: {target_gear}ª ({target_speed} km/h)")

        off = theme["track_bg"]
        led_colors = {
            "reta": [off] * 8,
            "preparo": ["#f59e0b"] * 5 + [off] * 3,
            "freia": ["#ef4444"] * 8,
            "freia_pulse": ["#ff2800"] * 8,
            "apice": ["#38bdf8"] * 4 + [off] * 4,
            "acelera": ["#22c55e"] * 8,
            "lancamento": ["#f59e0b"] * 4 + [off] * 4,
        }
        colors = led_colors.get(state, led_colors["reta"])
        for i, col in enumerate(colors):
            self.f2_leds[i].configure(bg=col)

        if not udp_ok:
            self.l2_lbl_action.config(text="AGUARDANDO UDP...", fg=theme["muted"])
            bar_color, pct = theme["track_bg"], 0.0
        elif state == "lancamento":
            self.l2_lbl_corner.config(text=f"{snap['track_name'].upper()} • ABRINDO VOLTA")
            self.l2_lbl_dist.config(text=dist_str)
            self.l2_lbl_action.config(text=f"PÉ EMBAIXO / LARGADA EM {dist_str}", fg="#f59e0b")
            self.l2_lbl_apex_target.config(text=f"ALVO: {corner_num} ({corner_name})")
            bar_color, pct = "#f59e0b", max(0.0, min(1.0, 1.0 - (dist_to_brake / 500.0)))
        elif is_flat and state in ("reta", "apice", "acelera"):
            self.l2_lbl_action.config(text="CONTORNO A FUNDO", fg="#22c55e")
            bar_color, pct = "#22c55e", 1.0
        elif state == "reta":
            self.l2_lbl_action.config(text=f"FRENAGEM EM {dist_str}" if dist_to_brake < 800 else "ACELERAR", fg=theme["muted"])
            bar_color, pct = theme["accent"], 0.0
        elif state == "preparo":
            self.l2_lbl_action.config(text=f"PREPARAR FREADA ({dist_str})", fg="#f59e0b")
            bar_color, pct = "#f59e0b", max(0.0, min(1.0, 1.0 - (dist_to_brake / 140.0)))
        elif "freia" in state:
            self.l2_lbl_action.config(text=f"100% FREIO! ({target_gear}ª M)", fg="#ef4444")
            bar_color, pct = "#ef4444", 1.0
        elif state == "apice":
            self.l2_lbl_action.config(text="CONTORNO / ÁPICE", fg="#38bdf8")
            bar_color, pct = "#38bdf8", 0.5
        else:
            self.l2_lbl_action.config(text="TRACIONAR PROGRESSIVO", fg="#22c55e")
            bar_color, pct = "#22c55e", 1.0

        canvas_w = self.l2_progress_canvas.winfo_width()
        if canvas_w <= 1:
            canvas_w = 400
        self.l2_progress_canvas.coords(self.l2_bar_rect, 0, 0, int(pct * canvas_w), 10)
        self.l2_progress_canvas.itemconfig(self.l2_bar_rect, fill=bar_color)

    def _render_layout_3(
        self, snap, state, gear_str, dist_to_brake, dist_str,
        corner_num, corner_name, target_gear, best_str, delta_str,
        delta_color, is_invalid, udp_ok, active_theme, theme, is_flat, host, port,
    ):
        throttle = snap["throttle"]
        brake = snap["brake"]
        feedback = snap["last_lap_feedback"]
        l3_key = (
            state, gear_str, corner_num, dist_str,
            int(throttle * 50), int(brake * 50),
            feedback, best_str, delta_str, is_invalid, udp_ok, active_theme, is_flat,
        )
        if self._last_rendered.get("l3") == l3_key:
            return
        self._last_rendered["l3"] = l3_key

        track_banner_3 = f"{snap['track_name'].upper()} • ABRINDO VOLTA" if state == "lancamento" else f"{snap['track_name'].upper()} • {corner_num}"
        if is_invalid:
            track_banner_3 = f"{snap['track_name'].upper()} • ✖ INVÁLIDA"
        self.l3_lbl_track.config(text=track_banner_3, fg="#ef4444" if is_invalid else theme["text"])
        best_txt_3 = f"{best_str} {delta_str}".strip()
        self.l3_lbl_best.config(text=best_txt_3, fg=delta_color if delta_str else "#facc15", bg=theme["bg"])

        if not udp_ok:
            self.container.configure(highlightbackground=theme["accent"], highlightthickness=1)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text="PORTA", fg=theme["dim"], bg=theme["panel"])
            self.l3_lbl_gear_big.config(text="--", fg=theme["muted"], bg=theme["panel"])
            self.l3_badge_status.config(text="OFFLINE", bg=theme["track_bg"], fg=theme["muted"])
            self.l3_lbl_action.config(text="AGUARDANDO UDP...", fg=theme["muted"])
            self.l3_lbl_tip.config(text=f"Escutando {host}:{port} • Inicie uma sessão no F1 25")
        elif state == "lancamento":
            self.container.configure(highlightbackground=theme["accent"], highlightthickness=1)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text="MARCHA", fg=theme["dim"], bg=theme["panel"])
            self.l3_lbl_gear_big.config(text=gear_str, fg=theme["accent"], bg=theme["panel"])
            self.l3_badge_status.config(text="ABRINDO VOLTA", bg="#78350f", fg="#fef08a")
            self.l3_lbl_action.config(text=f"LARGADA EM {dist_str}", fg="#f59e0b")
            self.l3_lbl_tip.config(text=f"Aceleração plena na reta dos boxes • Foco na entrada de {corner_num} ({corner_name})")
        elif is_flat and state in ("reta", "apice", "acelera"):
            self.container.configure(highlightbackground=theme["accent"], highlightthickness=1)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text="MARCHA", fg=theme["dim"], bg=theme["panel"])
            self.l3_lbl_gear_big.config(text=gear_str, fg=theme["accent"], bg=theme["panel"])
            self.l3_badge_status.config(text="PÉ EMBAIXO", bg="#14532d", fg="#bbf7d0")
            self.l3_lbl_action.config(text="CONTORNO A FUNDO", fg="#22c55e")
            self.l3_lbl_tip.config(text=f"Curva de alta em aceleração plena na {corner_num} ({corner_name})")
        elif state == "reta":
            self.container.configure(highlightbackground=theme["accent"], highlightthickness=1)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text="MARCHA", fg=theme["dim"], bg=theme["panel"])
            self.l3_lbl_gear_big.config(text=gear_str, fg=theme["accent"], bg=theme["panel"])
            self.l3_badge_status.config(text="RETA", bg=theme["track_bg"], fg=theme["muted"])
            if dist_to_brake < 350:
                self.l3_lbl_action.config(text=f"ACEL. (FREIA EM {dist_str})", fg=theme["text"])
                self.l3_lbl_tip.config(text=f"Próxima frenagem para {corner_num} em {dist_str} (Alvo: {target_gear}ª)")
            else:
                self.l3_lbl_action.config(text="100% ACELERADOR", fg=theme["text"])
                self.l3_lbl_tip.config(text=feedback if feedback else f"Traçado livre • Foco na entrada de {corner_num} ({corner_name})")
        elif state == "preparo":
            self.container.configure(highlightbackground="#f59e0b", highlightthickness=2)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text=f"ALVO ({gear_str})", fg="#f59e0b", bg=theme["panel"])
            self.l3_lbl_gear_big.config(text=f"{target_gear}ª", fg="#f59e0b", bg=theme["panel"])
            self.l3_badge_status.config(text="APROXIMAÇÃO", bg="#78350f", fg="#fef08a")
            self.l3_lbl_action.config(text=f"PREPARAR FREADA ({dist_str})", fg="#f59e0b")
            self.l3_lbl_tip.config(text=f"Alinhar volante e reduzir para {target_gear}ª marcha no ápice")
        elif "freia" in state:
            is_pulse = state == "freia_pulse"
            g_bg = "#dc2626" if is_pulse else "#7f1d1d"
            act_fg = "#ffffff" if is_pulse else "#ef4444"
            self.container.configure(highlightbackground="#ef4444", highlightthickness=3)
            self.f3_gear_box.config(bg=g_bg)
            self.l3_lbl_gear_title.config(text=f"REDUZIR ({gear_str})", fg="#ffffff", bg=g_bg)
            self.l3_lbl_gear_big.config(text=f"{target_gear}ª", fg="#ffffff", bg=g_bg)
            self.l3_badge_status.config(text="FREIA AGORA!", bg=g_bg, fg="#ffffff")
            self.l3_lbl_action.config(text="100% FREIO AGORA!", fg=act_fg)
            self.l3_lbl_tip.config(text=f"Frenagem forte em linha reta • Engatar {target_gear}ª marcha")
        elif state == "apice":
            self.container.configure(highlightbackground=theme["accent"], highlightthickness=1)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text=f"CONTORNO ({target_gear}ª)", fg=theme["dim"], bg=theme["panel"])
            self.l3_lbl_gear_big.config(text=gear_str, fg="#38bdf8", bg=theme["panel"])
            self.l3_badge_status.config(text="ÁPICE", bg="#075985", fg="#bae6fd")
            self.l3_lbl_action.config(text="SOLTAR FREIO / VIRAR", fg="#38bdf8")
            self.l3_lbl_tip.config(text="Mire a zebra interna e inicie a retomada suave")
        else:
            self.container.configure(highlightbackground=theme["accent"], highlightthickness=1)
            self.f3_gear_box.config(bg=theme["panel"])
            self.l3_lbl_gear_title.config(text="MARCHA", fg=theme["dim"], bg=theme["panel"])
            self.l3_lbl_gear_big.config(text=gear_str, fg=theme["accent"], bg=theme["panel"])
            self.l3_badge_status.config(text="SAÍDA", bg="#14532d", fg="#bbf7d0")
            self.l3_lbl_action.config(text="TRACIONAR PROGRESSIVO", fg="#22c55e")
            self.l3_lbl_tip.config(text=feedback if feedback else f"Abra o volante e aplique potência máxima na saída da {corner_num}")

        brake_w = self.l3_canvas_brake.winfo_width()
        if brake_w <= 1:
            brake_w = 340
        throttle_w = self.l3_canvas_throttle.winfo_width()
        if throttle_w <= 1:
            throttle_w = 340
        self.l3_canvas_brake.coords(self.l3_brake_rect, 0, 0, int(max(0.0, min(1.0, brake)) * brake_w), 8)
        self.l3_canvas_throttle.coords(self.l3_throttle_rect, 0, 0, int(max(0.0, min(1.0, throttle)) * throttle_w), 8)

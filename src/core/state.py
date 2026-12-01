"""Estado central thread-safe de telemetria e máquina de estados cinemática de curvas."""

from bisect import bisect_left
import csv
import os
import re
import threading
import time
import unicodedata
from typing import Dict, List, Optional, Tuple
from tracks.circuits import (
    AUTO_CIRCUITS_JSON,
    CircuitInfo,
    CornerZone,
    get_circuit_by_track_id,
    register_auto_learned_circuit,
)


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_DATA_DIR = os.path.join(PROJECT_ROOT, "data")


# Cores e temas de interface
THEMES: Dict[str, Dict] = {
    "padrao": {
        "label": "F1 Padrão (Escuro)",
        "bg": "#0d0d0d",
        "panel": "#171717",
        "panel_alt": "#1c1c1c",
        "track_bg": "#262626",
        "text": "#ffffff",
        "muted": "#a3a3a3",
        "dim": "#737373",
        "accent": "#e10600",
        "reta": {"bg": "#0a0a0a", "text": "#a3a3a3", "sub": "#737373", "top": "#525252"},
        "preparo": {"bg": "#d97706", "text": "#000000", "sub": "#1c1917", "top": "#451a03"},
        "freia": {"bg": "#dc2626", "text": "#ffffff", "sub": "#fef2f2", "top": "#7f1d1d"},
        "freia_pulse": {"bg": "#ef4444", "text": "#ffffff", "sub": "#ffffff", "top": "#991b1b"},
        "apice": {"bg": "#0284c7", "text": "#ffffff", "sub": "#e0f2fe", "top": "#075985"},
        "acelera": {"bg": "#16a34a", "text": "#ffffff", "sub": "#f0fdf4", "top": "#14532d"},
        "lancamento": {"bg": "#78350f", "text": "#fef08a", "sub": "#fef9c3", "top": "#fef08a"},
    },
    "ferrari": {
        "label": "Scuderia Ferrari",
        "bg": "#180404",
        "panel": "#290808",
        "panel_alt": "#330a0a",
        "track_bg": "#450f0f",
        "text": "#fff5f5",
        "muted": "#fca5a5",
        "dim": "#f87171",
        "accent": "#ff2800",
        "reta": {"bg": "#180404", "text": "#fca5a5", "sub": "#f87171", "top": "#b91c1c"},
        "preparo": {"bg": "#facc15", "text": "#000000", "sub": "#422006", "top": "#713f12"},
        "freia": {"bg": "#dc2626", "text": "#ffffff", "sub": "#fef2f2", "top": "#7f1d1d"},
        "freia_pulse": {"bg": "#ff2800", "text": "#ffffff", "sub": "#ffffff", "top": "#991b1b"},
        "apice": {"bg": "#0284c7", "text": "#ffffff", "sub": "#e0f2fe", "top": "#075985"},
        "acelera": {"bg": "#16a34a", "text": "#ffffff", "sub": "#f0fdf4", "top": "#14532d"},
        "lancamento": {"bg": "#422006", "text": "#fef08a", "sub": "#fef9c3", "top": "#fef08a"},
    },
    "mercedes": {
        "label": "Mercedes-AMG Petronas",
        "bg": "#041414",
        "panel": "#092424",
        "panel_alt": "#0d3030",
        "track_bg": "#134242",
        "text": "#ecfeff",
        "muted": "#5eead4",
        "dim": "#2dd4bf",
        "accent": "#00d2be",
        "reta": {"bg": "#041414", "text": "#5eead4", "sub": "#2dd4bf", "top": "#0f766e"},
        "preparo": {"bg": "#d97706", "text": "#000000", "sub": "#1c1917", "top": "#451a03"},
        "freia": {"bg": "#dc2626", "text": "#ffffff", "sub": "#fef2f2", "top": "#7f1d1d"},
        "freia_pulse": {"bg": "#ef4444", "text": "#ffffff", "sub": "#ffffff", "top": "#991b1b"},
        "apice": {"bg": "#00a19c", "text": "#ffffff", "sub": "#ccfbf1", "top": "#115e59"},
        "acelera": {"bg": "#10b981", "text": "#ffffff", "sub": "#ecfdf5", "top": "#065f46"},
        "lancamento": {"bg": "#0f3838", "text": "#a7f3d0", "sub": "#ecfdf5", "top": "#a7f3d0"},
    },
    "redbull": {
        "label": "Red Bull Racing",
        "bg": "#060b1e",
        "panel": "#0d1638",
        "panel_alt": "#131f4d",
        "track_bg": "#1e2e6e",
        "text": "#f8fafc",
        "muted": "#93c5fd",
        "dim": "#60a5fa",
        "accent": "#fcd700",
        "reta": {"bg": "#060b1e", "text": "#93c5fd", "sub": "#60a5fa", "top": "#3b82f6"},
        "preparo": {"bg": "#eab308", "text": "#000000", "sub": "#422006", "top": "#713f12"},
        "freia": {"bg": "#e11d48", "text": "#ffffff", "sub": "#fff1f2", "top": "#881337"},
        "freia_pulse": {"bg": "#f43f5e", "text": "#ffffff", "sub": "#ffffff", "top": "#9f1239"},
        "apice": {"bg": "#0284c7", "text": "#ffffff", "sub": "#e0f2fe", "top": "#075985"},
        "acelera": {"bg": "#16a34a", "text": "#ffffff", "sub": "#f0fdf4", "top": "#14532d"},
        "lancamento": {"bg": "#422006", "text": "#fef08a", "sub": "#fef9c3", "top": "#fef08a"},
    },
    "mclaren": {
        "label": "McLaren Papaya",
        "bg": "#130903",
        "panel": "#241205",
        "panel_alt": "#2e1707",
        "track_bg": "#42210a",
        "text": "#fff7ed",
        "muted": "#fdba74",
        "dim": "#fb923c",
        "accent": "#ff8000",
        "reta": {"bg": "#130903", "text": "#fdba74", "sub": "#fb923c", "top": "#c2410c"},
        "preparo": {"bg": "#f59e0b", "text": "#000000", "sub": "#451a03", "top": "#78350f"},
        "freia": {"bg": "#dc2626", "text": "#ffffff", "sub": "#fef2f2", "top": "#7f1d1d"},
        "freia_pulse": {"bg": "#ef4444", "text": "#ffffff", "sub": "#ffffff", "top": "#991b1b"},
        "apice": {"bg": "#0284c7", "text": "#ffffff", "sub": "#e0f2fe", "top": "#075985"},
        "acelera": {"bg": "#16a34a", "text": "#ffffff", "sub": "#f0fdf4", "top": "#14532d"},
        "lancamento": {"bg": "#451a03", "text": "#fed7aa", "sub": "#ffedd5", "top": "#fed7aa"},
    },
    "astonmartin": {
        "label": "Aston Martin Racing",
        "bg": "#02120e",
        "panel": "#06241c",
        "panel_alt": "#092f25",
        "track_bg": "#0f4234",
        "text": "#f0fdf4",
        "muted": "#6ee7b7",
        "dim": "#34d399",
        "accent": "#00594f",
        "reta": {"bg": "#02120e", "text": "#6ee7b7", "sub": "#34d399", "top": "#047857"},
        "preparo": {"bg": "#eab308", "text": "#000000", "sub": "#422006", "top": "#713f12"},
        "freia": {"bg": "#dc2626", "text": "#ffffff", "sub": "#fef2f2", "top": "#7f1d1d"},
        "freia_pulse": {"bg": "#ef4444", "text": "#ffffff", "sub": "#ffffff", "top": "#991b1b"},
        "apice": {"bg": "#0284c7", "text": "#ffffff", "sub": "#e0f2fe", "top": "#075985"},
        "acelera": {"bg": "#10b981", "text": "#ffffff", "sub": "#ecfdf5", "top": "#065f46"},
        "lancamento": {"bg": "#062e26", "text": "#a7f3d0", "sub": "#ecfdf5", "top": "#a7f3d0"},
    },
}


class CornerStateMachine:
    """Máquina de estados cinemática de frenagem e contorno com aritmética modular."""

    # Desaceleração de F1 real com efeito solo e freios de carbono (~3.3G = 32.5 m/s²)
    DECEL_BRAKE_MS2 = 32.5
    # Janela de alerta amarelo / preparação antes do ponto de frenagem (160 metros)
    PREPARATION_WINDOW_M = 160.0
    # Margem proativa de antecipação humana para tempo de percepção e reação motora (~0.3s)
    ANTICIPATION_BRAKE_M = 22.0
    MAX_BRAKE_DIST_M = 260.0
    APEX_PRE_WINDOW_M = 12.0
    APEX_POST_WINDOW_M = 25.0

    @classmethod
    def calculate_braking_distance(cls, current_speed_kmh: int, target_speed_kmh: int) -> float:
        """Calcula a distância ideal e antecipada de frenagem com margem segura."""
        if target_speed_kmh >= 285:
            return 0.0

        v1 = max(0.0, float(current_speed_kmh) / 3.6)
        v2 = max(0.0, float(target_speed_kmh) / 3.6)
        if v1 <= v2:
            return 20.0

        phys_dist = (v1**2 - v2**2) / (2.0 * cls.DECEL_BRAKE_MS2)
        reaction_margin = (v1 * 0.35) + cls.ANTICIPATION_BRAKE_M
        total_dist = phys_dist + reaction_margin
        return max(20.0, min(total_dist, cls.MAX_BRAKE_DIST_M))

    @classmethod
    def estimate_apex_speed(cls, corner: CornerZone) -> int:
        """Estima velocidade de ápice usando referência da curva ou marcha de referência."""
        if corner.apex_speed_reference and corner.apex_speed_reference > 0:
            return int(corner.apex_speed_reference)
        gear = corner.gear_reference or 3
        gear_speeds = {1: 70, 2: 90, 3: 125, 4: 165, 5: 205, 6: 240, 7: 270, 8: 305}
        return gear_speeds.get(gear, 125)

    @classmethod
    def _effective_brake_distance(
        cls,
        corner: CornerZone,
        speed_kmh: int,
        track_len: float,
        ref_brake_distances: Optional[Dict[str, float]] = None,
        ref_apex_speeds: Optional[Dict[str, int]] = None,
    ) -> float:
        """Calcula a distância de frenagem priorizando o ponto real do PB quando disponível."""
        if ref_apex_speeds and corner.number in ref_apex_speeds:
            target_speed = ref_apex_speeds[corner.number]
        else:
            target_speed = cls.estimate_apex_speed(corner)

        effective_speed = speed_kmh if speed_kmh > 0 else target_speed
        phys_dist = cls.calculate_braking_distance(effective_speed, target_speed)

        if ref_brake_distances and corner.number in ref_brake_distances:
            pb_brake_dist = ref_brake_distances[corner.number]
            pb_span = (corner.apex_distance - pb_brake_dist) % track_len
            if 15.0 <= pb_span <= cls.MAX_BRAKE_DIST_M:
                v_ms = max(0.0, float(effective_speed) / 3.6)
                lead = min(12.0, max(4.0, v_ms * 0.14))
                pb_guided = min(cls.MAX_BRAKE_DIST_M, pb_span + lead)
                # Se o piloto vier muito mais rápido que na referência, preserva margem física mínima
                return max(pb_guided, phys_dist * 0.90)

        return phys_dist

    @classmethod
    def update(
        cls,
        lap_distance: float,
        speed_kmh: int,
        circuit: Optional[CircuitInfo],
        current_lap_time_ms: int = 1000,
        driver_status: int = 1,
        previous_state: str = "reta",
        ref_brake_distances: Optional[Dict[str, float]] = None,
        ref_apex_speeds: Optional[Dict[str, int]] = None,
    ) -> tuple[str, Optional[CornerZone], float, float]:
        """Calcula com precisão a máquina de estados de curva e ponto de frenagem."""
        if not circuit or not circuit.corners:
            return "reta", None, 999.0, 999.0

        track_len = max(1000.0, float(circuit.length))
        first_corner = circuit.corners[0]

        # 0. Trava de Volta de Lançamento / Out-Lap / Grid Parado / Boxes / Reiniciar Volta
        if current_lap_time_ms == 0:
            if lap_distance < 0.0:
                dist_to_start_line = abs(lap_distance)
            else:
                dist_to_start_line = (track_len - (lap_distance % track_len)) % track_len
            dist_to_apex = dist_to_start_line + first_corner.apex_distance
            return "lancamento", first_corner, dist_to_start_line, dist_to_apex

        norm_dist = lap_distance % track_len

        # 1. Verifica todas as curvas ativas (suporta zonas limítrofes/tocantes sem esconder próxima curva)
        matching_corners: List[CornerZone] = []
        for corner in circuit.corners:
            corner_len = (corner.end_distance - corner.start_distance) % track_len
            progress_in_corner = (norm_dist - corner.start_distance) % track_len
            if progress_in_corner <= corner_len:
                matching_corners.append(corner)

        active_corner: Optional[CornerZone] = None
        if len(matching_corners) == 1:
            active_corner = matching_corners[0]
        elif len(matching_corners) > 1:
            ahead = [c for c in matching_corners if ((c.apex_distance - norm_dist) % track_len) <= (track_len / 2)]
            if ahead:
                active_corner = min(ahead, key=lambda c: (c.apex_distance - norm_dist) % track_len)
            else:
                active_corner = min(matching_corners, key=lambda c: (norm_dist - c.apex_distance) % track_len)

        if active_corner:
            is_flat = (active_corner.gear_reference or 3) >= 8
            fwd_apex = (active_corner.apex_distance - norm_dist) % track_len
            is_before_apex = fwd_apex <= (track_len / 2)
            past_apex = (norm_dist - active_corner.apex_distance) % track_len

            if (is_before_apex and fwd_apex <= cls.APEX_PRE_WINDOW_M) or (
                not is_before_apex and past_apex <= cls.APEX_POST_WINDOW_M
            ):
                return "apice", active_corner, 0.0, 0.0

            if not is_before_apex and past_apex > cls.APEX_POST_WINDOW_M:
                return "acelera", active_corner, 0.0, 0.0

            if is_flat:
                return "acelera", active_corner, 0.0, fwd_apex

            brake_dist = cls._effective_brake_distance(
                active_corner,
                speed_kmh,
                track_len,
                ref_brake_distances=ref_brake_distances,
                ref_apex_speeds=ref_apex_speeds,
            )
            dist_to_brake = max(0.0, fwd_apex - brake_dist)

            # Histerese estrita: se já disparou freio antes do ápice, mantém freio até entrar no ápice
            if previous_state in ("freia", "freia_pulse") and is_before_apex and fwd_apex <= cls.MAX_BRAKE_DIST_M:
                return "freia", active_corner, 0.0, fwd_apex

            if fwd_apex <= (brake_dist + 3.0):
                return "freia", active_corner, 0.0, fwd_apex
            if dist_to_brake <= cls.PREPARATION_WINDOW_M:
                return "preparo", active_corner, dist_to_brake, fwd_apex
            return "reta", active_corner, dist_to_brake, fwd_apex

        # 2. Fora de zona de curva: procura o próximo ápice à frente
        closest_corner: Optional[CornerZone] = None
        min_forward_apex = float("inf")

        for corner in circuit.corners:
            fwd_apex = (corner.apex_distance - norm_dist) % track_len
            if fwd_apex < min_forward_apex:
                min_forward_apex = fwd_apex
                closest_corner = corner

        if not closest_corner:
            closest_corner = first_corner
            min_forward_apex = (first_corner.apex_distance - norm_dist) % track_len

        is_flat = (closest_corner.gear_reference or 3) >= 8
        if is_flat:
            return "reta", closest_corner, 999.0, min_forward_apex

        brake_dist = cls._effective_brake_distance(
            closest_corner,
            speed_kmh,
            track_len,
            ref_brake_distances=ref_brake_distances,
            ref_apex_speeds=ref_apex_speeds,
        )
        dist_to_brake = max(0.0, min_forward_apex - brake_dist)

        if (
            previous_state in ("freia", "freia_pulse")
            and min_forward_apex <= cls.MAX_BRAKE_DIST_M
            and min_forward_apex > cls.APEX_PRE_WINDOW_M
        ):
            return "freia", closest_corner, 0.0, min_forward_apex

        if min_forward_apex <= (brake_dist + 3.0):
            return "freia", closest_corner, 0.0, min_forward_apex

        if dist_to_brake <= cls.PREPARATION_WINDOW_M:
            return "preparo", closest_corner, dist_to_brake, min_forward_apex

        return "reta", closest_corner, dist_to_brake, min_forward_apex


class AutoCornerLearner:
    """Aprende automaticamente o traçado e zonas de frenagem em pistas desconhecidas."""

    def __init__(self, track_id: int, track_name: str, track_length: int):
        self.track_id = track_id
        self.track_name = track_name
        self.track_length = max(1000, int(track_length))
        self.active_braking = False
        self.current_zone_start = 0.0
        self.current_zone_min_speed = 999
        self.current_zone_min_speed_dist = 0.0
        self.current_zone_min_gear = 8
        self.detected_corners: List[CornerZone] = []

    def feed_sample(self, lap_distance: float, speed: int, brake: float, throttle: float, gear: int):
        """Monitora telemetria para isolar zonas de frenagem e ápice (suporta wrap-around)."""
        norm_dist = lap_distance % self.track_length
        if brake >= 0.25:
            if not self.active_braking:
                self.active_braking = True
                self.current_zone_start = norm_dist
                self.current_zone_min_speed = speed
                self.current_zone_min_speed_dist = norm_dist
                self.current_zone_min_gear = gear if gear > 0 else 3
            else:
                if speed < self.current_zone_min_speed:
                    self.current_zone_min_speed = speed
                    self.current_zone_min_speed_dist = norm_dist
                    if gear > 0:
                        self.current_zone_min_gear = gear

        elif self.active_braking and (throttle >= 0.60 or brake < 0.05):
            end_dist = norm_dist
            zone_len = (end_dist - self.current_zone_start) % self.track_length
            if 30.0 <= zone_len <= 700.0:
                c_idx = len(self.detected_corners) + 1
                corner = CornerZone(
                    number=str(c_idx),
                    name=f"Curva {c_idx}",
                    start_distance=round(self.current_zone_start, 1),
                    apex_distance=round(self.current_zone_min_speed_dist, 1),
                    end_distance=round((end_dist + 50.0) % self.track_length, 1),
                    gear_reference=self.current_zone_min_gear,
                    apex_speed_reference=self.current_zone_min_speed,
                )
                self.detected_corners.append(corner)
            self.active_braking = False

    def finalize(self, persist_path: Optional[str] = None) -> CircuitInfo:
        """Gera e registra o CircuitInfo com as curvas aprendidas."""
        ordered = sorted(self.detected_corners, key=lambda c: c.start_distance)
        circuit = CircuitInfo(
            track_id=self.track_id,
            name=self.track_name,
            length=self.track_length,
            corners=ordered,
            is_auto_learned=True,
        )
        register_auto_learned_circuit(circuit, persist_path=persist_path)
        return circuit


def _normalize_slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")


def _track_slug_candidates(track_id: int) -> List[str]:
    candidates: List[str] = []
    explicit = {
        0: ["melbourne", "australia"],
        3: ["bahrein", "bahrain", "sakhir"],
        11: ["monza", "italia", "italy"],
        16: ["interlagos", "brasil", "brazil"],
        17: ["red_bull_ring", "austria"],
    }
    candidates.extend(explicit.get(track_id, []))

    c = get_circuit_by_track_id(track_id)
    if c and c.name:
        candidates.append(_normalize_slug(c.name))
        candidates.append(_normalize_slug(c.name.split()[0]))

    try:
        from packets.session import TRACK_NAMES

        if track_id in TRACK_NAMES:
            candidates.append(_normalize_slug(TRACK_NAMES[track_id]))
            candidates.append(_normalize_slug(TRACK_NAMES[track_id].split("(")[0]))
    except Exception:
        pass

    return [s for s in dict.fromkeys(candidates) if s]


def find_best_recorded_lap(track_id: int, data_dir: Optional[str] = None) -> Tuple[Optional[int], Optional[str]]:
    """Busca a melhor volta VÁLIDA registrada em CSV para o circuito informado."""
    target_dir = data_dir or DEFAULT_DATA_DIR
    if not os.path.exists(target_dir):
        return None, None

    slugs = _track_slug_candidates(track_id)
    if not slugs:
        return None, None

    best_ms: Optional[int] = None
    best_path: Optional[str] = None

    for fname in sorted(os.listdir(target_dir)):
        if not (fname.startswith("volta_") and fname.endswith(".csv") and "_valida_" in fname):
            continue
        norm_fname = _normalize_slug(fname)
        if not any(s in norm_fname for s in slugs):
            continue

        fpath = os.path.join(target_dir, fname)
        try:
            lap_ms = 0
            last_valid = 1
            with open(fpath, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    t = int(row.get("lap_time_ms", 0) or 0)
                    if t > lap_ms:
                        lap_ms = t
                    last_valid = int(row.get("is_valid", 1) or 0)
            if lap_ms > 0 and last_valid == 1:
                if best_ms is None or lap_ms < best_ms:
                    best_ms = lap_ms
                    best_path = fpath
        except Exception:
            continue

    return best_ms, best_path


def find_best_recorded_lap_ms(track_id: int, data_dir: Optional[str] = None) -> Optional[int]:
    """Busca apenas o tempo (ms) da volta mais rápida válida registrada para o circuito."""
    best_ms, _ = find_best_recorded_lap(track_id, data_dir=data_dir)
    return best_ms


class TelemetryState:
    """Estado thread-safe completo da aplicação consumido pela UI e threads de background."""

    def __init__(self, initial_layout: int = 1, initial_theme: str = "padrao"):
        self._lock = threading.Lock()

        # Telemetria do carro
        self.speed: int = 0
        self.throttle: float = 0.0
        self.brake: float = 0.0
        self.steer: float = 0.0
        self.gear: int = 0
        self.engine_rpm: int = 0
        self.drs: int = 0

        # Volta
        self.lap_distance: float = 0.0
        self.total_distance: float = 0.0
        self.current_lap_num: int = 0
        self.lap_time_ms: int = 0
        self.last_lap_time_ms: int = 0
        self.is_lap_valid: bool = True
        self.driver_status: int = 1  # 1=Flying Lap, 2=In-lap, 3=Out-lap, 4=On track

        # Circuito e Sessão
        self.track_id: int = 11  # Padrão: Monza
        self.track_name: str = "Monza"
        self.track_length: int = 5793
        self.session_time: float = 0.0
        self.manual_track_override: bool = False
        self.circuit: Optional[CircuitInfo] = get_circuit_by_track_id(11)
        self.last_packet_time: float = 0.0

        # Máquina de estados
        self.current_state: str = "reta"
        self.next_corner: Optional[CornerZone] = None
        self.dist_to_brake: float = 999.0
        self.dist_to_apex: float = 999.0
        self.pulse_counter: int = 0

        # Pós-volta, PB e Delta ao vivo
        self.best_session_lap_ms: Optional[int] = find_best_recorded_lap_ms(11)
        self.last_lap_feedback: str = ""
        self.live_delta_ms: Optional[int] = None
        self._ref_distances: List[float] = []
        self._ref_times_ms: List[int] = []
        self._ref_brake_distances: Dict[str, float] = {}
        self._ref_apex_speeds: Dict[str, int] = {}

        # UI e Temas
        self.active_layout: int = initial_layout
        self.active_theme: str = initial_theme
        self.locked_click_through: bool = False

        # Auto Learner
        self.auto_learner: Optional[AutoCornerLearner] = None

    def _compute_live_delta_locked(self, lap_dist: float, lap_time_ms: int) -> Optional[int]:
        if lap_time_ms <= 0 or lap_dist < 0.0 or len(self._ref_distances) < 2:
            return None
        idx = bisect_left(self._ref_distances, lap_dist)
        if idx <= 0:
            ref_t = self._ref_times_ms[0]
        elif idx >= len(self._ref_distances):
            ref_t = self._ref_times_ms[-1]
        else:
            d0, d1 = self._ref_distances[idx - 1], self._ref_distances[idx]
            t0, t1 = self._ref_times_ms[idx - 1], self._ref_times_ms[idx]
            if d1 > d0:
                ratio = (lap_dist - d0) / (d1 - d0)
                ref_t = int(t0 + ratio * (t1 - t0))
            else:
                ref_t = t0
        return lap_time_ms - ref_t

    @staticmethod
    def _extract_pb_corner_refs(circuit: Optional[CircuitInfo], ref_points: List) -> Tuple[Dict[str, float], Dict[str, int]]:
        """Extrai ponto real de frenagem e velocidade de ápice por curva da volta de referência."""
        brake_map: Dict[str, float] = {}
        speed_map: Dict[str, int] = {}
        if not circuit or not circuit.corners or not ref_points:
            return brake_map, speed_map

        track_len = float(max(1000, circuit.length))
        for corner in circuit.corners:
            if (corner.gear_reference or 3) >= 8:
                continue
            win_len = (corner.end_distance - corner.start_distance) % track_len
            zone = [
                p
                for p in ref_points
                if p.lap_distance >= 0.0 and ((p.lap_distance % track_len) - corner.start_distance) % track_len <= win_len
            ]
            if zone:
                speed_map[corner.number] = int(min(p.speed for p in zone))

            search_start = (corner.start_distance - 80.0) % track_len
            entry_len = (corner.apex_distance - search_start) % track_len
            entry = [
                p
                for p in ref_points
                if p.lap_distance >= 0.0 and ((p.lap_distance % track_len) - search_start) % track_len <= entry_len
            ]
            entry.sort(key=lambda p: ((p.lap_distance % track_len) - search_start) % track_len)
            for p in entry:
                if p.brake >= 0.20:
                    brake_map[corner.number] = float(p.lap_distance)
                    break
        return brake_map, speed_map

    def set_reference_lap(
        self,
        track_id: int,
        best_time_ms: Optional[int],
        ref_points: Optional[List] = None,
    ):
        """Atualiza o melhor tempo e pontos de referência para delta ao vivo e freada PB."""
        with self._lock:
            if track_id != self.track_id:
                return
            circuit = self.circuit
            self.best_session_lap_ms = best_time_ms
            if ref_points:
                ordered = sorted(
                    ((float(p.lap_distance), int(p.lap_time_ms)) for p in ref_points if p.lap_distance >= 0.0),
                    key=lambda item: item[0],
                )
                self._ref_distances = [d for d, _ in ordered]
                self._ref_times_ms = [t for _, t in ordered]
                self._ref_brake_distances, self._ref_apex_speeds = self._extract_pb_corner_refs(circuit, ref_points)
            else:
                self._ref_distances = []
                self._ref_times_ms = []
                self._ref_brake_distances = {}
                self._ref_apex_speeds = {}
                self.live_delta_ms = None

    def update_best_session_lap(self, lap_time_ms: int):
        """Atualiza o PB da sessão de forma thread-safe caso seja mais rápido."""
        if lap_time_ms <= 0:
            return
        with self._lock:
            if self.best_session_lap_ms is None or lap_time_ms < self.best_session_lap_ms:
                self.best_session_lap_ms = lap_time_ms

    def get_recording_context(self) -> Dict:
        """Retorna contexto atômico para gravação de amostras UDP sem expor atributos sem lock."""
        with self._lock:
            return {
                "track_id": self.track_id,
                "track_name": self.track_name,
                "track_length": self.track_length,
                "lap_distance": self.lap_distance,
                "current_lap_num": self.current_lap_num,
                "lap_time_ms": self.lap_time_ms,
                "is_lap_valid": self.is_lap_valid,
            }

    def update_telemetry(self, speed: int, throttle: float, brake: float, steer: float, gear: int, rpm: int, drs: int):
        with self._lock:
            self.last_packet_time = time.monotonic()
            self.speed = speed
            self.throttle = throttle
            self.brake = brake
            self.steer = steer
            self.gear = gear
            self.engine_rpm = rpm
            self.drs = drs

            if self.auto_learner and self.lap_time_ms > 0:
                self.auto_learner.feed_sample(self.lap_distance, speed, brake, throttle, gear)

            st, corner, d_brake, d_apex = CornerStateMachine.update(
                self.lap_distance,
                self.speed,
                self.circuit,
                self.lap_time_ms,
                self.driver_status,
                previous_state=self.current_state,
                ref_brake_distances=self._ref_brake_distances,
                ref_apex_speeds=self._ref_apex_speeds,
            )
            self.current_state = st
            self.next_corner = corner
            self.dist_to_brake = d_brake
            self.dist_to_apex = d_apex

    def update_lap_data(
        self,
        lap_dist: float,
        total_dist: float,
        lap_num: int,
        lap_time_ms: int,
        last_time_ms: int,
        is_valid: bool,
        driver_status: int = 1,
    ):
        with self._lock:
            self.last_packet_time = time.monotonic()
            track_len = float(self.circuit.length) if (self.circuit and self.circuit.length) else 4300.0
            dist_delta = lap_dist - self.lap_distance
            is_finish_line_cross = self.lap_distance > (track_len - 120.0) and lap_dist < 120.0
            is_restart = (self.lap_time_ms > 0 and lap_time_ms == 0) or (
                self.lap_distance > 0 and abs(dist_delta) > 50.0 and not is_finish_line_cross
            )
            if is_restart:
                self.current_state = "lancamento" if lap_time_ms == 0 else "reta"

            self.lap_distance = lap_dist
            self.total_distance = total_dist
            self.current_lap_num = lap_num
            self.lap_time_ms = lap_time_ms
            self.last_lap_time_ms = last_time_ms
            self.is_lap_valid = is_valid
            self.driver_status = driver_status
            self.live_delta_ms = self._compute_live_delta_locked(lap_dist, lap_time_ms)

            st, corner, d_brake, d_apex = CornerStateMachine.update(
                self.lap_distance,
                self.speed,
                self.circuit,
                self.lap_time_ms,
                self.driver_status,
                previous_state=self.current_state,
                ref_brake_distances=self._ref_brake_distances,
                ref_apex_speeds=self._ref_apex_speeds,
            )
            self.current_state = st
            self.next_corner = corner
            self.dist_to_brake = d_brake
            self.dist_to_apex = d_apex

    def set_session_info(self, track_id: int, track_name: str, track_length: int):
        need_best_lookup = False
        with self._lock:
            self.last_packet_time = time.monotonic()
            if not self.manual_track_override:
                track_changed = self.track_id != track_id
                self.track_id = track_id
                self.track_name = track_name
                self.track_length = track_length
                self.circuit = get_circuit_by_track_id(track_id)
                if track_changed:
                    self.best_session_lap_ms = None
                    self._ref_distances = []
                    self._ref_times_ms = []
                    self._ref_brake_distances = {}
                    self._ref_apex_speeds = {}
                    self.live_delta_ms = None
                    need_best_lookup = True
                elif self.best_session_lap_ms is None:
                    need_best_lookup = True
                if not self.circuit or not self.circuit.corners:
                    self.auto_learner = AutoCornerLearner(track_id, track_name, track_length)
                else:
                    self.auto_learner = None

        if need_best_lookup:
            best_ms = find_best_recorded_lap_ms(track_id)
            if best_ms is not None:
                with self._lock:
                    if not self.manual_track_override and self.track_id == track_id and self.best_session_lap_ms is None:
                        self.best_session_lap_ms = best_ms

    def set_manual_track(self, track_id: int):
        best_ms = find_best_recorded_lap_ms(track_id)
        with self._lock:
            self.manual_track_override = True
            self.track_id = track_id
            self.circuit = get_circuit_by_track_id(track_id)
            if self.circuit:
                self.track_name = self.circuit.name
                self.track_length = self.circuit.length
            self.best_session_lap_ms = best_ms
            self._ref_distances = []
            self._ref_times_ms = []
            self._ref_brake_distances = {}
            self._ref_apex_speeds = {}
            self.live_delta_ms = None
            self.next_corner = None

    def set_auto_track_detection(self):
        with self._lock:
            tid = self.track_id
        best_ms = find_best_recorded_lap_ms(tid)
        with self._lock:
            self.manual_track_override = False
            self.circuit = get_circuit_by_track_id(self.track_id)
            self.best_session_lap_ms = best_ms
            self._ref_distances = []
            self._ref_times_ms = []
            self._ref_brake_distances = {}
            self._ref_apex_speeds = {}
            self.live_delta_ms = None

    def set_theme(self, theme_key: str):
        with self._lock:
            if theme_key in THEMES:
                self.active_theme = theme_key

    def set_layout(self, layout_id: int):
        with self._lock:
            if layout_id in (1, 2, 3):
                self.active_layout = layout_id

    def set_click_through(self, locked: bool):
        with self._lock:
            self.locked_click_through = locked

    def set_lap_feedback(self, feedback: str):
        with self._lock:
            self.last_lap_feedback = feedback

    def finalize_auto_learning(self, persist: bool = True):
        """Finaliza o aprendizado automático e ativa (e opcionalmente persiste) o traçado."""
        with self._lock:
            if self.auto_learner and self.auto_learner.detected_corners:
                learned = self.auto_learner.finalize(persist_path=AUTO_CIRCUITS_JSON if persist else None)
                self.circuit = learned
                self.auto_learner = None

    def get_snapshot(self) -> Dict:
        """Copia atômica do estado para a thread da interface gráfica Tkinter (sem mutação)."""
        now = time.monotonic()
        pulse = int(now * 2.0) % 2 == 1

        with self._lock:
            state = self.current_state
            if state == "freia" and pulse:
                state = "freia_pulse"

            udp_connected = self.last_packet_time > 0.0 and (now - self.last_packet_time) <= 2.5

            return {
                "speed": self.speed,
                "throttle": self.throttle,
                "brake": self.brake,
                "steer": self.steer,
                "gear": self.gear,
                "engine_rpm": self.engine_rpm,
                "drs": self.drs,
                "lap_distance": self.lap_distance,
                "lap_number": self.current_lap_num,
                "lap_time_ms": self.lap_time_ms,
                "last_lap_time_ms": self.last_lap_time_ms,
                "is_lap_valid": self.is_lap_valid,
                "track_id": self.track_id,
                "track_name": self.track_name,
                "track_length": self.track_length,
                "current_state": state,
                "base_state": self.current_state,
                "next_corner": self.next_corner,
                "dist_to_brake": self.dist_to_brake,
                "dist_to_apex": self.dist_to_apex,
                "active_layout": self.active_layout,
                "active_theme": self.active_theme,
                "locked_click_through": self.locked_click_through,
                "last_lap_feedback": self.last_lap_feedback,
                "best_session_lap_ms": self.best_session_lap_ms,
                "live_delta_ms": self.live_delta_ms,
                "udp_connected": udp_connected,
                "driver_status": self.driver_status,
            }

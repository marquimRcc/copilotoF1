"""Definição de circuitos e zonas de curvas (F1 25) com suporte a JSON e auto-aprendizado."""

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_CIRCUITS_JSON = os.path.join(PROJECT_ROOT, "config", "circuits_f125.json")
AUTO_CIRCUITS_JSON = os.path.join(PROJECT_ROOT, "config", "auto_circuits.json")


@dataclass
class CornerZone:
    number: str
    name: str
    start_distance: float
    apex_distance: float
    end_distance: float
    gear_reference: Optional[int] = None
    apex_speed_reference: Optional[int] = None


@dataclass
class CircuitInfo:
    track_id: int
    name: str
    length: int
    corners: List[CornerZone] = field(default_factory=list)
    country: str = ""
    is_auto_learned: bool = False


# Dicionário global de circuitos em memória
CIRCUITS: Dict[int, CircuitInfo] = {}


def _parse_circuits_payload(data: dict) -> Dict[int, CircuitInfo]:
    parsed: Dict[int, CircuitInfo] = {}
    circuits_raw = data.get("circuits", {})
    for str_id, cdata in circuits_raw.items():
        tid = int(str_id)
        corners = [
            CornerZone(
                number=c["number"],
                name=c["name"],
                start_distance=float(c["start_distance"]),
                apex_distance=float(c["apex_distance"]),
                end_distance=float(c["end_distance"]),
                gear_reference=c.get("gear_reference"),
                apex_speed_reference=c.get("apex_speed_reference"),
            )
            for c in cdata.get("corners", [])
        ]
        parsed[tid] = CircuitInfo(
            track_id=tid,
            name=cdata.get("name", f"Circuito {tid}"),
            length=int(cdata.get("length", 5000)),
            corners=corners,
            country=cdata.get("country", ""),
            is_auto_learned=bool(cdata.get("is_auto_learned", False)),
        )
    return parsed


def load_circuits_from_json(json_path: str = DEFAULT_CIRCUITS_JSON) -> Dict[int, CircuitInfo]:
    """Carrega circuitos a partir do arquivo JSON oficial e sobrepõe pistas auto-aprendidas."""
    global CIRCUITS
    circuits_dict: Dict[int, CircuitInfo] = {}

    candidates = [
        json_path,
        os.path.join(PROJECT_ROOT, json_path),
        os.path.join(os.getcwd(), json_path),
    ]

    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8-sig") as f:
                    circuits_dict.update(_parse_circuits_payload(json.load(f)))
                break
            except Exception:
                pass

    if os.path.exists(AUTO_CIRCUITS_JSON):
        try:
            with open(AUTO_CIRCUITS_JSON, "r", encoding="utf-8-sig") as f:
                for tid, cinfo in _parse_circuits_payload(json.load(f)).items():
                    if tid not in circuits_dict or not circuits_dict[tid].corners:
                        circuits_dict[tid] = cinfo
        except Exception:
            pass

    # Garante pelo menos as pistas essenciais se o arquivo falhar
    if 11 not in circuits_dict:
        circuits_dict[11] = CircuitInfo(
            track_id=11,
            name="Monza",
            length=5793,
            corners=[
                CornerZone(number="1-2", name="Variante del Rettifilo", start_distance=420.0, apex_distance=620.0, end_distance=850.0, gear_reference=2),
                CornerZone(number="3", name="Curva Grande (Biassono)", start_distance=950.0, apex_distance=1250.0, end_distance=1500.0, gear_reference=8),
                CornerZone(number="4-5", name="Variante della Roggia", start_distance=1600.0, apex_distance=1820.0, end_distance=2000.0, gear_reference=3),
                CornerZone(number="6-7", name="Curve di Lesmo (1 e 2)", start_distance=2150.0, apex_distance=2550.0, end_distance=2850.0, gear_reference=5),
                CornerZone(number="8-10", name="Variante Ascari", start_distance=3480.0, apex_distance=3780.0, end_distance=4050.0, gear_reference=5),
                CornerZone(number="11", name="Curva Alboreto (Parabolica)", start_distance=4900.0, apex_distance=5200.0, end_distance=5550.0, gear_reference=5),
            ],
        )

    CIRCUITS.clear()
    CIRCUITS.update(circuits_dict)
    return CIRCUITS


# Inicialização automática ao importar
load_circuits_from_json()


def get_circuit_by_track_id(track_id: int) -> Optional[CircuitInfo]:
    """Retorna as informações do circuito pelo seu trackId oficial da Codemasters/EA."""
    if not CIRCUITS:
        load_circuits_from_json()
    return CIRCUITS.get(track_id)


def register_auto_learned_circuit(circuit: CircuitInfo, persist_path: Optional[str] = None):
    """Registra em memória (e opcionalmente persiste em JSON) um circuito calibrado automaticamente."""
    global CIRCUITS
    CIRCUITS[circuit.track_id] = circuit
    if persist_path:
        try:
            payload = {"circuits": {}}
            if os.path.exists(persist_path):
                with open(persist_path, "r", encoding="utf-8-sig") as f:
                    payload = json.load(f)
            payload.setdefault("circuits", {})[str(circuit.track_id)] = {
                "track_id": circuit.track_id,
                "name": circuit.name,
                "country": circuit.country,
                "length": circuit.length,
                "is_auto_learned": True,
                "corners": [
                    {
                        "number": c.number,
                        "name": c.name,
                        "start_distance": c.start_distance,
                        "apex_distance": c.apex_distance,
                        "end_distance": c.end_distance,
                        "gear_reference": c.gear_reference,
                        "apex_speed_reference": c.apex_speed_reference,
                    }
                    for c in circuit.corners
                ],
            }
            os.makedirs(os.path.dirname(os.path.abspath(persist_path)), exist_ok=True)
            with open(persist_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

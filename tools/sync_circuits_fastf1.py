"""
Extrator e sanitizador de pontos de frenagem e marchas da telemetria oficial FastF1 para o F1 25.
Garante zonas de curva não sobrepostas (start < apex < end e prev.end <= next.start).
"""

import argparse
import json
import os
from typing import Dict, List, Tuple


F125_TRACK_MAP: Dict[int, Tuple[str, str, str, int]] = {
    0: ("Australia", "Melbourne", "Austrália", 5278),
    2: ("China", "Shanghai", "China", 5451),
    3: ("Bahrain", "Bahrein (Sakhir)", "Bahrein", 5412),
    4: ("Spain", "Barcelona (Catalunya)", "Espanha", 4657),
    5: ("Monaco", "Monaco", "Mônaco", 3337),
    6: ("Canada", "Montreal (Gilles Villeneuve)", "Canadá", 4361),
    7: ("British", "Silverstone", "Grã-Bretanha", 5891),
    9: ("Hungary", "Hungaroring", "Hungria", 4381),
    10: ("Belgium", "Spa-Francorchamps", "Bélgica", 7004),
    11: ("Italy", "Monza", "Itália", 5793),
    12: ("Singapore", "Singapore (Marina Bay)", "Singapura", 4940),
    13: ("Japan", "Suzuka", "Japão", 5807),
    14: ("Abu Dhabi", "Yas Marina (Abu Dhabi)", "Emirados Árabes", 5281),
    15: ("United States", "Austin (COTA)", "EUA", 5513),
    16: ("Brazil", "Interlagos", "Brasil", 4309),
    17: ("Austria", "Red Bull Ring", "Áustria", 4318),
    19: ("Mexico", "Mexico City (Hermanos Rodríguez)", "México", 4304),
    20: ("Azerbaijan", "Baku City Circuit", "Azerbaijão", 6003),
    26: ("Netherlands", "Zandvoort", "Holanda", 4259),
    27: ("Emilia Romagna", "Imola (Enzo e Dino Ferrari)", "Itália", 4909),
    29: ("Saudi Arabia", "Jeddah Corniche", "Arábia Saudita", 6174),
    30: ("Miami", "Miami International Autodrome", "EUA", 5412),
    31: ("Las Vegas", "Las Vegas Strip Circuit", "EUA", 6201),
    32: ("Qatar", "Losail (Lusail)", "Catar", 5419),
}


def sanitize_corners(corners: List[Dict], track_length: int, merge_distance_m: float = 95.0) -> List[Dict]:
    """Agrupa complexos acoplados e elimina qualquer sobreposição garantindo start < apex < end."""
    if not corners:
        return []

    ordered = sorted([dict(c) for c in corners], key=lambda c: float(c["apex_distance"]))

    # 1. Agrupa cadeias de 2+ curvas muito próximas (< merge_distance_m entre ápices
    #    ou cujo ponto de frenagem já começa antes/no ápice anterior)
    merged: List[Dict] = []
    i = 0
    while i < len(ordered):
        group = [ordered[i]]
        j = i + 1
        while j < len(ordered):
            prev = group[-1]
            nxt = ordered[j]
            apex_gap = float(nxt["apex_distance"]) - float(prev["apex_distance"])
            same_brake_zone = float(nxt["start_distance"]) <= float(prev["apex_distance"]) + 10.0
            if apex_gap < merge_distance_m or same_brake_zone:
                group.append(nxt)
                j += 1
            else:
                break

        first = group[0]
        last = group[-1]
        if len(group) == 1:
            merged.append(first)
        else:
            first_num = str(first["number"]).split("-")[0]
            last_num = str(last["number"]).split("-")[-1]
            comb_num = f"{first_num}-{last_num}" if first_num != last_num else str(first["number"])
            gears = [int(g["gear_reference"]) for g in group if g.get("gear_reference")]
            speeds = [int(g["apex_speed_reference"]) for g in group if g.get("apex_speed_reference")]
            item = {
                "number": comb_num,
                "name": first["name"],
                "start_distance": round(min(float(g["start_distance"]) for g in group), 1),
                "apex_distance": round(float(first["apex_distance"]), 1),
                "end_distance": round(max(float(g["end_distance"]) for g in group), 1),
                "gear_reference": min(gears) if gears else first.get("gear_reference"),
            }
            if speeds:
                item["apex_speed_reference"] = min(speeds)
            merged.append(item)
        i = j

    # 2. Clamping estrito de fronteiras (prev.end_distance <= curr.start_distance)
    max_len = float(max(1000, track_length))
    for k in range(len(merged)):
        cur = merged[k]
        cur["start_distance"] = max(5.0, min(float(cur["start_distance"]), float(cur["apex_distance"]) - 5.0))
        cur["end_distance"] = min(max_len - 5.0, max(float(cur["end_distance"]), float(cur["apex_distance"]) + 10.0))

    for k in range(len(merged) - 1):
        cur = merged[k]
        nxt = merged[k + 1]
        if float(cur["end_distance"]) > float(nxt["start_distance"]):
            # Divide no ponto médio seguro entre o ápice atual e o próximo ápice
            mid = round((float(cur["apex_distance"]) + float(nxt["apex_distance"])) / 2.0, 1)
            safe_cur_end = max(float(cur["apex_distance"]) + 5.0, min(mid, float(nxt["apex_distance"]) - 10.0))
            cur["end_distance"] = round(safe_cur_end, 1)
            nxt["start_distance"] = round(max(safe_cur_end, min(float(nxt["start_distance"]), float(nxt["apex_distance"]) - 5.0)), 1)

    return merged


def sync_track(year: int, track_id: int, existing_corners: List[Dict]) -> Dict:
    import fastf1

    gp_query, name, country, f125_length = F125_TRACK_MAP[track_id]
    print(f"📡 [ID {track_id:02d}] Extraindo telemetria real de frenagem para {name}...")

    session = fastf1.get_session(year, gp_query, "Q")
    session.load(telemetry=True, weather=False, messages=False)
    fastest_lap = session.laps.pick_fastest()
    car_data = fastest_lap.get_car_data().add_distance()
    circuit_info = session.get_circuit_info()

    fia_max_dist = float(car_data["Distance"].max())
    scale = f125_length / fia_max_dist if fia_max_dist > 1000 else 1.0
    existing_names = {str(c.get("number")): c.get("name") for c in existing_corners}

    raw_corners = []
    for _, row in circuit_info.corners.iterrows():
        c_num = f"{int(row['Number'])}{row.get('Letter', '')}".strip()
        fia_corner_dist = float(row["Distance"])

        win = car_data[
            (car_data["Distance"] >= max(0.0, fia_corner_dist - 100.0))
            & (car_data["Distance"] <= min(fia_max_dist, fia_corner_dist + 45.0))
        ]
        if win.empty:
            continue

        min_idx = win["Speed"].idxmin()
        true_fia_apex = float(win.loc[min_idx, "Distance"])
        min_gear = int(win.loc[min_idx, "nGear"])
        min_speed = float(win.loc[min_idx, "Speed"])

        pre_apex = win[win["Distance"] <= true_fia_apex]
        braking_rows = pre_apex[(pre_apex["Brake"] > 0) & (pre_apex["Throttle"] < 50)]

        scaled_apex = true_fia_apex * scale
        if not braking_rows.empty and min_speed < 265:
            first_brake_m = float(braking_rows["Distance"].iloc[0]) * scale
            start_dist = max(10.0, min(first_brake_m, scaled_apex - 35.0))
            gear_ref = max(1, min(7, min_gear))
        else:
            start_dist = max(10.0, scaled_apex - 50.0)
            gear_ref = 8 if min_speed >= 260 else max(1, min(8, min_gear))

        end_dist = min(float(f125_length - 15), scaled_apex + 70.0)

        raw_corners.append({
            "number": c_num,
            "name": existing_names.get(c_num, f"Curva {c_num}"),
            "start_distance": round(start_dist, 1),
            "apex_distance": round(scaled_apex, 1),
            "end_distance": round(end_dist, 1),
            "gear_reference": gear_ref,
            "apex_speed_reference": int(round(min_speed)),
        })

    sanitized = sanitize_corners(raw_corners, f125_length)
    for c in sanitized:
        if c["number"] in existing_names and existing_names[c["number"]]:
            c["name"] = existing_names[c["number"]]
    return {
        "track_id": track_id,
        "name": name,
        "country": country,
        "length": f125_length,
        "corners": sanitized,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--track-id", type=int, default=None)
    parser.add_argument("--output", default="config/circuits_f125.json")
    parser.add_argument(
        "--sanitize-local",
        action="store_true",
        help="Sanitiza sobreposições no JSON local sem baixar dados FastF1.",
    )
    args = parser.parse_args()

    with open(args.output, "r", encoding="utf-8-sig") as f:
        data = json.load(f)

    if args.sanitize_local:
        preserve_ids = {"11", "16"}  # Monza e Interlagos já calibrados manualmente
        for tid_str, cdata in data.get("circuits", {}).items():
            if tid_str in preserve_ids:
                continue
            cdata["corners"] = sanitize_corners(cdata.get("corners", []), int(cdata.get("length", 5000)))
    else:
        import fastf1

        cache_dir = os.path.join(os.path.dirname(__file__), "..", ".fastf1_cache")
        os.makedirs(cache_dir, exist_ok=True)
        if hasattr(fastf1.Cache, "enable_cache"):
            fastf1.Cache.enable_cache(cache_dir)
        else:
            fastf1.Cache.configure(cache_dir)

        preserve_ids = {11, 16}
        targets = (
            [args.track_id]
            if args.track_id is not None
            else [tid for tid in sorted(F125_TRACK_MAP.keys()) if tid not in preserve_ids]
        )
        for tid in targets:
            try:
                old_c = data.get("circuits", {}).get(str(tid), {}).get("corners", [])
                data["circuits"][str(tid)] = sync_track(args.year, tid, old_c)
            except Exception as e:
                print(f"⚠️ Mantido perfil local para ID {tid}: {e}")

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("✅ Sincronização/sanitização concluída!")


if __name__ == "__main__":
    main()

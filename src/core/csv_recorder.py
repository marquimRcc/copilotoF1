"""Gravador assíncrono de telemetria em fila (Queue) e gerador de relatórios pós-volta."""

import csv
import os
import queue
import threading
from datetime import datetime
from typing import Dict, List, Optional
from core.analyzer import LapAnalyzer, TelemetryPoint, load_telemetry_csv
from core.state import DEFAULT_DATA_DIR, TelemetryState, find_best_recorded_lap

CSV_COLUMNS = [
    "session_time",
    "lap_number",
    "lap_distance",
    "speed",
    "throttle",
    "brake",
    "steer",
    "gear",
    "engine_rpm",
    "drs",
    "lap_time_ms",
    "is_valid",
]


class AsyncLapRecorder:
    """Consome amostras de voltas completadas via Queue sem bloquear o listener UDP."""

    def __init__(
        self,
        output_dir: Optional[str] = None,
        state: Optional[TelemetryState] = None,
        preload_best: bool = True,
    ):
        self.output_dir = output_dir or DEFAULT_DATA_DIR
        self.state = state
        self.lap_queue: queue.Queue = queue.Queue()
        self.running = True

        self.best_lap_points: Optional[List[TelemetryPoint]] = None
        self.best_lap_time_ms: Optional[int] = None
        self.best_lap_track_id: Optional[int] = None
        self.recorded_laps_count: int = 0
        self._best_lock = threading.Lock()

        os.makedirs(self.output_dir, exist_ok=True)
        if preload_best and self.state:
            ctx = self.state.get_recording_context()
            self._load_best_for_track(ctx["track_id"])

        self.worker_thread = threading.Thread(target=self._process_queue, daemon=True)
        self.worker_thread.start()

    def reload_best_for_track_async(self, track_id: int):
        """Recarrega o melhor CSV da pista em thread separada sem travar a UI."""
        threading.Thread(target=self._load_best_for_track, args=(track_id,), daemon=True).start()

    def _load_best_for_track(self, track_id: int):
        """Carrega a melhor volta válida em CSV existente para live delta e comparação pós-volta."""
        best_ms, best_csv = find_best_recorded_lap(track_id, data_dir=self.output_dir)
        pts = load_telemetry_csv(best_csv) if (best_ms and best_csv) else None
        with self._best_lock:
            self.best_lap_track_id = track_id
            if best_ms and pts:
                self.best_lap_time_ms = best_ms
                self.best_lap_points = pts
            else:
                self.best_lap_time_ms = None
                self.best_lap_points = None
        if self.state:
            self.state.set_reference_lap(track_id, best_ms if pts else None, pts)

    def enqueue_lap(
        self,
        samples: List[Dict],
        lap_number: int,
        lap_time_ms: int,
        is_valid: bool,
        track_id: int,
        track_name: str,
    ):
        """Adiciona uma volta concluída na fila de escrita assíncrona."""
        if len(samples) < 30:
            return

        payload = {
            "samples": list(samples),
            "lap_number": lap_number,
            "lap_time_ms": lap_time_ms,
            "is_valid": is_valid,
            "track_id": track_id,
            "track_name": track_name,
        }
        self.lap_queue.put(payload)

    def _process_queue(self):
        """Loop executado na thread de I/O em disco."""
        while self.running or not self.lap_queue.empty():
            try:
                item = self.lap_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            try:
                self._save_and_analyze(item)
            except Exception as e:
                print(f"⚠️ Erro ao salvar volta assíncrona: {e}")
            finally:
                self.lap_queue.task_done()

    def _save_and_analyze(self, item: Dict):
        samples: List[Dict] = item["samples"]
        lap_number: int = item["lap_number"]
        lap_time_ms: int = item["lap_time_ms"]
        is_valid: bool = item["is_valid"]
        track_id: int = item["track_id"]
        track_name: str = item["track_name"]

        if self.best_lap_track_id is not None and self.best_lap_track_id != track_id:
            self._load_best_for_track(track_id)
        elif self.best_lap_track_id is None:
            self.best_lap_track_id = track_id

        track_slug = "".join(c if c.isalnum() else "_" for c in track_name.lower()).strip("_") or "circuito"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        valid_tag = "valida" if is_valid else "invalida"
        csv_filename = f"volta_{lap_number:02d}_{track_slug}_{valid_tag}_{timestamp}.csv"
        csv_path = os.path.join(self.output_dir, csv_filename)

        # 1. Escrita do CSV
        with open(csv_path, mode="w", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(samples)

        self.recorded_laps_count += 1

        # 2. Converte para TelemetryPoint para análise
        points = [
            TelemetryPoint(
                session_time=float(s["session_time"]),
                lap_number=int(s["lap_number"]),
                lap_distance=float(s["lap_distance"]),
                speed=int(s["speed"]),
                throttle=float(s["throttle"]),
                brake=float(s["brake"]),
                steer=float(s["steer"]),
                gear=int(s["gear"]),
                engine_rpm=int(s["engine_rpm"]),
                drs=int(s["drs"]),
                lap_time_ms=int(s["lap_time_ms"]),
                is_valid=int(s["is_valid"]),
            )
            for s in samples
        ]

        # Guarda a referência anterior ANTES de atualizar o novo PB (evita auto-comparação Delta +0.000s)
        with self._best_lock:
            prev_best_points = self.best_lap_points
            prev_best_time_ms = self.best_lap_time_ms

        analyzer = LapAnalyzer(track_id=track_id)
        quick_tip = analyzer.generate_quick_tip(points, prev_best_points)

        if is_valid and lap_time_ms > 0:
            if prev_best_time_ms is None or lap_time_ms < prev_best_time_ms:
                with self._best_lock:
                    self.best_lap_time_ms = lap_time_ms
                    self.best_lap_points = points
                if self.state:
                    self.state.set_reference_lap(track_id, lap_time_ms, points)
                if prev_best_time_ms is not None:
                    improvement_s = (prev_best_time_ms - lap_time_ms) / 1000.0
                    quick_tip = f"⭐ NOVO RECORDE DA SESSÃO! {self._format_ms(lap_time_ms)} (-{improvement_s:.3f}s)"
                else:
                    quick_tip = f"⭐ NOVO RECORDE DA SESSÃO! {self._format_ms(lap_time_ms)}"
        elif not is_valid:
            quick_tip = f"⚠️ VOLTA INVÁLIDA | {quick_tip}"

        if self.state:
            self.state.set_lap_feedback(f"V{lap_number}: {quick_tip}")

        report_txt = analyzer.compare_laps(
            user_points=points,
            ref_points=prev_best_points,
            user_lap_time_ms=lap_time_ms,
            ref_lap_time_ms=prev_best_time_ms,
            is_valid=is_valid,
        )
        report_filename = f"relatorio_volta_{lap_number:02d}_{track_slug}_{valid_tag}_{timestamp}.txt"
        report_path = os.path.join(self.output_dir, report_filename)
        with open(report_path, "w", encoding="utf-8") as rf:
            rf.write(report_txt)

    @staticmethod
    def _format_ms(ms: int) -> str:
        minutes = ms // 60000
        seconds = (ms % 60000) / 1000.0
        return f"{minutes:02d}:{seconds:06.3f}"

    def stop(self):
        """Encerra a thread de gravação aguardando a fila esvaziar."""
        self.running = False
        try:
            self.lap_queue.join()
            if self.worker_thread.is_alive():
                self.worker_thread.join(timeout=2.0)
        except Exception:
            pass

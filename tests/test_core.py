"""Testes unitários do Core (State, CornerStateMachine, AutoCornerLearner, Settings)."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from core.analyzer import LapAnalyzer, TelemetryPoint
from core.settings import AppSettings, SettingsManager
from core.state import AutoCornerLearner, CornerStateMachine, TelemetryState, find_best_recorded_lap
from core.udp_listener import F1UdpListener
from tracks.circuits import CIRCUITS, CircuitInfo, CornerZone, get_circuit_by_track_id


class TestCoreComponents(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.settings_file = os.path.join(self.temp_dir, "settings.json")

    def tearDown(self):
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_settings_manager_load_save(self):
        mgr = SettingsManager(config_path=self.settings_file)
        self.assertEqual(mgr.settings.active_theme, "padrao")
        self.assertEqual(mgr.settings.active_layout, 1)

        mgr.update(active_theme="ferrari", active_layout=3, window_x=120, window_y=200, locked_click_through=True)
        self.assertEqual(mgr.settings.active_theme, "ferrari")
        self.assertEqual(mgr.settings.window_x, 120)

        # Recarrega do arquivo
        mgr2 = SettingsManager(config_path=self.settings_file)
        self.assertEqual(mgr2.settings.active_theme, "ferrari")
        self.assertEqual(mgr2.settings.active_layout, 3)
        self.assertEqual(mgr2.settings.window_x, 120)
        self.assertEqual(mgr2.settings.window_y, 200)
        self.assertTrue(mgr2.settings.locked_click_through)

    def test_kinematic_braking_calculation(self):
        # A 340 km/h freando para 80 km/h
        d_fast = CornerStateMachine.calculate_braking_distance(current_speed_kmh=340, target_speed_kmh=80)
        # A 200 km/h freando para 80 km/h
        d_slow = CornerStateMachine.calculate_braking_distance(current_speed_kmh=200, target_speed_kmh=80)

        self.assertTrue(d_fast > d_slow, "Velocidade maior deve exigir maior distância de frenagem.")
        self.assertTrue(d_fast <= 250.0)
        self.assertTrue(d_slow >= 25.0)

    def test_modular_wrap_around_finish_line(self):
        # Circuito teste com curva logo após a linha de chegada (80m)
        circuit = CircuitInfo(
            track_id=99,
            name="Circuito Teste",
            length=4000,
            corners=[
                CornerZone(number="1", name="Curva 1", start_distance=80.0, apex_distance=150.0, end_distance=300.0, gear_reference=2),
            ],
        )

        # Carro nos metros finais da reta antes da chegada (3980m num circuito de 4000m -> faltam 20m para o km 0)
        # Distância até o início da curva: 20m + 80m = 100m
        state, next_corner, d_brake, d_apex = CornerStateMachine.update(
            lap_distance=3980.0,
            speed_kmh=300,
            circuit=circuit,
        )

        self.assertIsNotNone(next_corner)
        self.assertEqual(next_corner.number, "1")
        # Deve estar em preparo ou reta com distância para o ápice calculada perfeitamente (~170m)
        self.assertTrue(160.0 <= d_apex <= 180.0, f"Distância até o ápice no wrap-around incorreta: {d_apex}")

    def test_auto_corner_learner(self):
        learner = AutoCornerLearner(track_id=999, track_name="Pista Desconhecida", track_length=5000)

        # Simula aproximação, frenagem forte e retomada
        # Reta
        learner.feed_sample(lap_distance=500.0, speed=320, brake=0.0, throttle=1.0, gear=8)
        # Início de freada
        learner.feed_sample(lap_distance=600.0, speed=280, brake=0.9, throttle=0.0, gear=6)
        # Meio da freada / ápice
        learner.feed_sample(lap_distance=680.0, speed=95, brake=0.8, throttle=0.0, gear=2)
        # Alívio e retomada de acelerador
        learner.feed_sample(lap_distance=740.0, speed=120, brake=0.0, throttle=0.75, gear=3)

        circuit = learner.finalize()
        self.assertEqual(len(circuit.corners), 1)
        c = circuit.corners[0]
        self.assertEqual(c.number, "1")
        self.assertAlmostEqual(c.start_distance, 600.0, delta=1.0)
        self.assertAlmostEqual(c.apex_distance, 680.0, delta=1.0)
        self.assertEqual(c.gear_reference, 2)

    def test_telemetry_state_thread_safety(self):
        state = TelemetryState()
        state.update_telemetry(speed=315, throttle=0.98, brake=0.0, steer=-0.05, gear=8, rpm=11800, drs=1)
        state.update_lap_data(lap_dist=1250.0, total_dist=6000.0, lap_num=2, lap_time_ms=45200, last_time_ms=82100, is_valid=True)

        snap = state.get_snapshot()
        self.assertEqual(snap["speed"], 315)
        self.assertEqual(snap["gear"], 8)
        self.assertEqual(snap["lap_number"], 2)
        self.assertTrue(snap["is_lap_valid"])

    def test_time_trial_out_lap_detection(self):
        # Monza (ID 11)
        circuit = get_circuit_by_track_id(11)

        # 1. Spawn no Time Trial antes da última curva (-450m, t=0, driver_status=3)
        st, corner, d_brake, d_apex = CornerStateMachine.update(
            lap_distance=-450.0,
            speed_kmh=240,
            circuit=circuit,
            current_lap_time_ms=0,
            driver_status=3,
        )
        self.assertEqual(st, "lancamento")
        self.assertEqual(d_brake, 450.0, "Distância até a largada deve ser positiva.")
        self.assertIsNotNone(corner)
        self.assertEqual(corner.number, "1-2")

        # 2. Aproximação da linha de chegada (-80m, t=0)
        st, corner, d_brake, d_apex = CornerStateMachine.update(
            lap_distance=-80.0,
            speed_kmh=290,
            circuit=circuit,
            current_lap_time_ms=0,
            driver_status=3,
        )
        self.assertEqual(st, "lancamento")
        self.assertEqual(d_brake, 80.0)

        # 3. Cruzamento da linha no metro zero (início da Flying Lap, t=100ms, driver_status=1)
        st, corner, d_brake, d_apex = CornerStateMachine.update(
            lap_distance=15.0,
            speed_kmh=310,
            circuit=circuit,
            current_lap_time_ms=100,
            driver_status=1,
        )
        self.assertEqual(st, "reta")
        self.assertEqual(corner.number, "1-2")
        self.assertTrue(d_brake > 100.0, "Deve calcular distância positiva até a C1 após cruzar a linha.")

    def test_all_circuits_no_overlap_invariants(self):
        self.assertGreaterEqual(len(CIRCUITS), 24)
        for tid, circuit in CIRCUITS.items():
            for i, corner in enumerate(circuit.corners):
                self.assertLess(corner.start_distance, corner.apex_distance, f"ID {tid} C{corner.number}")
                self.assertLess(corner.apex_distance, corner.end_distance, f"ID {tid} C{corner.number}")
                self.assertLessEqual(corner.end_distance, circuit.length, f"ID {tid} C{corner.number}")
                if i + 1 < len(circuit.corners):
                    nxt = circuit.corners[i + 1]
                    self.assertLessEqual(
                        corner.end_distance,
                        nxt.start_distance,
                        f"Sobreposição em ID {tid} ({circuit.name}): C{corner.number} vs C{nxt.number}",
                    )

    def test_find_best_recorded_lap_ignores_invalid_and_clears_on_track_switch(self):
        # Cria CSV inválido mais rápido (68s) e CSV válido (71.5s) para Red Bull Ring (ID 17)
        inv_csv = os.path.join(self.temp_dir, "volta_01_red_bull_ring_invalida_20261115.csv")
        val_csv = os.path.join(self.temp_dir, "volta_02_red_bull_ring_valida_20261115.csv")
        header = "session_time,lap_number,lap_distance,speed,throttle,brake,steer,gear,engine_rpm,drs,lap_time_ms,is_valid\n"
        with open(inv_csv, "w", encoding="utf-8") as f:
            f.write(header + "10.0,1,4200.0,300,1.0,0.0,0.0,8,11500,0,68000,0\n")
        with open(val_csv, "w", encoding="utf-8") as f:
            f.write(header + "80.0,2,4200.0,300,1.0,0.0,0.0,8,11500,0,71500,1\n")

        best_ms, best_path = find_best_recorded_lap(17, data_dir=self.temp_dir)
        self.assertEqual(best_ms, 71500)
        self.assertEqual(best_path, val_csv)

        # Troca manual para circuito sem PB deve limpar best_session_lap_ms anterior
        state = TelemetryState()
        state.best_session_lap_ms = 71500
        state.set_manual_track(9999)
        self.assertIsNone(state.best_session_lap_ms)

    def test_live_delta_calculation(self):
        state = TelemetryState()
        ref = [
            TelemetryPoint(1.0, 1, 0.0, 290, 1.0, 0.0, 0.0, 8, 11000, 0, 0, 1),
            TelemetryPoint(2.0, 1, 100.0, 300, 1.0, 0.0, 0.0, 8, 11200, 0, 1000, 1),
            TelemetryPoint(3.0, 1, 200.0, 310, 1.0, 0.0, 0.0, 8, 11400, 0, 2000, 1),
        ]
        state.set_reference_lap(track_id=11, best_time_ms=80000, ref_points=ref)
        state.update_lap_data(lap_dist=150.0, total_dist=150.0, lap_num=2, lap_time_ms=1350, last_time_ms=80000, is_valid=True)
        snap = state.get_snapshot()
        self.assertEqual(snap["live_delta_ms"], -150)

    def test_pb_guided_braking_point(self):
        # Monza C1-2 (start=420, apex=620). PB freou aos 500m (120m antes do ápice).
        state = TelemetryState()
        ref = [
            TelemetryPoint(1.0, 1, 470.0, 325, 1.0, 0.0, 0.0, 8, 11500, 0, 5000, 1),
            TelemetryPoint(1.1, 1, 500.0, 325, 0.0, 0.95, 0.0, 8, 11500, 0, 5300, 1),
            TelemetryPoint(2.0, 1, 620.0, 78, 0.0, 0.1, 0.5, 2, 7500, 0, 7500, 1),
        ]
        state.set_reference_lap(track_id=11, best_time_ms=81000, ref_points=ref)
        self.assertIn("1-2", state._ref_brake_distances)
        self.assertAlmostEqual(state._ref_brake_distances["1-2"], 500.0)
        self.assertEqual(state._ref_apex_speeds["1-2"], 78)

        # A 495m (5m antes do ponto real de freada do PB a 290 km/h), já entra em 'freia' guiado pelo PB
        state.update_telemetry(speed=290, throttle=1.0, brake=0.0, steer=0.0, gear=8, rpm=11200, drs=0)
        state.update_lap_data(lap_dist=495.0, total_dist=495.0, lap_num=2, lap_time_ms=5200, last_time_ms=81000, is_valid=True)
        self.assertEqual(state.current_state, "freia")

    def test_flashback_prunes_recorder_samples_and_invalid_report(self):
        import struct

        state = TelemetryState()
        listener = F1UdpListener(port=0, state=state, recorder=None, record_csv=True)
        lap_hdr = struct.pack("<HBBBBBQfIIBB", 2024, 24, 1, 0, 1, 2, 1, 10.0, 1, 1, 0, 255)
        tel_hdr = struct.pack("<HBBBBBQfIIBB", 2024, 24, 1, 0, 1, 6, 1, 10.0, 1, 1, 0, 255)

        def make_lap(dist: float, t_ms: int) -> bytes:
            entry = struct.pack(
                "<IIHBHBHBHBfff15BHHBfB",
                0, t_ms, 0, 0, 0, 0, 0, 0, 0, 0, dist, dist, 0.0,
                1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 0, 0, 0, 0, 300.0, 1,
            )
            return lap_hdr + (entry * 22) + b"\xff\xff"

        def make_tel(speed: int) -> bytes:
            entry = struct.pack(
                "<HfffBbHBBH4H4B4BH4f4B",
                speed, 1.0, 0.0, 0.0, 0, 8, 11500, 0, 80, 0,
                400, 400, 400, 400, 90, 90, 90, 90, 95, 95, 95, 95,
                100, 23.0, 23.0, 23.0, 23.0, 0, 0, 0, 0,
            )
            return tel_hdr + (entry * 22) + b"\x00\x00\x00"

        for d, t in ((100.0, 1000), (200.0, 2000), (300.0, 3000)):
            listener.process_packet(make_lap(d, t))
            listener.process_packet(make_tel(300))

        self.assertEqual(len(listener.lap_samples), 3)
        # Flashback para 150m: deve podar amostras >= 150m (mantém apenas 100m)
        listener.process_packet(make_lap(150.0, 1500))
        self.assertEqual([s["lap_distance"] for s in listener.lap_samples], [100.0])

        # Cruzamento da linha de chegada (5750m -> 2m no mesmo lap_num) NÃO deve podar amostras
        listener.process_packet(make_lap(5750.0, 79000))
        listener.process_packet(make_tel(320))
        self.assertEqual(len(listener.lap_samples), 2)
        listener.process_packet(make_lap(2.0, 79100))
        self.assertEqual(len(listener.lap_samples), 2)

        analyzer = LapAnalyzer(track_id=11)
        report = analyzer.compare_laps([], is_valid=False)
        self.assertIn("VOLTA INVÁLIDA", report)


if __name__ == "__main__":
    unittest.main()

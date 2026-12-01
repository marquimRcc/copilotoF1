"""Testes unitários da máquina de estados do HUD do Copiloto F1."""

import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from tracks.circuits import get_circuit_by_track_id
from hud.overlay import F1HudOverlay


class TestHudStateMachine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Instancia uma única janela HUD isolada (sem sujar config/settings.json nem subir systray)
        cls.temp_dir = tempfile.mkdtemp()
        cls.settings_path = os.path.join(cls.temp_dir, "settings.json")
        cls.hud = F1HudOverlay(
            port=29999,
            record_csv=False,
            settings_path=cls.settings_path,
            enable_systray=False,
        )

    @classmethod
    def tearDownClass(cls):
        cls.hud.on_close()
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir)

    def setUp(self):
        self.hud.track_id = 11  # Monza
        self.hud.circuit = get_circuit_by_track_id(11)
        self.hud.state.speed = 290
        self.hud.state.lap_time_ms = 5000
        self.hud.state.current_state = "reta"

    def test_corner_state_machine_monza(self):
        # 1. Reta dos Boxes (distância = 200m, C1 ápice aos 620m -> ~420m até o ápice)
        self.hud.lap_distance = 200.0
        self.hud.state.speed = 320
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "reta")
        self.assertTrue(self.hud.dist_to_brake > 160.0)

        # 2. Zona de Preparação (375m -> 245m até o ápice, ~80m antes do freio)
        self.hud.lap_distance = 375.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "preparo")

        # 3. Ponto de Frenagem (470m -> 150m até o ápice a 320 km/h)
        self.hud.lap_distance = 470.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia")

        # 4. Ápice da Curva 1 (620m)
        self.hud.lap_distance = 620.0
        self.hud.state.speed = 80
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "apice")

        # 5. Saída e Aceleração (830m)
        self.hud.lap_distance = 830.0
        self.hud.state.speed = 180
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "acelera")

        # 6. Volta à reta / Curva Grande (1000m, Curva Grande é pé embaixo gear 8)
        self.hud.lap_distance = 1000.0
        self.hud.state.speed = 260
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "acelera")

    def test_interlagos_time_trial_and_grid_start(self):
        """Valida comportamento real do F1 25: Tomada de Tempo em Interlagos e Grid de Largada."""
        from tracks.circuits import get_circuit_by_track_id
        interlagos = get_circuit_by_track_id(16)
        self.hud.state.circuit = interlagos

        # 1. Spawn no Time Trial antes da reta (2833.4m em pista de 4309m com cronômetro em 0)
        self.hud.state.lap_distance = 2833.4
        self.hud.state.lap_time_ms = 0
        self.hud.state.driver_status = 1
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "lancamento")
        self.assertAlmostEqual(self.hud.dist_to_brake, 4309 - 2833.4, delta=0.5)
        self.assertEqual(self.hud.next_corner.name, "S do Senna")

        # 2. Carro acelerando na subida dos boxes (3800m, cronômetro ainda em 0)
        self.hud.state.lap_distance = 3800.0
        self.hud.state.lap_time_ms = 0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "lancamento")
        self.assertAlmostEqual(self.hud.dist_to_brake, 509.0, delta=0.5)

        # 3. Cruzou a linha de largada! (lap_distance = 10m, lap_time_ms > 0)
        self.hud.state.lap_distance = 10.0
        self.hud.state.lap_time_ms = 150
        self.hud.state.speed = 280
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "reta")
        self.assertEqual(self.hud.next_corner.name, "S do Senna")

        # 4. Grid de Largada em corrida (carro parado na largada, dist = 0.0m, speed = 0, lap_time_ms = 0)
        self.hud.state.lap_distance = 0.0
        self.hud.state.speed = 0
        self.hud.state.lap_time_ms = 0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "lancamento")
        self.assertEqual(self.hud.dist_to_brake, 0.0)

        # 5. Sequência completa de frenagem e contorno do S do Senna a 280 km/h
        # Aproximação / Preparação (150m da volta, antes do ápice de 380m)
        self.hud.state.lap_distance = 150.0
        self.hud.state.speed = 280
        self.hud.state.lap_time_ms = 2500
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "preparo", "Antes do ponto de freio deve estar em preparo, jamais acelera!")

        # Zona de Frenagem Máxima (240m da volta a 320 km/h)
        self.hud.state.speed = 320
        self.hud.state.lap_distance = 240.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia", "No ponto de freada deve comandar freio imediato!")

        # Zona de Ápice (380m da volta)
        self.hud.state.lap_distance = 380.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "apice", "No ápice geométrico deve estar em ápice!")

        # Zona de Saída / Tração (480m da volta)
        self.hud.state.lap_distance = 480.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "acelera", "Na saída da curva deve comandar aceleração progressiva!")

    def test_restart_lap_high_speed_recovery_interlagos(self):
        """Valida a recuperação instantânea ao reiniciar a volta a alta velocidade no F1 25."""
        interlagos = get_circuit_by_track_id(16)
        self.hud.state.circuit = interlagos

        # 1. Carro estava no meio da volta cronometrada na Curva 4
        self.hud.state.update_telemetry(speed=185, throttle=0.9, brake=0.0, steer=0.0, gear=4, rpm=11000, drs=0)
        self.hud.state.update_lap_data(lap_dist=1478.9, total_dist=4000.0, lap_num=2, lap_time_ms=23228, last_time_ms=0, is_valid=True, driver_status=1)
        self.hud._update_corner_logic()

        # 2. Jogador aperta 'Reiniciar Volta' no jogo (spawna a 2833.4m a 124 km/h com tempo=0)
        self.hud.state.update_telemetry(speed=124, throttle=0.1, brake=0.0, steer=0.0, gear=3, rpm=8500, drs=0)
        self.hud.state.update_lap_data(lap_dist=2833.4, total_dist=4000.0, lap_num=2, lap_time_ms=0, last_time_ms=0, is_valid=True, driver_status=1)
        self.hud._update_corner_logic()

        self.assertEqual(self.hud.current_state, "lancamento", "Ao reiniciar a volta com tempo=0, DEVE entrar em lancamento!")
        self.assertAlmostEqual(self.hud.dist_to_brake, 4309.0 - 2833.4, delta=0.5)
        self.assertEqual(self.hud.next_corner.name, "S do Senna")

        # 3. Subindo a reta dos boxes em aceleração plena a 265 km/h com tempo=0
        self.hud.state.update_telemetry(speed=265, throttle=1.0, brake=0.0, steer=0.0, gear=7, rpm=11500, drs=0)
        self.hud.state.update_lap_data(lap_dist=3800.0, total_dist=5000.0, lap_num=2, lap_time_ms=0, last_time_ms=0, is_valid=True, driver_status=1)
        self.hud._update_corner_logic()

        self.assertEqual(self.hud.current_state, "lancamento")
        self.assertAlmostEqual(self.hud.dist_to_brake, 509.0, delta=0.5)
        self.assertEqual(self.hud.next_corner.name, "S do Senna")

        # 4. Cruza a linha de chegada no metro zero (lap_time_ms > 0)
        self.hud.state.update_telemetry(speed=305, throttle=1.0, brake=0.0, steer=0.0, gear=8, rpm=12000, drs=0)
        self.hud.state.update_lap_data(lap_dist=10.0, total_dist=5300.0, lap_num=3, lap_time_ms=100, last_time_ms=75000, is_valid=True, driver_status=1)
        self.hud._update_corner_logic()

        self.assertEqual(self.hud.current_state, "reta")
        self.assertEqual(self.hud.next_corner.name, "S do Senna")
        self.assertTrue(self.hud.dist_to_brake > 150.0)

        # 5. Ponto de freada do S do Senna
        self.hud.state.update_telemetry(speed=310, throttle=0.0, brake=1.0, steer=0.0, gear=8, rpm=12100, drs=0)
        self.hud.state.update_lap_data(lap_dist=240.0, total_dist=5530.0, lap_num=3, lap_time_ms=2800, last_time_ms=75000, is_valid=True, driver_status=1)
        self.hud._update_corner_logic()

        self.assertEqual(self.hud.current_state, "freia", "No ponto de freada a 240m deve comandar freio imediato!")



    def test_theme_and_layout_switching(self):
        from hud.overlay import THEMES
        for theme_key in THEMES:
            self.hud.set_theme(theme_key)
            self.assertEqual(self.hud.active_theme, theme_key)
        for layout_id in (1, 2, 3):
            self.hud.set_layout(layout_id)
            self.assertEqual(self.hud.active_layout, layout_id)



    def test_manual_track_selection(self):
        self.hud.set_track(16, manual=True)
        self.assertEqual(self.hud.track_id, 16)
        self.assertTrue(self.hud.manual_track_override)
        self.assertIn("Interlagos", self.hud.track_name)


    def test_best_session_lap_display(self):
        """Valida que o tempo da melhor volta da sessão é formatado e exibido permanentemente no topo."""
        # Sem voltas completas
        self.hud.state.best_session_lap_ms = None
        self.assertEqual(self.hud._format_lap_time(None), "BEST: --:--.---")
        self.assertEqual(self.hud._format_lap_time(0), "BEST: --:--.---")

        # Com melhor volta registrada (1m 12s 450ms = 72450 ms)
        self.hud.state.best_session_lap_ms = 72450
        formatted = self.hud._format_lap_time(72450)
        self.assertEqual(formatted, "BEST: 01:12.450")

        # Garante que os widgets de título central existem em todos os layouts
        self.assertIsNotNone(self.hud.l1_lbl_best)
        self.assertIsNotNone(self.hud.l2_lbl_best)
        self.assertIsNotNone(self.hud.l3_lbl_best)

    def test_interlagos_full_lap_transitions(self):
        """Valida transição contínua e sem sobressaltos em todas as curvas de Interlagos."""
        interlagos = get_circuit_by_track_id(16)
        self.hud.state.circuit = interlagos
        self.hud.state.lap_time_ms = 15000
        self.hud.state.speed = 280
        self.hud.state.driver_status = 1

        # C1-2: S do Senna
        self.hud.state.lap_distance = 150.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "preparo")
        self.assertEqual(self.hud.next_corner.number, "1-2")

        self.hud.state.lap_distance = 280.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia")

        self.hud.state.lap_distance = 380.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "apice")
        self.assertEqual(self.hud.dist_to_apex, 0.0)

        self.hud.state.lap_distance = 550.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "acelera")

        # C3: Curva do Sol (Pé no fundo / Alta velocidade - NUNCA deve mandar frear!)
        self.hud.state.lap_distance = 800.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "acelera", "Curva do Sol deve ser contornada de pé no fundo!")
        self.assertEqual(self.hud.next_corner.number, "3")

        # C4: Descida do Lago (Fim da Reta Oposta - calibrado com telemetria real: ápice aos 1440m)
        self.hud.state.lap_distance = 1100.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "reta")
        self.assertEqual(self.hud.next_corner.number, "4")

        self.hud.state.lap_distance = 1250.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "preparo")

        self.hud.state.lap_distance = 1350.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia")

        self.hud.state.lap_distance = 1440.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "apice")

        # C12: Junção e Reta dos Boxes (calibrado com telemetria real: 3150m a 3520m)
        self.hud.state.lap_distance = 3200.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia")
        self.assertEqual(self.hud.next_corner.number, "12")

        self.hud.state.lap_distance = 3300.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "apice")

        # Subida dos Boxes apontando para o S do Senna
        self.hud.state.lap_distance = 4100.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "reta")
        self.assertEqual(self.hud.next_corner.number, "1-2")
        self.assertTrue(self.hud.dist_to_brake > 0)

    def test_braking_hysteresis_stability(self):
        """Garante que a frenagem não desative prematuramente quando o piloto reduz a velocidade."""
        interlagos = get_circuit_by_track_id(16)
        self.hud.state.circuit = interlagos
        self.hud.state.lap_time_ms = 20000

        # Carro a 310 km/h entrando na freada da Descida do Lago (1320m)
        self.hud.state.lap_distance = 1320.0
        self.hud.state.speed = 310
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia")

        # Piloto pisa fundo no freio, velocidade cai progressivamente
        for spd in (250, 200, 160, 120):
            self.hud.state.lap_distance = 1380.0
            self.hud.state.speed = spd
            self.hud._update_corner_logic()
            self.assertEqual(self.hud.current_state, "freia", f"A {spd} km/h o copiloto deve manter comando de FREIO até o ápice!")

        # Chegando no ápice (1440m)
        self.hud.state.lap_distance = 1440.0
        self.hud.state.speed = 130
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "apice")
        self.assertEqual(self.hud.dist_to_apex, 0.0)

    def test_time_trial_restart_recovery(self):
        """Valida recuperação imediata após 'Reiniciar Volta' no Time Trial sem travar."""
        interlagos = get_circuit_by_track_id(16)
        self.hud.state.circuit = interlagos
        self.hud.state.best_session_lap_ms = 72500

        # 1. Usuário clica em 'Reiniciar Volta': F1 25 spawna o carro a 2800m com tempo zerado
        self.hud.state.lap_distance = 2800.0
        self.hud.state.lap_time_ms = 0
        self.hud.state.driver_status = 3  # Out-lap no F1 25
        self.hud.state.speed = 150
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "lancamento")
        self.assertEqual(self.hud.state.best_session_lap_ms, 72500)

        # 2. Carro cruza a linha de chegada (distância = 5m, cronômetro inicia em 80ms)
        self.hud.state.lap_distance = 5.0
        self.hud.state.lap_time_ms = 80
        self.hud.state.driver_status = 3  # Mesmo que driver_status ainda seja 3 temporariamente!
        self.hud.state.speed = 285
        self.hud._update_corner_logic()

        # O copiloto DEVE destravar imediatamente ao cruzar a linha e mirar o S do Senna
        self.assertEqual(self.hud.current_state, "reta")
        self.assertEqual(self.hud.next_corner.number, "1-2")
        self.assertEqual(self.hud.state.best_session_lap_ms, 72500)

        # 3. Avança para a freada do S do Senna a 330 km/h (freada real: 246m)
        self.hud.state.speed = 330
        self.hud.state.lap_distance = 246.0
        self.hud._update_corner_logic()
        self.assertEqual(self.hud.current_state, "freia")


if __name__ == "__main__":
    unittest.main()

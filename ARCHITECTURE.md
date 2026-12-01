# 🏛️ Arquitetura Técnica do Copiloto F1

Documento de especificação técnica da arquitetura, fluxo de dados e módulos do Copiloto F1.

---

## 1. Visão Geral do Sistema

O Copiloto F1 é estruturado em módulos desacoplados para garantir baixa latência na escuta UDP e renderização fluida da interface sem bloquear o jogo:

```
[ Jogo F1 (Steam) ] ──(UDP 20777)──> [ src/packets/ (Decodificadores) ]
                                                    │
                                                    ▼
                                      [ src/core/udp_listener.py ]
                                        │                      │
                                        ▼                      ▼
                         [ src/core/state.py ]    [ src/core/csv_recorder.py ]
                         (TelemetryState +             (Queue assíncrona ->
                          CornerStateMachine +          data/*.csv + .txt)
                          Live Delta)                          │
                                │                              ▼
                                ▼                 [ src/core/analyzer.py ]
                         [ src/hud/overlay.py ]    (Diagnóstico pós-volta)
                         (Tkinter + Win32 + Systray)

[ launcher/ ] (Módulo independente de inicialização Steam + SendInput F1 25)
```

---

## 2. Camadas do Sistema

### 2.1 Camada de Protocolo UDP (`src/packets/`)
* **`header.py`**: Interpreta cabeçalhos de 29 bytes (`F1 23–25`) e 24 bytes (`F1 20–22`), fornecendo `resolve_header_size()` determinístico.
* **`car_telemetry.py`**: Decodifica `PacketCarTelemetryData` (ID 6): velocidade, acelerador, freio, esterço, marcha, RPM, DRS e temperaturas.
* **`lap_data.py`**: Decodifica `PacketLapData` (ID 2) com cálculo adaptativo de stride (20/22/24 carros): `lap_distance`, tempos de volta, setor, validade e `driver_status`.
* **`session.py`**: Decodifica `PacketSessionData` (ID 1): `track_id`, `track_name`, `session_type` e extensão da pista.

### 2.2 Camada Core (`src/core/`)
* **`state.py`**:
  * `TelemetryState`: estado thread-safe com lock único, pré-cálculo de **Live Delta** (`bisect_left`) contra a melhor volta válida carregada em CSV e monitoramento de conexão UDP (`last_packet_time`).
  * `CornerStateMachine`: máquina de estados cinemática com aritmética modular, histerese de frenagem e resolução de curvas próximas sem mascaramento.
  * `AutoCornerLearner`: identifica zonas de frenagem automaticamente em pistas não mapeadas e persiste em `config/auto_circuits.json`.
* **`udp_listener.py`**: escuta UDP em thread dedicada, despacha telemetria para `TelemetryState`, poda amostras em *flashbacks* e enfileira voltas completas para gravação.
* **`csv_recorder.py`**: consome voltas via `queue.Queue` em thread de I/O, carrega a melhor volta válida da pista na inicialização e gera CSV + relatório `.txt` comparativo.
* **`analyzer.py`**: extrai frenagem, ápice, marcha, *coasting* e retomada de acelerador por zona de curva (com suporte modular).
* **`settings.py`**: carrega/salva `config/settings.json` (com fallback em `config/settings.example.json`).

### 2.3 Camada de Interface (`src/hud/`)
* **`overlay.py`**: janela Tkinter `450x230` com 3 layouts, 6 temas, dirty-checking a ~60 FPS, Live Delta, aviso de volta inválida e alerta sonoro opcional.
* **`win32_window.py`**: integração `ctypes` Win32 para High-DPI, `WS_EX_NOACTIVATE`, `WS_EX_TOOLWINDOW`, `HWND_TOPMOST` e *Click-Through* (`WS_EX_TRANSPARENT`).
* **`systray.py`**: ícone de bandeja (`pystray`) sincronizado bidirecionalmente com o HUD.

### 2.4 Base de Circuitos e Ferramentas (`src/tracks/`, `tools/`)
* **`circuits.py` + `config/circuits_f125.json`**: 24 circuitos do F1 25 com invariante garantido (`start_distance < apex_distance < end_distance` e `prev.end_distance <= next.start_distance`).
* **`tools/sync_circuits_fastf1.py`**: extrator via FastF1 e sanitizador local (`--sanitize-local`) que agrupa complexos e elimina sobreposições.

### 2.5 Launcher F1 25 (`launcher/`)
* **`steam.py`**: descoberta via Registro/VDF e inicialização segura via protocolo `steam://run/3059520`.
* **`navigator.py`**: automação `SendInput` com scancodes DirectInput, checagem de bloqueio UIPI, verificação de foco, kill-switch (`ESC`) e validação opcional via UDP (`verify_udp_session`).
* **`cli.py`**: interface CLI unificada (`py -3 -m launcher`).

---

## 3. Especificação do Formato CSV (`data/`)

| Coluna | Tipo | Descrição |
|---|---|---|
| `session_time` | Float | Timestamp do jogo em segundos |
| `lap_number` | Int | Número da volta corrente |
| `lap_distance` | Float | Distância percorrida na volta em metros |
| `speed` | Int | Velocidade em km/h |
| `throttle` | Float | Acelerador aplicado (0.00 a 1.00) |
| `brake` | Float | Freio aplicado (0.00 a 1.00) |
| `steer` | Float | Ângulo de esterço (-1.00 a +1.00) |
| `gear` | Int | Marcha engatada (-1=R, 0=N, 1-8) |
| `engine_rpm` | Int | RPM do motor |
| `drs` | Int | 0 = desativado, 1 = ativo |
| `lap_time_ms` | Int | Tempo acumulado na volta em milissegundos |
| `is_valid` | Int | 1 = volta válida, 0 = volta invalidada |

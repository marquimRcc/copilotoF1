# 🏎️ Copiloto F1 - Assistente e Analista de Telemetria

Assistente e analista de telemetria open-source para a franquia de jogos **EA SPORTS F1** (F1 23, F1 24, F1 25 e compatíveis) no PC (Steam).

O Copiloto F1 escuta a telemetria transmitida pelo jogo via rede local (UDP), grava as voltas válidas/inválidas com precisão e gera **alertas cinemáticos em tempo real no HUD** + **diagnósticos práticos curva a curva** (ponto de frenagem em metros, velocidade de ápice, hesitação de acelerador, retomada plena e marcha correta).

---

## 📋 Funcionalidades

* 📡 **Captura UDP de Alta Performance:** Escuta a porta padrão `20777` com zero dependências externas pesadas (`socket` e `struct`), tratamento de *flashback* e detecção de conexão ativa.
* 🖥️ **HUD Flutuante em Tempo Real (450x230):** 3 layouts, 6 temas de equipe, ícone na bandeja (*Systray*), modo *Click-Through*, suporte a High-DPI no Windows, **Live Delta (Δ)** contra seu recorde em CSV, indicador de volta inválida (`✖ INV`) e alerta sonoro opcional (`--audio`).
* 📁 **Exportação Automática para CSV e Relatórios:** Detecta a conclusão de cada volta e gera arquivos estruturados em `data/` com comparação automática contra a melhor volta válida da pista.
* 🧠 **Diagnóstico Prático Curva a Curva:** Análise direta do que ajustar na pilotagem (frenagem antecipada/tardia, velocidade de ápice, marcha na curva, coasting e retomada de 100% acelerador).
* 🏁 **Base de 24 Circuitos F1 25 + Auto-Aprendizado:** Circuitos calibrados em [circuits_f125.json](config/circuits_f125.json) sem sobreposição de zonas, além de aprendizado automático persistido em `config/auto_circuits.json` para pistas não mapeadas.
* 🚀 **Launcher Steam para Time Trial (Windows):** Módulo independente em `launcher/` que descobre o Steam/F1 25 e automatiza a entrada em **Time Trial > Brasil (Interlagos)** via hardware scancodes.

---

## ⚙️ Configuração no Jogo (EA SPORTS F1 na Steam)

1. Abra o jogo **F1** na Steam em modo **Janela sem Bordas (Borderless Windowed)** para que o HUD flutuante possa sobrepor o jogo.
2. Acesse: **Opções do Jogo** ➔ **Configurações** ➔ **Configurações de Telemetria UDP**.
3. Ajuste os parâmetros:
   * **Telemetria UDP:** `Ativado` (On)
   * **Modo de Transmissão (Broadcast):** `Desativado` (Off)
   * **Endereço IP:** `127.0.0.1`
   * **Porta UDP:** `20777`
   * **Taxa de Envio (Send Rate):** `60Hz` (ou `30Hz`)
   * **Formato UDP:** `2025` (ou `2024` / ano correspondente)

---

## 🚀 Como Usar

### 1. Iniciar o HUD em Tempo Real (Recomendado)
* **No Windows:** Dê 2 cliques no arquivo `iniciar_hud.bat` (ou no atalho da Área de Trabalho).
* **Via terminal:**
  ```powershell
  py -3 src/main.py
  # Opcional: com alerta sonoro no ponto de frenagem
  py -3 src/main.py --audio
  # Ou diretamente pelo módulo do HUD:
  py -3 src/hud/overlay.py --demo
  ```

### 2. Criar Atalho na Área de Trabalho (Windows)
```powershell
py -3 criar_atalho_windows.py
```

### 3. Gravação Dedicada em CLI (Sem Interface Gráfica)
```powershell
py -3 src/main.py --mode recorder
```

### 4. Analisar ou Comparar Voltas em CSV
```powershell
# Análise individual de uma volta em Interlagos (track-id 16):
py -3 src/analyzer.py data/sua_volta.csv --track-id 16

# Comparar contra sua melhor volta (PB):
py -3 src/analyzer.py data/sua_volta.csv --ref-csv data/sua_melhor_volta.csv --track-id 16
```

### 5. Launcher F1 25 (Time Trial Brasil)
Consulte [launcher/README.md](launcher/README.md) ou execute:
```powershell
py -3 -m launcher --launch --wait 240 --navigate --verify-udp
```

---

## 🧪 Testes Automatizados

Execute toda a suíte (Core, Parsers UDP, HUD, E2E e Launcher) com `pytest`:

```powershell
py -3 -m pytest -v
```

Para sanitizar ou ressincronizar os perfis de pista com telemetria FIA/FastF1:
```powershell
py -3 tools/sync_circuits_fastf1.py --sanitize-local
```

---

## 🗺️ Roadmap do Projeto

* [x] **Fase 1:** Parsers de protocolo UDP F1 (`Header`, `CarTelemetry`, `LapData`, `Session`), gravador assíncrono CSV e simulador local.
* [x] **Fase 2:** Motor de análise curva a curva, diagnóstico humano, comparação de voltas e base de 24 circuitos sem sobreposição.
* [x] **Fase 3:** HUD compacto em tempo real (3 layouts, 6 temas, Systray, Win32 Click-Through, High-DPI, Live Delta e alerta sonoro opcional).
* [x] **Fase 4:** Launcher Steam + automação de navegação de menus para Time Trial (`launcher/`).

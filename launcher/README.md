# F1 25 Time Trial Launcher (POC)

Objetivo: iniciar o F1 25 pela Steam e automatizar a navegação de menus até **Time Trial > Brasil (Interlagos)**, sem alterar o HUD ou a telemetria UDP do CopilotoF1.

## Isolamento

Este módulo vive em `launcher/` e nesta branch:

`feature/f125-time-trial-launcher`

Não importa módulos do HUD nem altera o fluxo UDP/20777. A integração com o Copiloto será opcional e posterior.

---

## Fase 0 — Descoberta e inicialização Steam (implementada)

- Descoberta do Steam pelo Registro do Windows e caminhos padrão.
- Leitura de `steamapps/libraryfolders.vdf` para localizar bibliotecas adicionais.
- Leitura de `appmanifest_3059520.acf` para localizar a pasta instalada do F1 25.
- Detecção do processo `F1_25.exe` usando `tasklist`.
- Solicitação de inicialização via `steam://run/3059520`.
- Proteção contra iniciar uma segunda instância quando `F1_25.exe` já está em execução.
- Espera configurável pelo processo do jogo.
- Diagnóstico em texto ou JSON.

---

## Fase 1 — Automação de teclado e navegação de menus (implementada)

Módulo independente em `launcher/navigator.py` responsável pela navegação autônoma nos menus do jogo até o cockpit na garagem de Interlagos.

### Características principais

1. **Hardware Scancodes (DirectInput / DirectX 12)**:
   - Utiliza a API nativa do Windows `SendInput` com scancodes de teclado de baixo nível e flag `KEYEVENTF_SCANCODE` / `KEYEVENTF_EXTENDEDKEY` (necessário para a engine do F1 25 detectar inputs de teclado).
   - Duração da pressão da tecla configurável (`--key-hold`, padrão `0.08s / 80ms`) para garantir captura pelos frames do jogo.

2. **Verificação de foco da janela**:
   - Detecta e monitora a janela do F1 25 (`F1® 25`, processo `F1_25.exe`).
   - Se a janela perder o foco (ex: usuário deu Alt+Tab), a automação tenta restaurar o foco ou pausa/aborta imediatamente com aviso, evitando enviar teclas para outros programas.

3. **Tecla de emergência (Kill-Switch)**:
   - Tecla padrão: `ESC` (configurável via `--emergency-key`).
   - Monitoramento contínuo e não-bloqueante via `GetAsyncKeyState`.
   - Ao pressionar `ESC` a qualquer momento (durante contagem regressiva ou entre passos), a automação para no mesmo instante.

4. **Modo Simulação (`--dry-run`)**:
   - Permite testar e inspecionar a sequência no terminal sem enviar nenhuma tecla ao jogo.

5. **Sequência totalmente configurável**:
   - Permite carregar sequências personalizadas via arquivos JSON (`--sequence`).

---

## Sequência mapeada: Time Trial > Brasil (Interlagos)

Fluxo executado automaticamente:

1. `ENTER` — Avançar da tela inicial até o menu principal.
2. `ENTER` — Menu principal: confirmar / entrar.
3. `↓ × 3` — Navegar no menu até Tomada de Tempo.
4. `ENTER` — Confirmar seleção de Tomada de Tempo.
5. `ENTER` — Confirmar categoria de carros.
6. Esperar 0.5s + `ENTER` — Confirmar seleção da categoria.
7. `→ × 8` — Navegar opções de equipe/carro.
8. `ENTER` — Confirmar equipe/carro.
9. `→` — Avançar para opções de sessão.
10. `ENTER` — Confirmar opções de sessão.
11. `→` — Avançar para seleção de circuitos.
12. `ENTER` — Abrir lista de circuitos.
13. `→ × 23` — Navegar na lista de circuitos até Brasil / Interlagos.
14. `ENTER` — Confirmar Brasil (Interlagos) e iniciar carregamento da sessão.

---

## Como usar no Windows

Na raiz do repositório, com Python 3 instalado:

### 1. Diagnóstico da instalação e processo
```powershell
py -3 -m launcher --diagnose
py -3 -m launcher --diagnose --json
```

### 2. Listar a sequência de passos mapeada
```powershell
py -3 -m launcher --list-sequence
```

### 3. Simular a automação sem enviar teclas reais (Dry-Run)
```powershell
py -3 -m launcher --navigate --dry-run
```

### 4. Executar fluxo completo: Lançar Steam + Aguardar jogo + Navegar até Interlagos
```powershell
py -3 -m launcher --launch --wait 240 --navigate --verify-udp
```

### 5. Executar apenas a navegação (com o jogo já aberto)
```powershell
py -3 -m launcher --navigate
```

### Parâmetros configuráveis da navegação

| Parâmetro | Padrão | Descrição |
|---|---|---|
| `--start-delay` | `28.0` s | Tempo de espera inicial após a janela ser detectada antes do 1º Enter. |
| `--step-interval` | `4.0` s | Intervalo padrão de espera entre passos/telas para acomodar o carregamento completo de cada tela. |
| `--key-interval` | `0.25` s | Intervalo entre repetições consecutivas de tecla (ex: nas 23 setas no carrossel de pistas). |
| `--key-hold` | `0.08` s | Tempo que cada tecla permanece pressionada (DirectInput). |
| `--emergency-key` | `ESC` | Tecla para cancelamento emergencial imediato. |
| `--no-require-focus` | - | Desativa a checagem obrigatória de foco da janela. |
| `--no-auto-focus` | - | Não tenta trazer a janela do jogo para frente se estiver desfocada. |
| `--dry-run` | - | Simula a sequência no console sem enviar teclas reais. |
| `--sequence ARQUIVO` | - | Caminho para arquivo JSON com sequência customizada. |
| `--verify-udp` | - | Após a navegação, escuta `PacketSessionData` na porta `20777` para confirmar chegada em Interlagos (ID 16). |

### Atalhos rápidos (.bat)

- `launcher/iniciar_time_trial_brasil.bat` — Lança o jogo pela Steam e navega até Interlagos.
- `launcher/simular_time_trial_brasil.bat` — Simula a navegação no console sem interferir no jogo.
- `launcher/diagnostico.bat` — Imprime diagnóstico da instalação Steam e processos ativos.

---

## Segurança e limites

- Não altera saves, perfil, arquivos do jogo nem configurações do usuário.
- Não executa `F1_25.exe` diretamente; utiliza o protocolo oficial da Steam (`steam://run/3059520`) preservando o EA AntiCheat.
- Não injeta código ou DLLs no processo do jogo.
- Verifica o foco da janela do F1 25 antes de emitir inputs para evitar digitar em outros programas.
- Tecla `ESC` atua como interrupção imediata a qualquer momento.

---

## Testes automatizados

```powershell
py -3 -m pytest tests/test_launcher_navigator.py tests/test_launcher_steam.py -v
```

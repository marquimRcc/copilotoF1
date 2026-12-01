# 📊 Status do Projeto - Copiloto F1

Documento de acompanhamento do plano, fases e próximos passos.

**Repositório Oficial:** [github.com/marquimRcc/copilotoF1](https://github.com/marquimRcc/copilotoF1)

---

## 🚦 Status Geral por Fase

| Fase | Descrição | Status | Detalhes |
|---|---|---|---|
| **Fase 1** | Fundação, Protocolo UDP F1 e Gravador CSV | ✅ **Concluído** | Parsers de pacotes (Header 24/29b, CarTelemetry, LapData, Session), fila assíncrona CSV e simulador de testes locais. |
| **Fase 2** | Motor de Análise e Base de 24 Circuitos | ✅ **Concluído** | Motor de diagnóstico comparativo curva a curva (frenagem, ápice, marcha, coasting, retomada) e 24 circuitos sem sobreposição. |
| **Fase 3** | HUD Compacto em Tempo Real (450x230) | ✅ **Concluído** | 3 layouts, 6 temas, Systray sincronizado, Click-Through, High-DPI, Live Delta, indicador de volta inválida e alerta sonoro opcional. |
| **Fase 4** | Launcher Steam + Navegação Time Trial F1 25 | ✅ **Concluído** | Descoberta Steam/VDF, inicialização segura via `steam://run/3059520`, automação via hardware scancodes e verificação opcional via UDP. |

---

## 🎯 Próximos Passos Recomendados

1. **Validação em pista no F1 25 (Windows):**
   * Rodar `py -3 -m launcher --launch --wait 240 --navigate --verify-udp` para confirmar a sequência de menus no seu perfil.
   * Iniciar o HUD via `iniciar_hud.bat` (com o jogo em **Janela sem Bordas**) e validar o Live Delta e os alertas visuais/sonoros.
2. **Calibração fina por pista:**
   * Usar `tools/sync_circuits_fastf1.py` (quando quiser atualizar a partir de dados FastF1) seguido de `--sanitize-local` para garantir ausência de sobreposições.

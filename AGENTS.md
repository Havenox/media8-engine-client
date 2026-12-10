# Instruções para Agentes — `media8-engine-client`

1. Leia `.agents/skills/editar-video-m8/SKILL.md` antes de iniciar qualquer edição ou lote.
2. **Descoberta centrada em projeto:** a configuração inicial (`.env`) define apenas servidor (`M8_ENGINE_URL`), credencial opcional (`M8_API_KEY`) e a pasta raiz opcional dos projetos (`M8_PROJECTS_ROOT`). Brutos, assets, referências (arquivos ou URLs) e visual (**Brand Kit**) são resolvidos **por projeto**.
3. **Nunca** envie vídeos brutos pesados por MCP ou prompt: use sempre `python m8.py upload-project <slug> <pasta>` / `upload` (streaming SHA-256) ou `python m8.py ingest-url` quando a mídia vier de link (Instagram, YouTube, TikTok, Drive).
4. **Fluxo em 2 Macro-Fases (salvo pedido explícito de piloto automático):**
   - **Macro-Fase 1 (Preparo + Compilação):** corta na onda, transcreve, gera B-rolls/recortes 2.5D, compila no `scene-builder` e entrega o link do Studio (`http://192.168.18.18:3010/#project/<slug>`) para aprovação humana **antes** de renderizar.
   - **Macro-Fase 2 (Render GPU + QA + Entrega):** só inicia após aprovação no Studio (ou se o usuário pedir modo automático no prompt inicial). Salva `final.mp4` em `<projeto>/prontos/` (ou `M8_EXPORTS_ROOT`).
5. **Brand Kit vivo & Feedback Ledger:** mudanças visuais pedidas pelo usuário devem ser registradas em `python m8.py feedback <slug> ...`. Ajustes pontuais ficam no projeto; regras permanentes evoluem o Brand Kit via `feedback --scope brand_kit --promote-kit <kit>` ou `brand-kit-evolve`.
6. **Lotes multi-projeto (10+ projetos):** dispare etapas pesadas (`transcribe`, `cutout`, `rea-analyze`, `render`, `qa`, `wave-cut`, `slice-broll`) com `--async --batch <lote>` e aguarde com `python m8.py batch-wait <lote>`. Nunca rode downloads/renders pesados síncronos concorrendo sem o scheduler do servidor.
7. **Preservar `"locked": true`:** jamais passe `--overwrite-locked` em recompilações se houver cenas ajustadas manualmente no Studio, a menos que o usuário autorize explicitamente.
8. **Nunca** execute `purge-total` sem confirmação explícita do usuário repetindo o slug exato do projeto.

## Perfis versionados

Selecione um `edit-preset` por projeto. O servidor seleciona inicialmente `media8-preset-v1` se o campo for omitido. Use `ref-profiles` para evidências e `Brand-Kit` para identidade e preferências por categoria. Vincule a revisão e o hash ao registrar um parecer visual.

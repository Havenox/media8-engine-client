# Instruções para Agentes — `media8-engine-client`

Este workspace é o **cliente leve de produção** conectado ao servidor **`media8-engine`** (`:8780`). Todo processamento pesado (RTX 5070, WhisperX, `bgremover`, `hf-renderer`, RapidOCR CUDA, RustFS S3) roda no servidor; aqui o agente opera exclusivamente via **`python m8.py`**.

## Regras para Economizar Tokens e Tempo
- **NÃO** leia `m8.py` nem `README.md` durante uso normal; execute direto `python m8.py <comando>`.
- **NÃO** escreva `curl`, scripts ad-hoc ou loops de polling na mão; `m8.py` já cuida de streaming SHA-256, retries e downloads.
- Use `python m8.py words <id> --table` (ou JSON compacto) em vez de tentar ler arquivos inteiros de transcrição.
- Ao receber links externos (YouTube, Reels, TikTok, etc.), use `python m8.py ingest-url "<url>" --intent <inspect|return|rea_analyze|save_inbox|save_reference|save_asset>`; se retornar `AUTH_REQUIRED`/`COOKIE_EXPIRED`/`CHALLENGE_REQUIRED`, pare imediatamente e avise o usuário sem insistir.

## Configuração Inicial e Alteração de Pastas
- Se `python m8.py config --show` retornar `configured: false` (ou se a pessoa pedir para trocar pastas/URL/brand-kit):
  1. Use `ask_question` (ou pergunte no chat se não houver modal) solicitando:
     - **URL do servidor** (`http://localhost:8780` no `Havenox-PC` ou `http://192.168.18.18:8780` na rede local / PC da Shay)
     - **Pasta de entrada** (onde os vídeos brutos ficam no computador local)
     - **Pasta de saída** (onde os renders finais aprovados serão salvos)
     - **Brand Kit padrão** (consultar antes `python m8.py brand-kits`, padrão `consultorio-elegancia`)
  2. Salve em `.env` com:
     ```bash
     python m8.py config --url "<url>" --input-dir "<entrada>" --output-dir "<saida>" --brand-kit "<kit>" --create-dirs
     ```
  3. Valide com `python m8.py check`.

## Fluxo Obrigatório de Produção (Skill `editar-video-m8`)
Siga a skill `.agents/skills/editar-video-m8/SKILL.md`:
1. Nunca pule a auditoria visual de `contact_sheet.jpg` (`read_file` em `.cache/<id>/contact_sheet.jpg`) antes de escolher B-rolls.
2. Em `cutout` de falantes em mesa/podcast, preserve sempre microfone e suporte (`--prompts "person,microphone,microphone stand"` — padrão já aplicado pelo `m8.py`).
3. Ao compilar um projeto após edições manuais no `hf-studio` (`:3010`), mantenha cenas editadas pelo humano com `"locked": true` e **não** use `--overwrite-locked` sem autorização.
4. Após `render`, inspecione obrigatoriamente `.cache/<id>/portao.png` via `read_file` antes de entregar o vídeo ao usuário.

## Política de Purga & Storage Tiering (CRÍTICO)
- **Pasta de SAÍDA (`M8_OUTPUT_DIR`):** **JAMAIS** apague arquivos entregues na saída automaticamente.
- **Pasta de ENTRADA (`M8_INPUT_DIR`):** nunca apague brutos originais do usuário sem aprovação explícita.
- **Storage Tiering (`WARM` / `COLD` / `PURGE_TOTAL`):**
  - Nunca execute `python m8.py tier ... --to WARM|COLD` nem `python m8.py purge-total ...` automaticamente após um render.
  - Somente execute transições de tier ou `purge-total` quando o usuário pedir explicitamente (e, para `purge-total`, confirme antes o `project_id` exato).

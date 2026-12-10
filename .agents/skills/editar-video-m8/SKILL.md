---
name: editar-video-m8
description: Playbook completo para editar 1 ou N projetos de vídeo em lote via media8-engine (CLI m8.py na LAN) com fluxo em 2 Macro-Fases (prévia no HyperFrames Studio antes do render), Brand Kits vivos com Feedback Ledger e fila inteligente de GPU/RAM.
---

# Editar Vídeo M8 (Fluxo por Projeto, Brand Kit Vivo & Lote)

Você controla o servidor **`media8-engine`** (`:8780`) usando **`python m8.py`**. O servidor executa GPU Lock, `ResourceScheduler`, fila SQLite persistente, FFmpeg NVENC, WhisperX, `bgremover`, `rea-video`, `hf-renderer` e `rapidocr_cuda`. Você **não** edita vídeo localmente com `ffmpeg` nem lê vídeos pesados via MCP.

---

## Princípio 0 — Infraestrutura & Descoberta por Projeto

1. Valide conexão e fila no início do trabalho:
   ```bash
   python m8.py check
   ```
   - Se `projects_root` existir, rode `python m8.py scan` e apresente ao usuário os projetos encontrados (`brutos`, `assets`, `referencias`, links `.txt/.url`).
   - Se o usuário passar **caminhos personalizados** (1 ou 10 pastas diferentes no prompt), rode `python m8.py scan <caminho> --single` para cada um.
   - Se o usuário enviar **links da internet** (Instagram/YouTube/TikTok/Drive) para referência ou bruto, use `python m8.py ingest-url "<url>" --intent ... --project <slug> [--async --batch <lote>]`.

2. **Confirme antes de executar** (a menos que já esteja claro no prompt):
   - **Quais projetos** entrarão na rodada (`slugs` sugeridos pelo `scan`);
   - **Identidade visual / Brand Kit:**
     - Rode `python m8.py brand-kits`. Se houver um kit aderente, use-o;
     - Para um vídeo de referência, analise ou consulte o `ref-profile`. Use seu índice e breakdown para justificar overrides ou derivar um `edit-preset`. Crie um `Brand-Kit` com base no briefing e nos documentos de identidade do cliente.
   - **Modo de execução:**
     - **Padrão (`review`, 2 Macro-Fases):** preparar tudo e **parar no HyperFrames Studio (`:3010`)** para aprovação visual antes de renderizar;
     - **Piloto automático (`autopilot`):** somente se o usuário pedir explicitamente *"já renderiza tudo / sem parar"*.

---

## Macro-Fase 1 — Ingestão, Preparo de IA & Compilação até o Studio

### Estratégia para 1 projeto vs N projetos (ex.: 10 projetos no mesmo prompt)
- Nunca lance 10 subagentes disparando comandos pesados síncronos sem fila. Use **`--async --batch <id_lote>`** nas etapas pesadas e **`m8.py batch-wait <id_lote>`** para aguardar a conclusão controlada pelo `ResourceScheduler` (que serializa `whisperx`/`bgremover`/`rea-video`, permite **2 renders HF em paralelo** e até **4 encodes NVENC** rápidos).
- Para organizar specs complexos em 10 projetos, você pode usar **subagentes** para preparar cada `project.spec.json` após a transcrição/assets ficarem prontos em lote.

### Passo a passo da Macro-Fase 1
1. **Upload estruturado por projeto:**
   ```bash
   python m8.py upload-project <slug> "<pasta_do_projeto>"
   ```
   *(Envia `brutos/` → `inbox`, `assets/` → `hf/assets`, `referencias/` → `inbox/references`, e lista URLs de `.txt`/`.url` encontradas).*
2. **Ruído & Corte na onda:**
   - `python m8.py noise-check <slug>` (se > `-42 dBFS` com pico próximo à fala, confirmar `denoise`/limiar).
   - Monte `edl.json` (remova erros/respiros `>= 0.25s`) e execute:
     ```bash
     python m8.py wave-cut <slug> --edl edl.json [--async --batch b_prep]
     ```
3. **Transcrição + Palavras na Onda:**
   ```bash
   python m8.py transcribe <slug> --async --batch b_prep
   python m8.py batch-wait b_prep
   python m8.py words <slug>
   ```
4. **Curadoria Visual & Recorte 2.5D (quando houver B-roll/split):**
   - `python m8.py contact-sheet <slug>` → inspecione `.cache/<slug>/contact_sheet.jpg` e escolha trecho contínuo **5–12s literal ao trecho falado** (Regra 3 e 5 em [padrao-ouro-v2.md](references/padrao-ouro-v2.md)).
   - `python m8.py slice-broll <slug> --source ... --start ... --duration 6.5 --out broll_hook.mp4 --async --batch b_assets`
   - `python m8.py cutout <slug> --start 0 --duration 6.5 --out hook.webm --async --batch b_assets`
   - `python m8.py batch-wait b_assets`
5. **Compilação HyperFrames:**
   - Escreva `spec.json` seguindo [spec-schema.md](references/spec-schema.md) e as 10 regras de [padrao-ouro-v2.md](references/padrao-ouro-v2.md).
   - Compile preservando cenas editadas manualmente (`"locked": true`):
     ```bash
     python m8.py compile <slug> --spec spec.json
     ```
6. **Ponto de Parada (Modo `review` padrão):**
   - Entregue ao usuário os links do Studio:
     - **`http://192.168.18.18:3010/#project/<slug>`** (um por projeto do lote)
     - Além dos dados de transcrição/cenas usadas e perguntas diretas se deseja ajustar texto, timing, B-roll, estilo ou seguir para o render.
   - **Pare aqui e aguarde o ok ou os ajustes**, salvo em modo `autopilot`.

---

## Loop de Feedback & Brand Kit Vivo

Sempre que o usuário pedir ajustes depois de ver no Studio:
1. **Registre cada feedback** no livro do projeto:
   - Ajuste só deste vídeo:
     ```bash
     python m8.py feedback <slug> --comment "Trocar B-roll s2 para trecho mais próximo" --category broll --scope project
     ```
   - Ajuste que deve virar regra padrão para os próximos vídeos do kit:
     ```bash
     python m8.py feedback <slug> --comment "Legenda sempre 58px sem itálico agressivo" --category legenda --scope brand_kit --promote-kit <kit_id> --rule-patch-json '{"caption":{"font_px":58}}'
     ```
     *(Ou evolua diretamente via `python m8.py brand-kit-evolve <kit_id> --patch-json ... --reason "..." --source-project <slug>`).*
2. Recompile com `python m8.py compile <slug> --spec spec_atualizado.json` (respeitando `"locked": true`!) e peça nova revisão no Studio quando aplicável.

---

## Macro-Fase 2 — Render GPU, QA Gate & Entrega

1. **Renderização em lote / individual (`--async --batch`):**
   ```bash
   python m8.py render <slug> --quality delivery --async --batch b_render
   python m8.py batch-wait b_render
   ```
   *(O `ResourceScheduler` executa até `2` renders HyperFrames em paralelo na RTX 5070 sem estourar memória/VRAM).*
2. **Download para `<projeto>/prontos/` & Inspeção Final (`portao.png`):**
   ```bash
   python m8.py download <slug> renders/final.mp4 --out-dir "<pasta_do_projeto>/prontos"
   python m8.py download <slug> renders/portao.png --out ".cache/<slug>/portao.png"
   ```
   *(Ou em render síncrono de 1 projeto: `python m8.py render <slug> --out-dir "<pasta_do_projeto>/prontos"` já executa render + QA OCR GPU + download).*
3. Inspecione `.cache/<slug>/portao.png` visualmente (`passou: true`, zero cortes fora da zona segura `x 140..940, y 230..1530`, `-14 LUFS`, `<= -1.0 dBTP`). Se algum item falhar, ajuste e re-renderize apenas o projeto reprovado.

---

## Higiene & Pós-Entrega

- **Nunca** chame `purge-total` automaticamente. Pergunte ao usuário após a entrega se deseja mover para `WARM` (`m8.py tier <slug> --to WARM`, liberando brutos do SSD e mantendo S3 RustFS) ou `COLD`.

Consulte `skills-read ID@VERSÃO` antes de derivar um método com a técnica. Preserve o preset pai e fixe a versão da skill no registro derivado. Configure a marca via `identity_tokens` e `editorial_defaults` por categoria. Quando a máscara estiver pendente, inspecione overlay e frame original e registre o parecer antes de repetir o recorte. Use `visual-qa PROJETO --capture` após a compilação.

---
name: editar-video-m8
description: Edite vídeos individuais ou em lote na Media8 Engine pela CLI m8.py e MCP. Use para compilar, revisar no HyperFrames Studio, aplicar ref-profile, edit-preset, Brand-Kit e skills versionadas, ou renderizar e entregar projetos.
---

# Editar vídeo no Media8

## Escopo do pedido e aprovação

Em workspaces e projetos da Media8, aplique as regras deste repositório e da skill `editar-video-m8` antes do modo automático da skill genérica `editor-video`.

1. **Investigar ou diagnosticar.** Trabalhe em leitura. Entregue o diagnóstico e aguarde a decisão do editor. Preserve a receita e o HTML, sem compilar ou renderizar.
2. **Editar, corrigir ou ajustar.** Atualize a receita, use `scene-compile` para recompilar, rode Visual QA e entregue o link do HyperFrames Studio com a revisão e o `composition_hash`. Pare até o editor se pronunciar. As edições passam pela receita e pelo compilador.
3. **Aprovar após revisão.** Quando o editor disser “aprovado, pode renderizar”, registre a nota do aval com `m8_project_approve` ou `m8.py approve <slug> --hash <hash-revisado> --note "Aval do editor"` e só então execute o render `delivery`. Reconheça alertas de QA explícitos com `--acknowledge-qa-warnings` apenas quando o editor os aceitar.
4. **Editar e renderizar no mesmo pedido.** Com autorização explícita do editor no prompt inicial, use `visual_qa_mode=autopilot`, `autopilot_authorized=true` e `authorization_note` registrando o aval. Conclua Visual QA para o hash atual antes de renderizar.

## Acesso obrigatório à rede (LAN + Git remoto)

Este cliente depende de acesso à rede local (`M8_ENGINE_URL`, ex.: `http://192.168.18.18:8780`, Studio `:3010`, MCP `/mcp/`) e ao Git remoto (`origin/main`). Em ambientes com sandbox restrito (como Codex, Claude Code ou Cursor com `network_access: false`), execute `python m8.py check`, `python m8.py update` e todos os comandos `m8.py` **fora do sandbox**, solicitando permissão escalada com acesso à rede já na primeira chamada. Nunca declare o servidor offline nem pare o fluxo por erro de conexão (`server_version_unavailable`, `WinError 10060`, `update_check_unavailable`, `health_error`/`network_hint`) ocorrido dentro de sandbox sem rede — reexecute fora do sandbox com acesso à LAN e ao Git remoto primeiro.

## Atualizar o cliente

Execute `python m8.py update` ou `.\update.ps1` na branch `main` com acesso à LAN e ao Git remoto. O atualizador verifica as versões mínimas dos dois lados antes de aplicar fast-forward. Pastas e arquivos locais de trabalho não rastreados (como `projetos/`, `.production/` e saídas locais) não bloqueiam a atualização — apenas branch diferente de `main`, arquivos rastreados do cliente modificados localmente ou colisão direta de caminho bloqueiam.

Em `.env`, defina `M8_AUTO_UPDATE=off|notify|on` (o padrão é **`on`**). `off` exibe apenas a compatibilidade no `check`, `notify` avisa sobre versão disponível com cache de cinco minutos e `on` aplica a atualização compatível automaticamente ao executar `check`. O timeout de `git fetch` é `15s` no `check` e `30s` no `update` (configurável via `M8_UPDATE_TIMEOUT`), com fallback para `origin/main` já baixado localmente quando houver.

**Pare imediatamente** se o JSON de `check` ou `update` trouxer `reload_required: true` ou `reload_skills: true`. Antes de responder ao usuário, citar comandos ou executar qualquer outro comando, releia do disco cada arquivo em `reload_files`. Se a lista estiver ausente ou vazia, releia `AGENTS.md` e `.agents/skills/editar-video-m8/SKILL.md`. Se um caminho tiver sido removido pela atualização, confirme a ausência e descarte as instruções antigas. Na resposta, confirme em uma linha quais arquivos foram atualizados e relidos, mesmo quando o pedido for apenas uma pergunta ou diagnóstico.

Se o JSON de `check` ou `update` retornar `health_error` ou `status: "update_check_unavailable"` dentro de sandbox sem rede, reexecute fora do sandbox com acesso à LAN e ao Git remoto. Se o `check` tiver rodado em modo `notify` ou sem acesso ao remoto, execute `python m8.py update` com acesso à rede antes de pedir ação manual ao operador. Só reporte falha ao operador se ocorrer também fora do sandbox, citando `health_error` ou `update_error`, e use a CLI ou o MCP conforme o contrato disponível sem improvisar chamadas HTTP diretas.

## Descobrir projeto e modo

1. Rode `python m8.py check`. **Pare imediatamente** se o JSON de `check` ou `update` trouxer `reload_required: true` ou `reload_skills: true`. Antes de responder ao usuário, citar comandos ou executar qualquer outro comando, releia do disco cada arquivo em `reload_files`. Se a lista estiver ausente ou vazia, releia `AGENTS.md` e `.agents/skills/editar-video-m8/SKILL.md`. Se um caminho tiver sido removido pela atualização, confirme a ausência e descarte as instruções antigas. Na resposta, confirme em uma linha quais arquivos foram atualizados e relidos, mesmo quando o pedido for apenas uma pergunta ou diagnóstico. Use `scan` para a raiz configurada ou `scan <pasta> --single` para uma pasta indicada. Confirme o slug quando houver mais de um candidato.
2. Use `upload-project <slug> <pasta>` para enviar `brutos → inbox`, `assets → hf/assets` e arquivos em `referencias → inbox/references`. Os vídeos seguem pela CLI com upload em streaming. Para links, siga o fluxo de descoberta abaixo.
3. O modo padrão é revisão no Studio antes do render. Use autopilot somente sob pedido explícito. Comandos pesados da CLI entram na fila e aguardam o resultado automaticamente. Em lote, use `--batch <lote>` e `batch-wait <lote>` entre etapas dependentes. Use `--no-wait` para obter só o ticket. Ctrl+C encerra a espera local e mantém o job em execução. Consulte com `python m8.py job <id>` ou cancele explicitamente com `python m8.py cancel <id>`. Um job HTTP concluído pode devolver `mask_review_required`. Confira o resultado.

Para localizar projetos no servidor, rode `python m8.py projects`. A lista omite tamanhos por padrão. Use `--tier hot` para consultar só HOT, ou `--tier warm|cold|all` conforme o caso, e `--sizes` se precisar dos MBs. Confira avisos de tamanhos parciais e tiers indisponíveis.

## Descobrir mídia e referências por URL

**Nunca use busca na web (`web_search`)** para descobrir título, canal, duração, metadados ou conteúdo de links de vídeo (YouTube, Instagram, TikTok, Vimeo e afins) ou do Google Drive. Após `python m8.py check`, siga o fluxo correspondente.

- **Para inspecionar, validar ou desambiguar links de vídeo**, use sempre `python m8.py ingest-url "<url>" --intent inspect` ou `m8_ingest_url` com `intent="inspect"`. A consulta vai direto ao satélite `m8-media-downloader` e pode identificar vídeos não listados ou recém-publicados.
- **Para arquivos e pastas do Google Drive**, use sempre `python m8.py drive-scan <slug> --link "<url>"` ou `m8_drive_scan`. Nunca use `ingest-url` para links do Drive.
- **Para links ambíguos ou divergentes**, compare o texto Markdown com o destino real (`href`). Inspecione os candidatos com a ferramenta nativa apropriada antes de perguntar ao operador qual referência usar.

## Importar a partir do Google Drive

1. Escaneie um projeto HOT com `python m8.py drive-scan <slug> --link URL` ou `m8_drive_scan(project_id, links)`. Repita `--link` para várias fontes. Omita os links para reescanear as fontes vinculadas.
2. Consulte `python m8.py drive-sources <slug> --scan-id ID` ou `m8_drive_sources`. Siga `next_cursor` com `--cursor` enquanto houver páginas. Apresente os itens relevantes e confirme a seleção ou os papéis apenas quando forem ambíguos.
3. Envie uma seleção explícita com `python m8.py drive-ingest <slug> --selection selecao.json` ou `m8_drive_ingest`. O JSON contém `scan_id` e `items`, com `drive_file_id` e `role` em cada item. Os papéis são `inbox`, `asset`, `reference`, `doc` e `recipe`. Use `target_name` se necessário, `normalize` para mídia, `ref_resolution` para referências e `allow_sdr_master_transcode` para inbox quando o editor autorizar.
4. Consulte `job <id>` / `m8_job_status` até o término. Se precisar interromper, use `cancel <id>` / `m8_job_cancel`. Para retry, selecione apenas itens elegíveis que falharam. Use `stored_path` do recibo na receita. Em campos relativos a `hf/`, retire esse prefixo e preserve a extensão retornada.
5. Se o Drive negar exportação de arquivo Workspace com `drive_export_auth_required`, informe o editor e aceite um arquivo já exportado por upload. Mantenha o catálogo como trilha de procedência.

## Baixar listas sem edição

Para pedidos de baixar e numerar uma lista, use `python m8.py download-batch --urls-file links.txt --out pasta`. Preserve a ordem de entrada. Use `--prefix`, `--pad` ou `--template` para o padrão de nomes solicitado. A CLI valida e retoma pelo mesmo destino.

Aplique **GPU / CUDA / NVENC FIRST** nos encodes elegíveis. O gateway usa Full HD pelo lado menor e modo `fast` por padrão. Para compactar, use `--resolution 720p --mode light`. Só peça `4k` ou `source` quando o usuário solicitar. Use `edit` para mídia de timeline. Deixe o downloader decidir entre remux e encode. Se uma operação futura exigir FFmpeg local, teste NVENC primeiro e registre o motivo antes de recorrer à CPU.

## Decidir os três perfis

| O briefing pede | Ação |
| --- | --- |
| Identidade de um cliente | Consulte `brand-kits`. Selecione explicitamente o `Brand-Kit` adequado em `brand_kit`. Projetos novos sem seleção seguem sem kit implícito. |
| Estilo de edição conhecido | Consulte `edit-presets` ou `m8_edit_presets_list`; fixe uma publicação em `edit_preset`. Sem seleção, a biblioteca usa seu padrão, inicialmente `media8-preset-v1@1.0.0`. |
| Aprender de um vídeo | Consulte/reaproveite o `ref-profile`. Use evidências para propor cenas, parâmetros ou derivar um preset. |
| Técnica específica | Use `m8_skills_list` e leia só o pacote relevante com `m8_skills_read(skill_id, version)`. Leia uma referência com `reference` quando a decisão exigir detalhe. CLI equivalente: `skills-list` e `skills-read ID@VERSÃO --reference references/ARQUIVO.md`. |
| Overlay / apresentador recorrente | Consulte `overlay-profiles list` / `get <alias>` (ex.: `popcine_ciclope`) ou `m8_overlay_profiles_list` / `m8_overlay_profiles_get`, e passe `overlay_profiles: [...]` ou `compile --overlay-profile <alias>`. |
| Personagem 2.5D / asset reutilizável | Consulte `assets list` / `get <ref>` (`m8_library_assets_list` / `m8_library_assets_get`) ou promova de um projeto HOT aprovado com `assets promote` (`m8_library_assets_publish`). |

A configuração efetiva parte de **um** `edit-preset`. O `Brand-Kit` aplica `identity_tokens` e `editorial_defaults` da categoria selecionada. `locked_params` bloqueia defaults editoriais conflitantes do kit. `overrides` explícitos do projeto entram por último. Para alterar um campo travado ou um token de identidade do kit, informe `override_reason`. Confira `field_provenance` em `recipe/resolved-config.json`. Preserve as versões da receita ao iterar. Para reutilizar um novo estilo, derive um novo ID ou versão com `m8_edit_preset_save(document, parent)`; o pai permanece disponível.

**Referência por URL.** Para vídeos, rode `python m8.py ingest-url "<url>" --intent inspect` ou `m8_ingest_url` com `intent="inspect"` para verificar os metadados antes de usar `rea_analyze` ou confirmar a referência com o editor. Consulte `m8_ref_profiles_list(platform, stable_id)` se conhecer o identificador da publicação. Caso contrário, use `m8_ingest_url` / `ingest-url "URL" --project <slug> --intent rea_analyze`. O servidor identifica a publicação, a variante e a compatibilidade da análise. **Referência por arquivo.** Consulte por SHA-256 se conhecido ou use `m8_rea_analyze_reference` / `rea-analyze <slug> --ref inbox/references/ref.mp4`. Leia o índice com `m8_ref_profile_read(profile_id, revision)`; peça o breakdown completo com `pointer=""` ou recupere só o trecho necessário por JSON Pointer. Os eventos de sincronização são da mídia alvo.

## Engenharia reversa de séries

- Quando o usuário fornecer vários vídeos da mesma série ou estilo, use `m8_rea_analyze_series` ou `python m8.py rea-series` para obter um único `ref-profile` consolidado. Para mais de 8 episódios, proponha e confirme antes de iniciar uma amostra estratificada de 6 a 10 episódios do início, meio e fim ou a série completa.
- Declare `rea_coverage: N/M` em todo dossiê, resumo ou entrega que use REA. Informe separadamente os episódios examinados por transcrição ou por quadros. Identifique análises parciais ou por amostra explicitamente.
- A primeira resposta contém o identificador do job e do lote. Acompanhe com `m8.py batch-wait <batch_id>`. Use `m8.py job-episodes <job_id>` para ver cada episódio. Use `m8.py cancel <job_id> --episode <episode_id>` para cancelar só um episódio, `m8.py cancel <job_id>` para cancelar a série ou `m8.py cancel-batch <batch_id>` para cancelar o lote. Use `rea-series --series-id <id> --resume` para retomar com reaproveitamento das evidências.

## Preparar e compilar

- Avalie o áudio com `noise-check`. Se houver EDL, aplique `wave-cut --edl edl.json`. Use `transcribe` e `words` para localizar palavras na timeline. Para B-roll, inspecione `contact-sheet` e use `slice-broll` sobre um trecho coerente com a fala.
- Para recortes novos, chame `cutout` ou `m8_cutout_25d` para o trecho exato. A engine pede o frame e a prévia `/v1/mask/preview` ao Background Remover antes do recorte final. Em `mask_review_required`, abra o frame e o overlay via artefatos de QA. Registre o veredito com o `artifact_id`, SHA-256 e a revisão retornados. Reenvie os parâmetros aprovados para efetivar o recorte. Em uma rejeição, corrija a seleção e aprove a nova evidência antes de repetir.
- Fixe as skills necessárias no spec ou preset. `dom-2d` atende texto/GSAP/vidro SVG. Declare `threejs-scene-motion@1.0.1` para o runtime WebGL e conte com admissão exclusiva de `webgl-heavy`.
- Use `split-3layer@v2` para base/topo/foreground, `text-behind-subject@v1` para lettering com alfa, `beat-zoom-pulse@v1` para pulsos, `kinetic-headline@v1` para tipografia e `liquid-glass-card@1.0.0` para placa de vidro. A publicação editorial do vidro é `1.0.1`. O módulo integrado monta `apple-liquid-glass@1.0.0` automaticamente. Leia o manual novo e deixe o compilador manter esse pin.
- Use `word:<palavra>#<ocorrência>` ou `beat:<n>` conforme o alvo. Para um compasso (intenção `bar:<n>`), use a batida de início medida na faixa ou segundos. O parser atual rejeita seletores `bar:`. Confira os eventos produzidos e a região segura. Use caminhos locais e preserve cenas `"locked": true`.
- Compile com `python m8.py compile <slug> --spec spec.json` (ou `--overlay-profile popcine_ciclope` para injetar overlays combináveis). Use os [blocos e exemplos do spec](references/spec-schema.md). Consulte o [guia editorial legado](references/padrao-ouro-v2.md) quando o estilo solicitado usar esse histórico.

## Biblioteca Central de Assets, Overlay Profiles e Lip-Sync (`1.12.0+`)

1. **Descoberta antes de recriar do zero:** quando o editor mencionar um apresentador ou overlay por apelido (ex.: `popcine_ciclope`), consulte `python m8.py overlay-profiles list` / `overlay-profiles resolve popcine_ciclope` (ou `m8_overlay_profiles_*`). O perfil resolve automaticamente `Brand-Kit` fallback, `assets` (`library:ciclope-professor@1.0.0`), skill `character-presenter-25d@1.0.0` e `motion_defaults`, respeitando tudo o que o projeto definir explicitamente.
2. **Publicar e promover dados puros:** promova personagens/logos/fontes já validados em projetos HOT com `python m8.py assets promote --from-project <slug> --id <id> --version <ver> --type character_25d --name "<nome>" --entrypoint character.svg --file origem=destino` (ou `assets publish --dir <pasta>`). A `Asset Library` aceita apenas dados puros (`.svg`, `.glb`, `.png`, `.webp`, `.woff2`, `.ogg`, `.flac`, `rig.json`) e registra o snapshot em `recipe/library-lock.json`.
3. **Apresentador 2.5D (`character-presenter-25d@1.0.0`):** extrai automaticamente `hf/assets/gerado/voice-envelope.json` via `voice-envelope <slug>` (ou durante `scene-compile`) para lip-sync determinístico na narração, mantendo **varinha curta com comprimento fixo (`240 px`, `wand_fixed_length: true`, apenas direcionamento angular)** e **ocultação automática no `end_card` (`hide_on_final_card: true`)**.
4. **Atualizar pins:** recompilações posteriores mantêm os hashes fixados em `recipe/library-lock.json`; só passe `--refresh-profiles` em `compile` (ou `"refresh_profiles": true` no spec) quando o editor pedir atualização intencional para uma versão mais nova.

## QA visual antes do link do Studio

1. Capture a composição com `m8_visual_qa_artifacts(project_id, capture=true)` ou `python m8.py visual-qa <slug> --capture`. Inspecione legibilidade, timing, crop, máscaras, planos e bordas de elementos na folha e nos frames.
2. Registre `m8_visual_qa_verdict(project_id, verdict)` ou `visual-qa <slug> --verdict parecer.json` com os campos da [referência](references/spec-schema.md). Use a revisão e o SHA-256 mais recentes. Corrija a cena desbloqueada ou recompile pontualmente, recapture e confira. Respeite o teto de duas rodadas de ajuste por revisão. Com falhas persistentes, leve a evidência à revisão humana.
3. Envie o link do Studio devolvido pela engine. Em revisão, aguarde aprovação antes de renderizar. Para ajustes pedidos depois da prévia, use `feedback` com escopo de projeto. Promova ao `Brand-Kit` apenas uma preferência permanente pedida pelo usuário.

## Renderizar e entregar

- Use `render <slug> --quality delivery` após a aprovação ou sob autopilot autorizado. Em autopilot use `--visual-qa-mode autopilot --autopilot-authorized --authorization-note ...`; pendências sem aprovação bloqueiam a entrega automática.
- Aguarde o job, inspecione a QA técnica e baixe `renders/final.mp4` para `prontos/` ou a pasta indicada. A QA técnica de exportação complementa a QA visual da composição.
- Em S3, arquive via `tier <slug> --to WARM` se o editor precisar retomar a edição. WARM v2 preserva toda a árvore visível, inclusive `inbox/`, `inbox/references/` e diretórios vazios. `tier <slug> --to HOT` restaura a árvore e mantém a geração de rollback no NAS.
- COLD v2 guarda `recipe/` e, por padrão, os renders nos caminhos originais. Use `--no-keep-renders` para guardar só a receita. `hydrate-check` confere originais esperados em COLD e snapshots legados v1. `purge-total` exige confirmação explícita e slug exato.

## Caminhos de mídia no projeto

O comando `upload-project` consulta o preflight por SHA-256 antes de enviar cada arquivo. Quando a engine confirma reuso, a CLI aproveita o arquivo íntegro no mesmo projeto e papel, sem transmitir o corpo. Use o `stored_path` do recibo nas receitas e nas chamadas da engine. Recorte base, B-rolls e cutouts são publicados em `hf/assets/cut.mp4`, `hf/assets/stock/`, `hf/assets/cutouts/`, respectivamente. O preflight acusa colisões de destino com HTTP 409.

A Portaria pode armazenar vídeos pesados em H.264, vídeos transparentes em WebM e imagens em WebP. Na engine 1.6.1 com política de áudio por papel, envie trilhas e SFX para assets, onde são armazenados em Ogg Opus (.ogg). Envie fala e locução para inbox ou referências, onde PCM compatível vira FLAC (.flac) e formatos comprimidos passam intactos. Envie também as imagens de stock e as geradas por agentes, como Nano Banana, pelo fluxo de mídia do projeto. Use sempre o `stored_path` retornado pela engine na receita, inclusive após reuso por SHA-256. O recibo mostra `action`, tamanhos original e armazenado, economia de bytes e avisos de preservação de master ou fallback da GPU.

Use `--raw` ou `--normalize off` para conservar os bytes da entrada. Para referências com texto pequeno, selecione `--ref-resolution 1080p`. O padrão é 720p.

Nos campos da cena relativos a `hf/`, converta o caminho publicado para essa base. Para `stored_path=hf/assets/capa.webp`, use `assets/capa.webp` em `bg_src`. Preserve a extensão devolvida pela engine.

## Narração, Clonagem de Voz e Dublagem (`m8-voicebox`)

Quando o vídeo precisar de narração sintetizada, clonagem de voz de referência, efeitos `pedalboard`, timeline multi-voz (*Stories*) ou dublagem de vídeo:

1. **Consultar `Brand-Kit.voice` antes de narrar:** se o projeto usar um `Brand-Kit`, passe `brand_kit_id` em `m8_voice_generate` (ou `--brand-kit <id>` em `m8.py voice generate`). A engine aplica automaticamente perfil de voz, engine/tamanho, `instruct`, preset de efeitos `pedalboard` e `phonetic_glossary` (pronúncia correta de nomes e termos estrangeiros).
2. **Regra de destino na Portaria:**
   - **Fala-mãe do vídeo** (vai guiar cortes e legendas via `wave-cut` + `whisperx`): envie para `target="inbox"` (`stored_path` vira `.flac` lossless na Portaria para máxima precisão de palavra).
   - **Inserção, narração secundária, voz de overlay ou exportação de Story/Dublagem:** envie para `target="hf_assets"`, `subdir="voice"` (ou `"dub"`), recebendo `.ogg` Opus pronto para `hf/` (`assets/voice/...`).
3. **Clonagem e efeitos zero-copy:** use `m8_voice_profiles(action="add_sample", project_id=..., relative_path=...)` para extrair amostra direto de um bruto HOT (`/data/m8studio:ro`, sem re-upload). Use `m8_voice_effects(action="apply_to_project_audio")` para aplicar compressor/HPF/delay/pitch em qualquer faixa sem regenerar TTS.
4. **Efemeridade:** mantenha `ephemeral=True` (padrão) nas gerações da engine — apenas os arquivos publicados no projeto permanecem, mantendo o satélite limpo.
5. **Tools MCP e CLI equivalentes:** `m8_voice_models`, `m8_voice_profiles`, `m8_voice_generate`, `m8_voice_effects`, `m8_voice_stories`, `m8_voice_dub`, `m8_voice_captures` e grupo `python m8.py voice ...`.

# Instruções para Agentes — `media8-engine-client`

1. **No início da sessão, rode `python m8.py check`.** **Pare imediatamente** se o JSON de `check` ou `update` trouxer `reload_required: true` ou `reload_skills: true`. Antes de responder ao usuário, citar comandos ou executar qualquer outro comando, releia do disco cada arquivo em `reload_files`. Se a lista estiver ausente ou vazia, releia `AGENTS.md` e `.agents/skills/editar-video-m8/SKILL.md`. Se um caminho tiver sido removido pela atualização, confirme a ausência e descarte as instruções antigas. Na resposta, confirme em uma linha quais arquivos foram atualizados e relidos, mesmo quando o pedido for apenas uma pergunta ou diagnóstico. Leia `.agents/skills/editar-video-m8/SKILL.md` antes de iniciar qualquer edição ou lote.
   - Se o JSON de `check` ou `update` retornar `status: "update_check_unavailable"` ou outra falha na verificação remota, avise o operador em uma linha e cite `update_error` quando presente. Se o pedido depender de comandos ou contratos ausentes na CLI local para a `engine_version` reportada, pare e peça ao operador para executar `python m8.py update` com acesso ao remoto. Use a CLI ou o MCP conforme o contrato disponível, sem improvisar chamadas HTTP diretas.
2. **Descoberta centrada em projeto:** a configuração inicial (`.env`) define apenas servidor (`M8_ENGINE_URL`), credencial opcional (`M8_API_KEY`) e a pasta raiz opcional dos projetos (`M8_PROJECTS_ROOT`). Brutos, assets, referências (arquivos ou URLs) e visual (**Brand Kit**) são resolvidos **por projeto**.
3. **Nunca** envie vídeos brutos pesados por MCP ou prompt: use sempre `python m8.py upload-project <slug> <pasta>` / `upload` (streaming SHA-256) ou `python m8.py ingest-url` quando a mídia vier de Instagram, YouTube ou TikTok. Para links do Google Drive, use o fluxo de scan e seleção abaixo.

   **Nunca use busca na web (`web_search`)** para descobrir título, canal, duração, metadados ou conteúdo de links de vídeo (YouTube, Instagram, TikTok, Vimeo e afins) ou do Google Drive. Após `python m8.py check`, siga o fluxo correspondente.

   - **Para inspecionar, validar ou desambiguar links de vídeo**, use sempre `python m8.py ingest-url "<url>" --intent inspect` ou `m8_ingest_url` com `intent="inspect"`. A consulta vai direto ao satélite `m8-media-downloader` e pode identificar vídeos não listados ou recém-publicados.
   - **Para arquivos e pastas do Google Drive**, use sempre `python m8.py drive-scan <slug> --link "<url>"` ou `m8_drive_scan`. Nunca use `ingest-url` para links do Drive.
   - **Para links ambíguos ou divergentes**, compare o texto Markdown com o destino real (`href`). Inspecione os candidatos com a ferramenta nativa apropriada antes de perguntar ao operador qual referência usar.

4. **Fluxo em 2 Macro-Fases (salvo pedido explícito de piloto automático):**
   - **Macro-Fase 1 (Preparo + Compilação):** corta na onda, transcreve, gera B-rolls/recortes 2.5D, compila no `scene-builder` e entrega o link do Studio (`http://192.168.18.18:3010/#project/<slug>`) para aprovação humana **antes** de renderizar.
   - **Macro-Fase 2 (Render GPU + QA + Entrega):** só inicia após aprovação no Studio (ou se o usuário pedir modo automático no prompt inicial). Salva `final.mp4` em `<projeto>/prontos/` (ou `M8_EXPORTS_ROOT`).
5. **Brand Kit vivo & Feedback Ledger:** mudanças visuais pedidas pelo usuário devem ser registradas em `python m8.py feedback <slug> ...`. Ajustes pontuais ficam no projeto; regras permanentes evoluem o Brand Kit via `feedback --scope brand_kit --promote-kit <kit>` ou `brand-kit-evolve`.
6. **Lotes multi-projeto (10+ projetos):** dispare etapas pesadas (`transcribe`, `cutout`, `rea-analyze`, `render`, `qa`, `wave-cut`, `slice-broll`) com `--batch <lote>` e aguarde com `python m8.py batch-wait <lote>`. Nunca rode downloads/renders pesados síncronos concorrendo sem o scheduler do servidor.
7. **Preservar `"locked": true`:** jamais passe `--overwrite-locked` em recompilações se houver cenas ajustadas manualmente no Studio, a menos que o usuário autorize explicitamente.
8. **Nunca** execute `purge-total` sem confirmação explícita do usuário repetindo o slug exato do projeto.

Comandos pesados da CLI entram na fila por padrão e aguardam o resultado automaticamente. Use `--no-wait` para obter só o ticket ou `--batch <lote>` para coordenar disparos em paralelo. Durante a espera, Ctrl+C encerra a CLI e mantém o job no servidor. Acompanhe com `python m8.py job <id>` e cancele explicitamente com `python m8.py cancel <id>`.

O comando `python m8.py projects` lista os projetos sem calcular tamanhos. Use `--tier {all,hot,warm,cold}` para selecionar o tier e `--sizes` para calcular os MBs. Confira avisos de tamanhos parciais e tiers indisponíveis.

## Armazenamento S3

WARM v2 preserva toda a árvore visível do projeto, inclusive `inbox/`, `inbox/references/` e diretórios vazios. Para retomar a edição, use `tier <slug> --to HOT`. A restauração mantém a geração WARM no NAS para rollback. COLD v2 preserva `recipe/` e, por padrão, os renders em seus caminhos originais. Use `--no-keep-renders` para guardar só a receita. Consulte `hydrate-check` para conferir originais esperados em COLD ou em snapshots legados v1.

## Perfis versionados

Selecione um `edit-preset` por projeto. O servidor seleciona inicialmente `media8-preset-v1` se o campo for omitido. Use `ref-profiles` para evidências e `Brand-Kit` para identidade e preferências por categoria. Vincule a revisão e o hash ao registrar um parecer visual.

## Escopo do pedido e aprovação

Em workspaces e projetos da Media8, aplique as regras deste repositório e da skill `editar-video-m8` antes do modo automático da skill genérica `editor-video`.

1. **Investigar ou diagnosticar.** Trabalhe em leitura. Entregue o diagnóstico e aguarde a decisão do editor. Preserve a receita e o HTML, sem compilar ou renderizar.
2. **Editar, corrigir ou ajustar.** Atualize a receita, use `scene-compile` para recompilar, rode Visual QA e entregue o link do HyperFrames Studio com a revisão e o `composition_hash`. Pare até o editor se pronunciar. As edições passam pela receita e pelo compilador.
3. **Aprovar após revisão.** Quando o editor disser “aprovado, pode renderizar”, registre a nota do aval com `m8_project_approve` ou `m8.py approve <slug> --hash <hash-revisado> --note "Aval do editor"` e só então execute o render `delivery`. Reconheça alertas de QA explícitos com `--acknowledge-qa-warnings` apenas quando o editor os aceitar.
4. **Editar e renderizar no mesmo pedido.** Com autorização explícita do editor no prompt inicial, use `visual_qa_mode=autopilot`, `autopilot_authorized=true` e `authorization_note` registrando o aval. Conclua Visual QA para o hash atual antes de renderizar.

## SemVer e publicação

Use `PATCH` para correções, documentação e ajustes internos. Use `MINOR` para rotas ou funcionalidades retrocompatíveis. Use `MAJOR` para quebras de contrato. Publique a engine primeiro. O `min_server_version` do cliente deve ser menor ou igual ao `engine_version` que já responde em `GET http://localhost:8780/health` antes de publicar o cliente em `main`.

## Atualizar o cliente

Execute `python m8.py update` ou `.\update.ps1` com a branch `main` limpa. O atualizador verifica as versões mínimas dos dois lados antes de aplicar fast-forward. Em `.env`, defina `M8_AUTO_UPDATE=off|notify|on`. `off` exibe a compatibilidade no `check`, `notify` avisa sobre versão disponível com cache de cinco minutos e `on` aplica a atualização compatível ao executar `check`, quando o checkout está apto.

**Pare imediatamente** se o JSON de `check` ou `update` trouxer `reload_required: true` ou `reload_skills: true`. Antes de responder ao usuário, citar comandos ou executar qualquer outro comando, releia do disco cada arquivo em `reload_files`. Se a lista estiver ausente ou vazia, releia `AGENTS.md` e `.agents/skills/editar-video-m8/SKILL.md`. Se um caminho tiver sido removido pela atualização, confirme a ausência e descarte as instruções antigas. Na resposta, confirme em uma linha quais arquivos foram atualizados e relidos, mesmo quando o pedido for apenas uma pergunta ou diagnóstico.

Se o JSON de `check` ou `update` retornar `status: "update_check_unavailable"` ou outra falha na verificação remota, avise o operador em uma linha e cite `update_error` quando presente. Se o pedido depender de comandos ou contratos ausentes na CLI local para a `engine_version` reportada, pare e peça ao operador para executar `python m8.py update` com acesso ao remoto. Use a CLI ou o MCP conforme o contrato disponível, sem improvisar chamadas HTTP diretas.

## Ingestão pelo Google Drive

Escaneie o projeto HOT com `python m8.py drive-scan <slug> --link URL` ou `m8_drive_scan`. Consulte páginas em `drive-sources` e confirme a seleção e o papel no chat quando forem ambíguos. Enfileire os IDs selecionados com `drive-ingest <slug> --selection selecao.json` ou `m8_drive_ingest`. Acompanhe `job <id>` / `m8_job_status`, reenvie só itens elegíveis que falharam e use `stored_path` dos recibos. A skill `editar-video-m8` descreve as opções por papel.

## Caminhos de mídia no projeto

O comando `upload-project` consulta o preflight por SHA-256 antes de enviar cada arquivo. Quando a engine confirma reuso, a CLI aproveita o arquivo íntegro no mesmo projeto e papel, sem transmitir o corpo. Use o `stored_path` do recibo nas receitas e nas chamadas da engine. Recorte base, B-rolls e cutouts são publicados em `hf/assets/cut.mp4`, `hf/assets/stock/`, `hf/assets/cutouts/`, respectivamente. O preflight acusa colisões de destino com HTTP 409.

A Portaria pode armazenar vídeos pesados em H.264, vídeos transparentes em WebM e imagens em WebP. Na engine 1.6.1 com política de áudio por papel, envie trilhas e SFX para assets, onde são armazenados em Ogg Opus (.ogg). Envie fala e locução para inbox ou referências, onde PCM compatível vira FLAC (.flac) e formatos comprimidos passam intactos. Envie também as imagens de stock e as geradas por agentes, como Nano Banana, pelo fluxo de mídia do projeto. Use sempre o `stored_path` retornado pela engine na receita, inclusive após reuso por SHA-256. O recibo mostra `action`, tamanhos original e armazenado, economia de bytes e avisos de preservação de master ou fallback da GPU.

Use `--raw` ou `--normalize off` para conservar os bytes da entrada. Para referências com texto pequeno, selecione `--ref-resolution 1080p`. O padrão é 720p.

Nos campos da cena relativos a `hf/`, converta o caminho publicado para essa base. Para `stored_path=hf/assets/capa.webp`, use `assets/capa.webp` em `bg_src`. Preserve a extensão devolvida pela engine.

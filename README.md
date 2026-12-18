# `media8-engine-client`

Cliente CLI leve (**zero dependências externas**, Python 3.10+) e Skill de agente para controlar o servidor [`media8-engine`](http://192.168.18.18:8780/docs) via LAN — preparado para **1 vídeo ou lotes com 10+ projetos simultâneos**, prévia interativa no **HyperFrames Studio (`:3010`)** antes de renderizar e **Brand Kits vivos**.

---

## 1. Instalação Rápida (PC Cliente)

```bash
git clone git@github.com:Havenox/media8-engine-client.git
cd media8-engine-client

# Aponte para o servidor e (opcional) para a pasta que guarda suas pastas de projetos
python m8.py config --url http://192.168.18.18:8780 --projects-root ~/M8-Projetos --create-dirs
python m8.py check
```

> Não existe mais uma pasta única global para todos os brutos nem Brand Kit fixo obrigatório na instalação. Cada projeto tem sua própria pasta e identidade visual.

---

## 2. Estrutura Recomendada de Pasta por Projeto

```text
M8-Projetos/
├── cliente-x-corte-1/
│   ├── brutos/         # vídeos/áudios principais da gravação (ou direto na raiz do projeto)
│   ├── assets/         # logos, overlays, imagens, b-rolls próprios
│   ├── referencias/    # vídeos/prints de referência OU .txt com links (Instagram/YouTube/TikTok)
│   └── prontos/        # onde o final.mp4 aprovado é entregue automaticamente
└── podcast-ep12-corte-3/
    └── ...
```

Também é possível apontar qualquer pasta fora de `M8_PROJECTS_ROOT` ou passar URLs diretamente no prompt para o agente baixar no servidor (`m8.py ingest-url`).

---

## 3. Fluxo em 2 Macro-Fases (+ Lotes e Brand Kits Vivos)

1. **Macro-Fase 1 — Preparo + Prévia no Studio (para antes de renderizar):**
   - Sobe brutos/assets (`scan` + `upload-project`), aplica estilo/Brand Kit escolhido ou criado via `rea-analyze`, corta na onda, transcreve, gera B-rolls/recortes e compila as cenas.
   - Entrega o link **`http://192.168.18.18:3010/#project/<slug>`** para você assistir na hora, pedir ajustes ou editar cenas manualmente (marcando `"locked": true`).
2. **Feedback & Brand Kit Vivo:**
   - Ajustes pontuais viram registro no livro do projeto (`m8.py feedback`) e recompilam em segundos.
   - Preferências recorrentes ("a partir de agora quero legenda menor e sem zoom no gancho") promovem nova versão do Brand Kit (`m8.py brand-kit-evolve` / `feedback --scope brand_kit --promote-kit ...`), mantendo histórico versionado (`v1 → v2 → ...`).
3. **Macro-Fase 2 — Render GPU + QA Gate + Entrega:**
   - Após seu "pode renderizar" (ou imediatamente se você pedir *"faz tudo no automático sem parar"* no prompt inicial), o `ResourceScheduler` do servidor organiza a fila de IA e renderiza em lote sem estourar VRAM/RAM, valida via OCR GPU (`portao.png`) e entrega `final.mp4` em `<projeto>/prontos/`.

---

## 4. Principais Comandos CLI (`python m8.py`)

| Comando | Função |
|---|---|
| `config --url ... --projects-root ...` | Configura servidor, raiz de projetos e saída opcional (`--exports-root`). |
| `check` | Testa saúde do servidor, GPU, satélites e resumo do `ResourceScheduler`. |
| `scan [pasta]` | Descobre projetos, brutos, assets, arquivos/links de referência e `prontos/`. |
| `upload-project <slug> <pasta>` | Inicializa projeto e envia `brutos/`, `assets/` e `referencias/` via streaming SHA-256. |
| `ingest-url <url> --intent ...` | Baixa vídeo da internet direto no servidor sem deixar lixo no downloader. |
| `brand-kits [kit_id]` · `brand-kit-save` · `brand-kit-evolve` | Lista, cria e evolui Brand Kits vivos com versionamento e changelog. |
| `assets <list\|get\|download\|publish\|promote>` | Consulta, baixa, publica (`.zip`/pasta) ou promove arquivos de projetos HOT para a `Asset Library` central. |
| `overlay-profiles <list\|get\|resolve\|publish>` (`overlays`) | Descobre aliases (`popcine_ciclope`), combina e publica perfis complementares aditivos. |
| `voice-envelope <slug>` | Extrai ou consulta a curva RMS por quadro da narração (`voice-envelope.json`). |
| `voice <grupo> ...` | Modelos, perfis/clonagem, geração TTS (`Brand-Kit.voice`), efeitos `pedalboard`, Stories, dublagem zero-copy e capturas via `m8-voicebox`. |
| `feedback <slug>` | Registra/lista ajustes do projeto e promove regras para um Brand Kit. |
| `wave-cut` · `transcribe` · `slice-broll` · `cutout` · `rea-analyze` | Enfileiram e aguardam o resultado. Use `--batch <id>` ou `--no-wait` para receber o ticket imediatamente. |
| `compile <slug> --spec spec.json [--overlay-profile ...]` | Compila projeto para HyperFrames preservando cenas `"locked": true` e aplicando perfis de overlay. |
| `render <slug>` · `qa <slug>` | Aguardam o job e preservam os downloads de entrega e QA. |
| `projects [--tier all\|hot\|warm\|cold] [--sizes]` | Lista o catálogo sem tamanhos por padrão. |
| `scheduler` · `jobs` · `job <id>` · `batch-wait <id>` | Monitora fila GPU/RAM, status de jobs e aguarda lotes multi-projeto. |
| `storage` · `tier` · `hydrate-check` · `purge-total` | Em S3, WARM v2 preserva a árvore visível inteira, incluindo `inbox/`. A volta para HOT retém a geração de rollback. COLD v2 guarda a receita e, por padrão, os renders nos caminhos originais. `hydrate-check` confere originais esperados, sobretudo em COLD e no legado v1. |

## Perfis e QA visual

`ref-profiles` consulta a análise do REA por publicação ou SHA-256. `edit-presets` lista, publica e deriva métodos. `media8-preset-v1` é o edit-preset selecionado inicialmente pela biblioteca. `default-preset` troca essa seleção com uma justificativa administrativa.

`brand-kit-save` e `brand-kit-evolve` aceitam `identity_tokens` e `editorial_defaults`. `skills-list` e `skills-read ID@VERSÃO` consultam técnicas. `skills-install`, `skills-seed` e `default-preset` usam `M8_ADMIN_API_KEY`. O [seed atual](skill-packages/library-seed.json) publica as oito revisões editoriais 1.0.1. Em uma instalação vazia, execute primeiro `python m8.py skills-seed --manifest skill-packages/library-seed-1.0.0.json` para garantir as [versões de compatibilidade](skill-packages/library-seed-1.0.0.json), incluindo o runtime fixado pelo módulo Liquid Glass. Em seguida, execute `python m8.py skills-seed`.

`visual-qa PROJETO --capture` gera a folha e `visual-qa PROJETO --verdict @parecer.json` grava a decisão. Em `render PROJETO --visual-qa-mode autopilot`, o servidor verifica a aprovação visual antes do render final.

[Playbook do agente](.agents/skills/editar-video-m8/SKILL.md) · [Campos e exemplos](.agents/skills/editar-video-m8/references/spec-schema.md)

## Download de episódios em lote

Use o downloader pelo gateway. A posição de cada URL define o nome antes de abrir as transferências. O lote grava em `.part`, valida com `ffprobe` e só então publica o MP4. A retomada verifica os arquivos existentes. Preserve a lista e a pasta da execução original ao retomar.

```powershell
python m8.py download-batch --urls-file links.txt --out episodios --prefix ep-
python m8.py download-batch --urls-file links.json --out leves --resolution 720p --mode light
python m8.py download-batch --urls-file links.txt --out masters --resolution 4k --template "{index:02d}-{slug}.mp4"
```

O padrão é Full HD pelo lado menor e modo `fast`. Use `light` para reduzir tamanho e resolução, `edit` para entregar H.264/AAC com taxa de quadros constante e `source` para preservar a resolução da origem. O encode elegível roda no servidor com NVENC primeiro, usando CPU só após falha explícita. O cliente não recodifica o lote localmente.

O padrão é três transferências globais e até duas do Instagram. Em `429`, o cliente aguarda a indicação do servidor, aplica backoff e limita temporariamente a origem a uma transferência. O resumo aparece no terminal e a saída JSON guarda duração, fases, tamanhos, itens pendentes e encoders usados.

## Engenharia reversa de séries

- Quando o usuário fornecer vários vídeos da mesma série ou estilo, use `m8_rea_analyze_series` ou `python m8.py rea-series` para obter um único `ref-profile` consolidado. Para mais de 8 episódios, proponha e confirme antes de iniciar uma amostra estratificada de 6 a 10 episódios do início, meio e fim ou a série completa.
- Declare `rea_coverage: N/M` em todo dossiê, resumo ou entrega que use REA. Informe separadamente os episódios examinados por transcrição ou por quadros. Identifique análises parciais ou por amostra explicitamente.
- A primeira resposta contém o identificador do job e do lote. Acompanhe com `m8.py batch-wait <batch_id>`. Use `m8.py job-episodes <job_id>` para ver cada episódio. Use `m8.py cancel <job_id> --episode <episode_id>` para cancelar só um episódio, `m8.py cancel <job_id>` para cancelar a série ou `m8.py cancel-batch <batch_id>` para cancelar o lote. Use `rea-series --series-id <id> --resume` para retomar com reaproveitamento das evidências.

## Escopo do pedido e aprovação

Em workspaces e projetos da Media8, aplique as regras deste repositório e da skill `editar-video-m8` antes do modo automático da skill genérica `editor-video`.

1. **Investigar ou diagnosticar.** Trabalhe em leitura. Entregue o diagnóstico e aguarde a decisão do editor. Preserve a receita e o HTML, sem compilar ou renderizar.
2. **Editar, corrigir ou ajustar.** Atualize a receita, use `scene-compile` para recompilar, rode Visual QA e entregue o link do HyperFrames Studio com a revisão e o `composition_hash`. Pare até o editor se pronunciar. As edições passam pela receita e pelo compilador.
3. **Aprovar após revisão.** Quando o editor disser “aprovado, pode renderizar”, registre a nota do aval com `m8_project_approve` ou `m8.py approve <slug> --hash <hash-revisado> --note "Aval do editor"` e só então execute o render `delivery`. Reconheça alertas de QA explícitos com `--acknowledge-qa-warnings` apenas quando o editor os aceitar.
4. **Editar e renderizar no mesmo pedido.** Com autorização explícita do editor no prompt inicial, use `visual_qa_mode=autopilot`, `autopilot_authorized=true` e `authorization_note` registrando o aval. Conclua Visual QA para o hash atual antes de renderizar.

## SemVer e publicação

Use `PATCH` para correções, documentação e ajustes internos. Use `MINOR` para rotas ou funcionalidades retrocompatíveis. Use `MAJOR` para quebras de contrato. Publique a engine primeiro. O `min_server_version` do cliente deve ser menor ou igual ao `engine_version` que já responde em `GET http://localhost:8780/health` antes de publicar o cliente em `main`.

## Atualizar o cliente

Execute `python m8.py update` ou `.\update.ps1` na branch `main` com acesso à LAN e ao Git remoto. O atualizador verifica as versões mínimas dos dois lados antes de aplicar fast-forward. Pastas locais de trabalho não rastreadas (`projetos/`, `.production/`, `prontos/`, `entregas/`, `tmp/`) são ignoradas no `.gitignore` e não bloqueiam o auto-update — apenas arquivos rastreados modificados localmente, branch diferente de `main` ou colisão direta de caminho impedem a atualização.

Em `.env`, defina `M8_AUTO_UPDATE=off|notify|on` (o padrão passou a ser **`on`**). `off` exibe apenas a compatibilidade no `check`, `notify` avisa sobre versão disponível com cache de cinco minutos e `on` aplica a atualização compatível automaticamente ao executar `check`. O timeout do `git fetch` é `15s` no `check` e `30s` no `update` (configurável por `M8_UPDATE_TIMEOUT`), com fallback para `origin/main` já baixado localmente quando houver.

**Para agentes com sandbox (Codex, Claude Code, Cursor):** rode `python m8.py check`, `python m8.py update` e todos os comandos `m8.py` fora de sandbox sem rede (com acesso à LAN `192.168.18.18:8780` e ao Git remoto). Se `/health` falhar, `check` e `update` emitem `health_error` e `network_hint` indicando a saída do sandbox antes de concluir que o servidor está offline.

**Pare imediatamente** se o JSON de `check` ou `update` trouxer `reload_required: true` ou `reload_skills: true`. Antes de responder ao usuário, citar comandos ou executar qualquer outro comando, releia do disco cada arquivo em `reload_files`. Se a lista estiver ausente ou vazia, releia `AGENTS.md` e `.agents/skills/editar-video-m8/SKILL.md`. Se um caminho tiver sido removido pela atualização, confirme a ausência e descarte as instruções antigas. Na resposta, confirme em uma linha quais arquivos foram atualizados e relidos, mesmo quando o pedido for apenas uma pergunta ou diagnóstico.


## Alterações da versão 1.7.0

Exige engine `1.12.0` (Plano 025 — Onda 1). Adiciona suporte nativo na CLI à Biblioteca Central de Assets, Perfis de Overlay combináveis e Voice Envelope:

- `python m8.py assets list|get|download|publish|promote`: consulta e publica dados puros versionados (`.svg`, `.glb`, `.png`, `.woff2`, `rig.json`) com upload multipart `.zip` ou promoção direta de projetos HOT.
- `python m8.py overlay-profiles list|get|resolve|publish` (alias `overlays`): descoberta por aliases (ex.: `popcine_ciclope`), resolução/combinação e publicação.
- `python m8.py voice-envelope <slug>`: extração/leitura de `voice-envelope.json` (lip-sync RMS por quadro).
- `python m8.py compile <slug> --spec spec.json --overlay-profile popcine_ciclope [--brand-kit ...] [--edit-preset ...] [--refresh-profiles]`: injeta perfis e overrides sem editar o `spec.json` manualmente.
- Instruções atualizadas em `AGENTS.md`, `SKILL.md` e `spec-schema.md` para descoberta automática via auto-update (`reload_skills: true`).

## Alterações da versão 1.6.1

Mantém o requisito mínimo de engine `1.9.0`. Endurece o auto-update e a detecção de sandbox/rede:

- `M8_AUTO_UPDATE=on` passa a ser o padrão quando omitido (inclusive em `.env.example`).
- `.gitignore` passa a ignorar `projetos/`, `.production/`, `prontos/`, `entregas/` e `tmp/`.
- `m8_update.py` verifica apenas arquivos rastreados modificados e colisões diretas de caminho, evitando `blocked_dirty` por pastas locais de trabalho.
- Timeout do `git fetch` ampliado para `15s` no `check` e `30s` no `update` (configurável por `M8_UPDATE_TIMEOUT`), com fallback para `origin/main` já baixado localmente em falhas transitórias de rede.
- `check` e `update` passam a expor `health_error` e `network_hint` quando `/health` estiver inacessível, e `AGENTS.md` + `editar-video-m8` exigem execução fora de sandbox sem rede.


## Alterações da versão 1.6.0

Exige engine `1.9.0`. Adiciona o grupo `python m8.py voice ...` (`models`, `profiles`, `generate`, `effects`, `stories`, `dub`, `captures`) integrado ao satélite `m8-voicebox` (`7/7` satélites no `check`), mantendo `request_id` idempotente, polling transparente e `Ctrl+C` seguro (Plano 017), entrega automática na Portaria (`inbox` FLAC / `hf_assets` Opus) e resolução de `Brand-Kit.voice` com glossário fonético.

## Alterações da versão 1.5.0

A CLI exige engine 1.8.0. Comandos pesados enfileiram e aguardam o resultado, inclusive `visual-qa --capture` e os intents `rea_analyze` e `save_*` de `ingest-url`. Use `--no-wait`, `--batch <id>` ou o alias legado `--async` para obter só o ticket. `inspect` continua síncrono e `return` continua em streaming. Para reenviar uma submissão incerta, repita o pedido com o mesmo `--request-id`.

Ctrl+C encerra a espera local. O job continua no servidor e a CLI imprime como consultá-lo com `python m8.py job <id>` ou solicitar cancelamento com `python m8.py cancel <id>`.

## Alterações da versão 1.1.2

A versão exige engine `1.4.0` ou superior. O comando `tier` confirma a compatibilidade antes de enviar a transição. O help e as diretrizes adotam o contrato WARM v2 do Plano 014.

## Alterações da versão 1.1.1

`check` e `update` começam o JSON com `reload_required`, `action_required` e `reload_files`. O campo `reload_skills` continua disponível e `cli_changed` indica mudança em `m8.py`. A releitura inclui as diretrizes, skills e referências alteradas. Os alertas ficam em `stderr` e `stdout` contém apenas JSON. Se a atualização começar em uma versão anterior à 1.1.1, o processo em execução ainda pode devolver só `reload_skills`. Aplique a regra de releitura acima nesse caso.

## Caminhos de mídia no projeto

O comando `upload-project` consulta o preflight por SHA-256 antes de enviar cada arquivo. Quando a engine confirma reuso, a CLI aproveita o arquivo íntegro no mesmo projeto e papel, sem transmitir o corpo. Use o `stored_path` do recibo nas receitas e nas chamadas da engine. Recorte base, B-rolls e cutouts são publicados em `hf/assets/cut.mp4`, `hf/assets/stock/`, `hf/assets/cutouts/`, respectivamente. O preflight acusa colisões de destino com HTTP 409.

A Portaria pode armazenar vídeos pesados em H.264, vídeos transparentes em WebM e imagens em WebP. Na engine 1.6.1 com política de áudio por papel, envie trilhas e SFX para assets, onde são armazenados em Ogg Opus (.ogg). Envie fala e locução para inbox ou referências, onde PCM compatível vira FLAC (.flac) e formatos comprimidos passam intactos. Envie também as imagens de stock e as geradas por agentes, como Nano Banana, pelo fluxo de mídia do projeto. Use sempre o `stored_path` retornado pela engine na receita, inclusive após reuso por SHA-256. O recibo mostra `action`, tamanhos original e armazenado, economia de bytes e avisos de preservação de master ou fallback da GPU.

Use `--raw` ou `--normalize off` para conservar os bytes da entrada. Para referências com texto pequeno, selecione `--ref-resolution 1080p`. O padrão é 720p. Quando o operador autorizar reduzir a precisão de um master bruto marcado BT.709, use upload-project com --allow-sdr-master-transcode.

Nos campos da cena relativos a `hf/`, converta o caminho publicado para essa base. Para `stored_path=hf/assets/capa.webp`, use `assets/capa.webp` em `bg_src`. Preserve a extensão devolvida pela engine.

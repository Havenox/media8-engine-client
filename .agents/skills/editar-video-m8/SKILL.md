---
name: editar-video-m8
description: Orquestra a edição completa de vídeos no padrão Media8 (corte na onda NVENC, transcrição WhisperX + onda, engenharia reversa REA, curadoria por contact sheet, recorte 2.5D no bgremover, compilação GSAP Padrão Ouro v2, revisão no hf-studio e render + QA OCR GPU) via `python m8.py`. Use sempre que pedirem para editar vídeo, criar corte, compilar cenas, renderizar ou gerenciar Storage Tiering (HOT/WARM/COLD) no Media8.
---

# Editar Vídeo — Media8 Engine (`m8.py`)

Todo processamento roda no servidor `media8-engine` (`:8780`) com **GPU Lock único na RTX 5070**. Aqui no cliente use sempre `python m8.py`.

> Leia sob demanda apenas quando for montar o JSON ou checar regras:
> - Contrato do `project.spec.json`: [spec-schema.md](./references/spec-schema.md)
> - Regras Padrão Ouro v2 & Tiering: [padrao-ouro-v2.md](./references/padrao-ouro-v2.md)

## Pré-checagem
1. Rode `python m8.py config --show`. Se `configured: false`, peça URL, pasta de entrada, pasta de saída e Brand Kit via `ask_question` e grave com `python m8.py config ... --create-dirs`.
2. Rode `python m8.py check` e `python m8.py brand-kits` (confirmando GPU + 5 satélites ativos).

## Fluxo Padrão de Produção (7 Passos)

### 1. Projeto, Ingestão de Arquivos & Links Externos
- Crie o projeto em `HOT`: `python m8.py init <slug>`
- Envie brutos locais (`.MOV`/`.mp4`/fotos): `python m8.py upload <slug> "<arquivo_ou_pasta>" --target inbox`
- Se houver vídeo de referência local: `python m8.py upload <slug> "<ref.mp4>" --target references`
- Se o usuário colar um **link** (YouTube, Shorts, Instagram, TikTok, X, MP4 direto), use `ingest-url` com o `intent` exato (nunca deixa lixo em disco no servidor):
  - Só checar duração/formato antes: `python m8.py ingest-url "<url>" --intent inspect`
  - Trazer para o computador local sem salvar no servidor: `python m8.py ingest-url "<url>" --intent return --out "<destino.mp4>"`
  - Engenharia reversa (`rea-video` GPU) com limpeza automática: `python m8.py ingest-url "<url>" --intent rea_analyze --lang pt`
  - Salvar em projeto `HOT` (`inbox`, `references` ou `derived/brolls/` com `-g 12`): `--intent save_inbox|save_reference|save_asset --project <slug>`
  - *(Se retornar `AUTH_REQUIRED`, `COOKIE_EXPIRED` ou `CHALLENGE_REQUIRED`, pare imediatamente e informe o usuário — não faça loop.)*
- Meça áudio antes de cortar: `python m8.py noise-check <slug>`

### 2. Corte na Onda (`<0,25s`) & Transcrição na Onda
- Monte `edl_manual.json` com as faixas desejadas (`{"sources": {"MAIN": "inbox/<arquivo>"}, "ranges": [{"source": "MAIN", "start": 0.0, "end": 45.0}]}`).
- Rode o corte NVENC + detecção facial YuNet:
  `python m8.py wave-cut <slug> --edl edl_manual.json --grade natural`
- Transcreva com alinhamento automático na onda do áudio:
  `python m8.py transcribe <slug>`
- Liste palavras alinhadas e pontos de corte gastando mínimos tokens:
  `python m8.py words <slug> --table`

### 3. Referência (Opcional) & Curadoria Visual (`contact_sheet.jpg`)
- Se houver referência em `inbox/references/`:
  `python m8.py rea-analyze <slug> --ref "inbox/references/<ref.mp4>"`
- Indexe brutos/stock e baixe a folha visual:
  `python m8.py contact-sheet <slug>`
- **Auditoria visual obrigatória:** abra `.cache/<slug>/contact_sheet.jpg` com `read_file` e só use B-rolls que tenham coerência literal com a fala.

### 4. B-rolls Contínuos (`5–12s`) & Recortes 2.5D
- Fatie B-rolls contínuos (nunca loops curtos nem imagens paradas > 4s quando houver movimento):
  `python m8.py slice-broll <slug> --source "inbox/<arq>" --start <t0> --duration <5..12> --out "<nome>.mp4"`
- Recorte a pessoa para camadas 2.5D (`hook_25d`, `split_3_layer`, `cinema_25d`) preservando microfone e suporte:
  `python m8.py cutout <slug> --start <t0> --duration <dur> --out "<nome>.webm"`
  *(Se precisar ajustar algum objeto extra: `--prompts "person,microphone,microphone stand,chair"` ou `--points "0.5,0.4,+;0.1,0.5,-"`.)*

### 5. Montagem do `project.spec.json` & Compilação GSAP
- Consulte [spec-schema.md](./references/spec-schema.md) e [padrao-ouro-v2.md](./references/padrao-ouro-v2.md).
- Monte `.cache/<slug>/project.spec.json` (Brand Kit + `scenes` + `zooms` suaves + `auto_sfx: true` ou `sfx_events` + `hold_end_s` + `end_card`).
- Compile: `python m8.py compile <slug> --spec .cache/<slug>/project.spec.json`
- Se o retorno indicar violação HTTP 422 (ex.: zoom out, zoom em janela de split, split `< 5s`, ausência do narrador `> 4s`), corrija o spec antes de prosseguir.

### 6. Revisão Humana no `hf-studio` (Opcional)
- Informe ao usuário a `studio_url` retornada (`http://<host>:3010/#project/<slug>`).
- Se o usuário editar alguma cena manualmente no Studio, marque `"locked": true` nessa cena dentro do `project.spec.json` antes de recompilar (nunca passe `--overwrite-locked` sem autorização).

### 7. Render GPU, QA OCR (`portao.png`) & Entrega
- Rode o render e QA automático:
  `python m8.py render <slug> --quality delivery`
  *(Para prévia rápida antes do delivery, use `--quality draft`.)*
- **Auditoria visual obrigatória:** abra `.cache/<slug>/portao.png` com `read_file` e verifique:
  1. Textos inteiros dentro da caixa vermelha (`x 140..940, y 230..1530`);
  2. Legendas legíveis em 1 linha sem colidir com rosto/boca;
  3. Recorte limpo (microfone/mãos preservados, sem artefatos);
  4. `qa.passou == true` (`-14 LUFS ± 1,5`, `<= -1,0 dBTP`, `0` quadros pretos, `0` respiros `>= 0,25s`).
- Com tudo aprovado, informe ao usuário o caminho local salvo em `final_local` (dentro de `M8_OUTPUT_DIR`).

## Regras Críticas de Segurança
- **Nunca** apague arquivos de `M8_OUTPUT_DIR` nem os originais do usuário sem pedido explícito.
- **Nunca** automatize `python m8.py tier ... --to COLD` ou `python m8.py purge-total`: aguarde solicitação explícita do usuário.

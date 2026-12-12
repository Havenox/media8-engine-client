# Padrão Ouro v2 — Regras Editoriais & Storage Tiering

## As 10 Regras Obrigatórias
1. **Preservação de objetos sobrepostos (`cutout`):** manter microfone/suporte/xícara (`--prompts "person,microphone,microphone stand"`).
2. **Split 3 Camadas ("Eliana Mara"):** base `cut.mp4` em `zoom: 1.0`, B-roll apenas na metade superior (`940px`) e `.webm` alinhado `1:1` sobreposto (`mask-image` `48%..68%`). Sem backdrops artificiais.
3. **B-roll contínuo (`5–12s`):** vídeo contínuo rodando naturalmente (sem loops curtos, congelamentos ou cortes < `5s`).
4. **Presença do narrador:** telas gráficas sem narrador nunca ultrapassam `4.0s` (em `topic_card` / `cinema_25d` sem `cutout_src`).
5. **Coerência literal:** todo B-roll selecionado na `contact_sheet.jpg` precisa representar literalmente o trecho falado.
6. **Zooms:** proibido *zoom out* (`volta=true`); apenas *zoom in* suave (`>= 0.45s`, padrão `0.58s`), intervalo mínimo `>= 4.5s`, proibido dentro de janelas `split_3_layer` ou `sobre_a_pessoa: true`.
7. **Legendas:** 1 linha (`nowrap`), padrão `66px` em `y = 1280` (ajustado automaticamente se colidir com rosto), dentro da zona segura `x 140..940, y 230..1530`.
8. **Hook & Fim:** abertura com headline palavra-a-palavra e fim em câmera viva (com `hold_end_s` / `end_card` opcionais).
9. **Áudio & QA:** zero respiros `>= 0.25s`, zero quadros pretos `>= 0.1s`, `-14 LUFS ± 1,5`, pico real `<= -1,0 dBTP`, texto validado pelo OCR GPU (`portao.png`).
10. **Lock no Studio:** nunca sobrescrever cenas marcadas `"locked": true` editadas manualmente no `hf-studio` (`:3010`).

## Storage Tiering (`HOT / WARM / COLD / PURGE_TOTAL`)
- **`HOT` (SSD servidor):** tudo ativo (`inbox`, `derived`, `recipe`, `hf`, `renders`).
- **`WARM v2` (S3 RustFS `m8studio-warm`):** preserva a árvore visível inteira, incluindo `inbox/` e referências. Restaure pelo comando `python m8.py tier <slug> --to HOT`, que mantém a geração no NAS para rollback.
- **`COLD v2` (S3 RustFS `m8studio-cold`):** guarda `recipe/` e, por padrão, renders nos caminhos originais. Use `python m8.py hydrate-check <slug>` para conferir originais esperados em COLD ou em snapshots legados v1.
- **`PURGE_TOTAL`:** apaga 100% do projeto. **Nunca automatizar**; só executar mediante solicitação e confirmação explícita do usuário.

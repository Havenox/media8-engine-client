# Schema Compacto do `project.spec.json` (`scene-builder`)

## Estrutura Raiz
```json
{
  "title": "Corte 6 — Manifesto",
  "brand_kit": "consultorio-elegancia",
  "duration": 62.5,
  "auto_camera": false,
  "auto_sfx": true,
  "hold_end_s": 1.0,
  "end_card": {
    "enabled": true,
    "seconds": 1.8,
    "title": "Conheça a *Forma*",
    "subtitle": "Evolução clínica",
    "cta": "Saiba Mais",
    "logo_src": ""
  },
  "corrections": {"a forma": "a\u00a0Forma"},
  "captions": {
    "enabled": true,
    "style": "discreta",
    "max_words": 3,
    "max_chars": 22,
    "y": 1280,
    "hide_spans": [[22.8, 26.35]]
  },
  "zooms": [
    {"t": 7.7, "scale": 1.15, "duration": 0.58, "ease": "power2.inOut"}
  ],
  "sfx_events": [
    {"t": 3.38, "tipo": "erro", "nivel": "medio"}
  ],
  "scenes": []
}
```

> Use `python m8.py sfx-types` para consultar os 21 tipos de SFX disponíveis (`pop`, `whoosh`, `whoosh-grande`, `impacto`, `revelacao`, `erro`, `sucesso`, etc.) e os níveis suportados (`destaque`, `medio`, `discreto`, `baixo`, sinônimos `leve`/`suave`/`sutil` → `discreto`, ou número em dBFS como `-15`).

## Tipos de Cenas (`scenes[]`)

### 1. `hook_25d` (Abertura com recorte 2.5D + headline palavra a palavra)
```json
{
  "id": "s01_gancho",
  "type": "hook_25d",
  "start": 0.0,
  "end": 16.22,
  "split_duration_s": 6.5,
  "hide_captions": true,
  "broll_src": "assets/stock/mentoria.jpg",
  "cutout_src": "assets/cutouts/hook.webm",
  "headline": "EVOLUÇÃO CLÍNICA",
  "hook_lines": [
    {"words": [{"text": "Reconhecer", "at": 1.6}, {"text": "que você", "at": 2.4}]},
    {"words": [{"text": "está travado.", "at": 3.1, "gold": true}]}
  ],
  "hook_end_s": 4.95,
  "live_blocks": [
    {"at": 6.8, "until": 9.6, "small": "Mercado cada vez mais", "main": "COMPETITIVO"}
  ]
}
```

### 2. `split_3_layer` (Split 3 camadas padrão Eliana Mara)
```json
{
  "id": "s02_split",
  "type": "split_3_layer",
  "start": 16.22,
  "end": 26.35,
  "split_duration_s": 6.5,
  "broll_src": "assets/stock/broll_split.mp4",
  "cutout_src": "assets/cutouts/s2.webm",
  "headline": "EXTRAIR POTENCIAL",
  "split_pill": {
    "icon": "trending-up",
    "title": "Conduta clínica",
    "subtitle": "Protocolo validado",
    "at": 1.0,
    "until": 5.8
  },
  "live_blocks": [
    {"at": 7.0, "until": 10.0, "small": "Transformar conhecimento em", "accent_text": "conduta clínica"}
  ]
}
```

### 3. `live_blocks` (Blocos tipográficos sobre câmera viva)
```json
{
  "id": "s03_live",
  "type": "live_blocks",
  "start": 27.98,
  "end": 39.20,
  "hide_captions": true,
  "blocks": [
    {"at": 0.2, "until": 4.2, "small": "Parar de buscar", "main": "O PRÓXIMO", "accent_text": "procedimento"},
    {"at": 4.45, "until": 10.9, "small": "E pensar qual profissional", "accent_text": "quero me tornar."}
  ]
}
```

### 4. `bw_quote` (Ênfase P&B + diagrama SVG + punch)
```json
{
  "id": "s04_bw",
  "type": "bw_quote",
  "start": 39.20,
  "end": 50.0,
  "hide_captions": true,
  "bw_start_s": 0.3,
  "bw_end_s": 10.4,
  "cycle_nodes": [
    {"text": "Nova", "ital": "queixa", "at": 0.4},
    {"text": "Sem oferta", "at": 1.8},
    {"text": "Vai para outro profissional", "at": 4.1}
  ],
  "punch": {"top": "Não vai deixar", "highlight": "barato.", "at": 7.5}
}
```

### 5. `inline_tag` (Selo discreto no topo sobre câmera viva)
```json
{
  "id": "s05_cta",
  "type": "inline_tag",
  "start": 50.0,
  "end": 62.5,
  "icon": "arrow-up-right",
  "label": "Fazer diferente",
  "label_ital": "· Entregar resultado",
  "pill": true,
  "at": 0.6
}
```

### 6. `cinema_25d` e `custom_html`
- `cinema_25d`: `bg_src`, `cutout_src`, `headline`, `headline_ital`.
- `custom_html`: preserva HTML manual em `hf/compositions/cenas/<id>.html` (ou grava `html` quando `locked: false`). **Importante:** não duplique `<video src="assets/cut.mp4">` dentro de sub-composições `custom_html` (o vídeo principal já está na camada `#cam` do `index.html`; duplicar força extração/decodificação redundante de frames no render).
- Qualquer cena com `"locked": true` permanece intacta em recompilações subsequentes.

## Blocos do Plano 008

### `edit_preset`, marca e overrides

Inclua no spec o ref exato do preset e, se o projeto tiver identidade de cliente, a publicação do kit. A seleção implícita de kit pertence à compatibilidade de receitas legadas.

```json
{
  "edit_preset": "media8-preset-v1@1.0.0",
  "brand_kit": "marca-exemplo@1.2.0",
  "overrides": {"caption": {"size_px": 58}},
  "override_reason": "Tamanho de legenda solicitado para esta versão"
}
```

Substitua as versões de exemplo pelas publicadas em `edit-presets` e `brand-kits`. Ao omitir `brand_kit` num projeto novo, mantenha só a identidade que veio do preset. Use `refresh_profiles: true` para pedir atualização explícita das seleções.

### `ref_profile` e evidências

O identificador vem do resultado de REA/ingestão. Exemplo de forma retornada com os campos relevantes:

```json
{"ref_profile": "ref-exemplo", "revision": 2}
```

Leia com `python m8.py ref-profiles ref-exemplo --revision 2 --breakdown`. A ingestão/REA associada ao projeto grava evidências em `recipe/references.json`. Para publicar uma derivação, use `reference_revisions` no documento do preset:

```json
{"id":"preset-ritmico","version":"1.0.0","reference_revisions":["ref-exemplo@1.0.0#r2"]}
```

O exemplo é um patch para derivar de um preset existente. `ref_profile` identifica o resultado do REA e não é uma camada de parâmetros do spec.

### `skills` e `motion_modules`

`skills` no spec tem itens com `ref` e `inputs`. No preset, o campo equivalente é `skill_refs`. Use versões exatas. `motion_modules` no preset anuncia módulos e usa semver completo. As instâncias efetivas vão em `motion_instances` no spec, com `scene: "main"` ou uma cena existente.

```json
{
  "skills": [{"ref": "beat-sync-editing@1.0.1", "inputs": {}}],
  "motion_instances": [{
    "id": "pulso-entrada", "module": "beat-zoom-pulse@v1", "scene": "main",
    "track": 51, "layer": 12, "at": "beat:4", "duration": "2_beats",
    "area": [0.15, 0.25, 0.7, 0.45],
    "props": {"scale_from": 1, "scale_peak": 1.08, "scale_to": 1,
              "origin": [0.5, 0.5], "ease": "sine.inOut"}
  }]
}
```

| Módulo na instância | `props` obrigatórias |
| --- | --- |
| `split-3layer@v2` | `base`, `top`, `foreground` como IDs em `assets`, `height_ratio`, `feather` crescente |
| `text-behind-subject@v1` | `text`, `mask_asset` (ID com alfa), `font_token`, `depth_px` |
| `beat-zoom-pulse@v1` | `scale_from`, `scale_peak`, `scale_to`, `origin`, `ease`. Usa `hf/assets/cut.mp4`. |
| `kinetic-headline@v1` | `tokens`, `font_token`, `max_lines` |
| `liquid-glass-card@1.0.0` | `variant`, `title`, `subtitle`, `radius_px`, `refraction_strength`, `tint_token`, `safe_contrast: true`. Opcional `luminance` entre 0 e 1. |
| `character-presenter-25d@1.0.0` | `character_asset` (ex.: `"character"` via `library:` ou `assets/...`), `rig_asset` opcional, `envelope_asset` (`"assets/gerado/voice-envelope.json"`), `wand_length_px` (`240`), `wand_fixed_length: true`, `wand_direction_only: true`, `hide_on_final_card: true`, `events`. |

### `overlay_profiles` e `Asset Library` (`1.12.0+`)

```json
{
  "edit_preset": "2-5d-isometric-vector-animation@1.0.0",
  "overlay_profiles": ["popcine_ciclope"],
  "narration_source": "inbox/voz.flac",
  "assets": {
    "character": "library:ciclope-professor@1.0.0"
  },
  "refresh_profiles": false
}
```

Use `python m8.py overlay-profiles resolve popcine_ciclope` para inspecionar as chaves e `motion_defaults` injetadas pelo perfil antes de compilar. Os hashes resolvidos ficam congelados no sidecar aditivo `recipe/library-lock.json`.

Use `assets: {"recorte":"assets/cutouts/gancho.webm"}` para mapear IDs a arquivos em `hf/assets`. Fontes de módulo são `font`, `fallback_font` ou `quote_font` da identidade efetiva. `area` é `[x,y,largura,altura]` normalizada. Escolha IDs únicos e evite sobreposição de áreas na mesma camada/trilha. O preset listaria o pulso como `"motion_modules":["beat-zoom-pulse@1.0.0"]`.

### Eventos da mídia alvo

`recipe/events-rN.json` é uma saída. O spec aceita `event_source` relativo à raiz do projeto. Com batidas já medidas, use `target_events` validado pelo SHA-256 dessa mídia:

```json
{
  "event_source": "hf/assets/cut.mp4",
  "target_events": {
    "source_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "duration": 6,
    "events": {"beat": [0, 0.5, 1, 1.5, 2, 2.5, 3]}
  }
}
```

Use o hash real. As listas contêm segundos ordenados sem duplicatas. `at` aceita segundos, `word:exemplo#2` ou `beat:4`, com índices a partir de 1. Para um compasso, converta `bar:n` ao `beat:n` que começa o compasso ou a segundos. O parser atual aceita `beat`, `onset`, `turn` e `energy_peak` para eventos musicais. Para duração de uma batida use `"1_beats"`, a grafia aceita pelo parser. Para duas use `"2_beats"`. Para meia batida, calcule segundos com a metade da diferença entre as batidas adjacentes. Registre um evento só quando ele existir na faixa alvo.

### Parecer de QA visual

```json
{
  "revision": 3,
  "artifact_id": "id-exato-retornado",
  "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "outcome": "approved",
  "severity": "info",
  "origin": "agent",
  "confidence": 0.95,
  "note": "Máscara íntegra e texto legível nos frames inspecionados."
}
```

Copie `revision`, `artifact_id` (campo `id` do artefato) e hash do artefato real. Os resultados possíveis são `approved`, `rejected` e `inconclusive`. Um ajuste automático deve indicar uma cena desbloqueada e respeitar os campos aceitos pelo checkpoint. Registre o problema no parecer se o ajuste exigir edição manual.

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

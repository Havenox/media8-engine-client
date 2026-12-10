# Integração Media8 · Liquid Glass

## Módulo integrado ou HTML próprio

- Leia `apple-liquid-glass@1.0.1` no catálogo. Ao usar `liquid-glass-card@1.0.0`, deixe a engine montar o pacote runtime `1.0.0`. As referências à versão são fixadas no compilador e o mount rejeita duas versões do mesmo ID.
- Para HTML próprio, declare `{"skills":[{"ref":"apple-liquid-glass@1.0.1","inputs":{}}]}` e importe o arquivo local do runtime a partir de `assets/skills/apple-liquid-glass/1.0.1/liquid-glass.js`.
- O [demo](examples/demo/index.html) ilustra a importação offline e o seek do HyperFrames.

## Instância de referência

```json
{
  "id": "credencial-vidro", "scene": "main",
  "module": "liquid-glass-card@1.0.0", "track": 50, "layer": 10,
  "at": 1.5, "duration": 3, "area": [0.15, 0.64, 0.7, 0.14],
  "props": {"variant":"lower_third", "title":"Nome da pessoa",
    "subtitle":"Função", "radius_px":26, "refraction_strength":14,
    "tint_token":"accent", "safe_contrast":true, "luminance":0.35}
}
```

1. Inclua o objeto em `motion_instances`. `tint_token` deve apontar para `accent`, `paper`, `ink` ou `caption` na identidade efetiva.
2. `radius_px` controla a aparência da borda do card. `refraction_strength` é a escala do displacement SVG. Use zero como comparação na revisão.
3. O runtime puro aceita `refract` (booleano) e `luminance`. Ele devolve `seek(seconds, luminance)` e `dispose()`. O módulo integrado aplica raio e escala de refração ao DOM após a inicialização.

## Revisão

- Defina a caixa com dimensões conhecidas antes de criar o mapa das bordas. Dê um ID exclusivo a cada root no HTML próprio.
- Inspecione a composição em seek fora de ordem. Registre o parecer com revisão e SHA-256.
- Preserve cenas `locked` e faça o render pelo gpu-lock do Media8. A placa é `dom-2d` e o perfil efetivo considera as demais skills.

[Óptica e inspeção](references/optica.md)

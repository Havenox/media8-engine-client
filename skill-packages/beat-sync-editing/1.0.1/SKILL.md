---
name: beat-sync-editing
description: Sincronize cortes e pulsos de zoom ao áudio alvo do Media8. Use para clipes musicais, transições entre fala e trilha e acentos ritmados verificáveis.
---

# Edição sincronizada à batida

## Quando ativar

- Use quando a trilha precisa estruturar entradas, cortes ou mudanças de escala.
- Para fala, priorize palavras e respirações. Use a batida na virada para o trecho musical.
- Use subdivisões curtas para um acento isolado e compassos para mudanças de bloco.

## Procedimento

1. Selecione o áudio presente no vídeo final em `event_source`, ou use `hf/assets/cut.mp4`.
2. Verifique cobertura das batidas e localize o primeiro ataque de cada compasso da faixa alvo. Se inserir `target_events`, associe ao SHA-256 dessa mídia.
3. Monte a skill em `skills` com `{"ref":"beat-sync-editing@1.0.1","inputs":{}}`. Use `skill_refs` quando a técnica pertence ao preset.
4. Use `beat:*` para acento e `word:*` para fala. Os índices são de base 1. Para a intenção `bar:*`, use o `beat:n` do primeiro ataque do compasso ou segundos.
5. Use `beat-zoom-pulse@v1` para um zoom que sai de `scale_from`, chega a `scale_peak` e estabiliza em `scale_to`.
6. Inspecione a virada fala/música e confira as batidas em volta de cada corte importante. Ajuste intensidade e tempo de leitura.

## Subdivisões

- `half_beat` é uma decisão editorial. Calcule uma duração numérica igual à metade do intervalo entre batidas adjacentes.
- `1_beat` também é um rótulo editorial. A sintaxe do spec para esta duração é `"1_beats"`.
- `"2_beats"` mantém um pulso por dois intervalos. Use quando a palavra, gesto ou enquadramento precisar de mais tempo para chegar ao repouso.

Mantenha os assets offline e deixe a timeline do HyperFrames dirigir seek. O perfil é `dom-2d`. Preserve cenas `locked` e não sobreponha efeitos que disputem leitura.

[Bridge Media8](m8-bridge.md) · [Princípios de ritmo](references/animation-principles.md)

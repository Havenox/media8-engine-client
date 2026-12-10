# Integração Media8 · Direção de arte em motion

## Montagem

1. Leia o manifesto e o manual da publicação pelo catálogo de skills.
2. No spec, use `{ "skills": [{"ref": "motion-art-direction@1.0.1", "inputs": {}}] }`.
3. Se a técnica pertencer ao preset, publique uma versão derivada com o item em `skill_refs`.
4. Leia o exemplo [demo](examples/demo/index.html) para o padrão de chamada do runtime.
5. O compilador copia o runtime para `hf/assets/skills/motion-art-direction/1.0.1/`.

O `scene.js` ilustra deslocamento/opacidade. As regras de identidade são resolvidas pelo preset, Brand-Kit e overrides.

## Composição e compatibilidade

- Consulte a identidade efetiva do `Brand-Kit`, se selecionado, e preserve seus tokens.
- Extraia duas ou três regras observáveis do `ref-profile` e registre em `editorial_notes`.
- Defina uma família de curvas e uma escala de intensidade para entrada, ênfase e saída.
- Use a área normalizada e o track para preservar rosto, legendas e leitura dos grafismos.
- Quando usar um Motion Module, declare `motion_instances` com ID, cena, track, camada, duração, área e props.
- Use `area` normalizada dentro do viewport. Valide o layout na zona segura do formato de destino.
- Mantenha a composição offline. Use mídia, fontes, bibliotecas e imagens locais.
- Forneça à cena o tempo do HyperFrames em segundos. Faça seek reversível e mantenha o frame independente da ordem de captura.
- Preserve cenas `locked` e deixe o scheduler aplicar o gpu-lock. Perfil declarado `dom-2d`.

## Evidência visual

- Compare frames de abertura, conteúdo e fechamento lado a lado.
- Verifique contraste, padding, atenção dominante e colisões com identidades já fixadas.
- Registre o parecer visual da revisão após avaliar os frames, com o hash do artefato.
- Se a mudança exigir outra cena, recompile apenas o que está desbloqueado e recapture.

## Leitura sob demanda

- [motion-art-direction.md](references/motion-art-direction.md)

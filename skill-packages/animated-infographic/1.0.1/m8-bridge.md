# Integração Media8 · Infográfico animado

## Montagem

1. Leia o manifesto e o manual da publicação pelo catálogo de skills.
2. No spec, use `{ "skills": [{"ref": "animated-infographic@1.0.1", "inputs": {}}] }`.
3. Se a técnica pertencer ao preset, publique uma versão derivada com o item em `skill_refs`.
4. Leia o exemplo [demo](examples/demo/index.html) para o padrão de chamada do runtime.
5. O compilador copia o runtime para `hf/assets/skills/animated-infographic/1.0.1/`.

O `scene.js` do pacote é um exemplo de entrada por translação vertical e opacidade. O desenho do gráfico pertence à cena.

## Composição e compatibilidade

- Anote números, fontes e unidades antes de animar. Mantenha a escala consistente.
- Encadeie categoria, valor e conclusão em três batidas visuais, com tempo de leitura.
- Em gráfico de composição, revele o total antes de destacar a fração.
- Use `kinetic-headline@v1` para o enunciado curto e cena `custom_html` para a geometria.
- Quando usar um Motion Module, declare `motion_instances` com ID, cena, track, camada, duração, área e props.
- Use `area` normalizada dentro do viewport. Valide o layout na zona segura do formato de destino.
- Mantenha a composição offline. Use mídia, fontes, bibliotecas e imagens locais.
- Forneça à cena o tempo do HyperFrames em segundos. Faça seek reversível e mantenha o frame independente da ordem de captura.
- Preserve cenas `locked` e deixe o scheduler aplicar o gpu-lock. Perfil declarado `dom-2d`.

## Evidência visual

- Revise um frame imediatamente antes da revelação, outro no pico e um no hold.
- Confirme rótulos e unidade no tamanho final e evite que a escala varie durante a comparação.
- Registre o parecer visual da revisão após avaliar os frames, com o hash do artefato.
- Se a mudança exigir outra cena, recompile apenas o que está desbloqueado e recapture.

## Leitura sob demanda

- [animated-infographic.md](references/animated-infographic.md)

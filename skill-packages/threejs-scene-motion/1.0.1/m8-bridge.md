# Integração Media8 · Cena Three.js

## Montagem

1. Leia o manifesto e o manual da publicação pelo catálogo de skills.
2. No spec, use `{ "skills": [{"ref": "threejs-scene-motion@1.0.1", "inputs": {}}] }`.
3. Se a técnica pertencer ao preset, publique uma versão derivada com o item em `skill_refs`.
4. Leia o exemplo [demo](examples/demo/index.html) para o padrão de chamada do runtime.
5. O compilador copia o runtime para `hf/assets/skills/threejs-scene-motion/1.0.1/`.

O demo usa uma geometria, material PBR e luz ambiente/direcional. A câmera e a rotação derivam de tempo absoluto.

## Composição e compatibilidade

- Monte a skill com `threejs-scene-motion@1.0.1` e use cena `custom_html` com arquivos locais.
- O exemplo importa `scene.js`, que carrega `three.module.js` e o core local r186. Use caminhos relativos ao HTML servido.
- Use `createScene(canvas)` e chame `seek(t)` com segundos da timeline. Descarte geometria, material e renderer ao desmontar.
- Limite resolução interna, geometrias densas, texturas, luzes dinâmicas e passagens. Reutilize buffers e evite alocar a cada seek.
- Quando usar um Motion Module, declare `motion_instances` com ID, cena, track, camada, duração, área e props.
- Use `area` normalizada dentro do viewport. Valide o layout na zona segura do formato de destino.
- Mantenha a composição offline. Use mídia, fontes, bibliotecas e imagens locais.
- Forneça à cena o tempo do HyperFrames em segundos. Faça seek reversível e mantenha o frame independente da ordem de captura.
- Preserve cenas `locked` e deixe o scheduler aplicar o gpu-lock. Perfil declarado `webgl-heavy`.

## Evidência visual

- Teste seek fora de ordem e inspecione brilho e aliasing no frame real.
- Use o renderer Windows via fila. A skill sinaliza `webgl-heavy` e a engine concede um render exclusivo.
- Registre o parecer visual da revisão após avaliar os frames, com o hash do artefato.
- Se a mudança exigir outra cena, recompile apenas o que está desbloqueado e recapture.

## Leitura sob demanda

- [threejs-fundamentals.md](references/threejs-fundamentals.md)
- [threejs-geometry.md](references/threejs-geometry.md)
- [threejs-lighting.md](references/threejs-lighting.md)
- [threejs-materials.md](references/threejs-materials.md)
- [threejs-shaders.md](references/threejs-shaders.md)
- [three-license.md](references/three-license.md)

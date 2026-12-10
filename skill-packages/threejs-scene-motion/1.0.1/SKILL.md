---
name: threejs-scene-motion
description: Monte uma cena WebGL limitada e determinística quando o briefing exige profundidade, câmera ou iluminação 3D.
---

# Cena Three.js

## Quando ativar

- Use para objeto giratório, desmonte 3D ou movimento de câmera que revela geometria.
- Escolha um plano 2D quando a mesma mensagem funcionar com camadas planas.
- Isole WebGL em um trecho concreto e componha texto legível com DOM quando possível.

## Roteiro de edição

1. Monte a skill com `threejs-scene-motion@1.0.1` e use cena `custom_html` com arquivos locais.
2. O exemplo importa `scene.js`, que carrega `three.module.js` e o core local r186. Use caminhos relativos ao HTML servido.
3. Use `createScene(canvas)` e chame `seek(t)` com segundos da timeline. Descarte geometria, material e renderer ao desmontar.
4. Limite resolução interna, geometrias densas, texturas, luzes dinâmicas e passagens. Reutilize buffers e evite alocar a cada seek.
5. Capture a composição e registre parecer associado à revisão e ao hash do artefato.

## Receita e render

- No projeto, declare `{ "skills": [{"ref": "threejs-scene-motion@1.0.1", "inputs": {}}] }`. No preset, use o mesmo item em `skill_refs`.
- Fixe a versão no projeto. O perfil do pacote é `webgl-heavy`. O perfil efetivo acompanha o maior custo das skills montadas.
- Preserve cenas `locked`. Planeje a zona segura da entrega final, incluindo rosto e legendas.
- Use apenas assets locais e tempo absoluto da timeline. Valide replay e seek.

## Conferência

- Teste seek fora de ordem e inspecione brilho e aliasing no frame real.
- Use o renderer Windows via fila. A skill sinaliza `webgl-heavy` e a engine concede um render exclusivo.
- Verifique os parâmetros de integração em [m8-bridge.md](m8-bridge.md).

## Referências

- [threejs-fundamentals.md](references/threejs-fundamentals.md)
- [threejs-geometry.md](references/threejs-geometry.md)
- [threejs-lighting.md](references/threejs-lighting.md)
- [threejs-materials.md](references/threejs-materials.md)
- [threejs-shaders.md](references/threejs-shaders.md)
- [three-license.md](references/three-license.md)

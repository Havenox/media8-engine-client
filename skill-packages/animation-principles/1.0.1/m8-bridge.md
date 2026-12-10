# Integração Media8 · Princípios de animação

## Montagem

1. Leia o manifesto e o manual da publicação pelo catálogo de skills.
2. No spec, use `{ "skills": [{"ref": "animation-principles@1.0.1", "inputs": {}}] }`.
3. Se a técnica pertencer ao preset, publique uma versão derivada com o item em `skill_refs`.
4. Leia o exemplo [demo](examples/demo/index.html) para o padrão de chamada do runtime.
5. O compilador copia o runtime para `hf/assets/skills/animation-principles/1.0.1/`.

O demonstrador `scene.js` expõe `seek(node,t)`, com uma entrada de até 0,5 s; animação editorial maior deve viver na cena.

## Composição e compatibilidade

- Defina a pose inicial e a final antes de escolher a curva.
- Ancore a entrada a `word:termo#2` ou a segundos da timeline quando o movimento depender de fala.
- Use `kinetic-headline@v1` para a revelação por tokens e ajuste `max_lines` conforme o espaço.
- Deixe tempo de repouso e reduza deslocamento de legendas ou elementos que o leitor precisa acompanhar.
- Quando usar um Motion Module, declare `motion_instances` com ID, cena, track, camada, duração, área e props.
- Use `area` normalizada dentro do viewport. Valide o layout na zona segura do formato de destino.
- Mantenha a composição offline. Use mídia, fontes, bibliotecas e imagens locais.
- Forneça à cena o tempo do HyperFrames em segundos. Faça seek reversível e mantenha o frame independente da ordem de captura.
- Preserve cenas `locked` e deixe o scheduler aplicar o gpu-lock. Perfil declarado `dom-2d`.

## Evidência visual

- Compare o frame de repouso com a pose pretendida.
- Faça seek início → fim → meio → início para verificar estado repetível e opacidade.
- Registre o parecer visual da revisão após avaliar os frames, com o hash do artefato.
- Se a mudança exigir outra cena, recompile apenas o que está desbloqueado e recapture.

## Leitura sob demanda

- [animation-principles.md](references/animation-principles.md)

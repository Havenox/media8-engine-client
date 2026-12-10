# Integração Media8 · B-roll com motion

## Montagem

1. Leia o manifesto e o manual da publicação pelo catálogo de skills.
2. No spec, use `{ "skills": [{"ref": "motion-broll@1.0.1", "inputs": {}}] }`.
3. Se a técnica pertencer ao preset, publique uma versão derivada com o item em `skill_refs`.
4. Leia o exemplo [demo](examples/demo/index.html) para o padrão de chamada do runtime.
5. O compilador copia o runtime para `hf/assets/skills/motion-broll/1.0.1/`.

O `scene.js` é a amostra de entrada com opacidade e deslocamento. O B-roll usa mídia do projeto.

## Composição e compatibilidade

- Abra a folha de contato com `contact-sheet` antes de escolher a tomada.
- Use `slice-broll` para um trecho contínuo e mapeie o arquivo com `assets` se um módulo precisar dele.
- Para composição com recorte alfa, valide a máscara e combine as três camadas com `split-3layer@v2`.
- Sincronize a entrada à palavra relevante e mantenha o plano até o fim da ideia ou gesto.
- Quando usar um Motion Module, declare `motion_instances` com ID, cena, track, camada, duração, área e props.
- Use `area` normalizada dentro do viewport. Valide o layout na zona segura do formato de destino.
- Mantenha a composição offline. Use mídia, fontes, bibliotecas e imagens locais.
- Forneça à cena o tempo do HyperFrames em segundos. Faça seek reversível e mantenha o frame independente da ordem de captura.
- Preserve cenas `locked` e deixe o scheduler aplicar o gpu-lock. Perfil declarado `dom-2d`.

## Evidência visual

- Compare frame inicial, intermediário e final para preservar enquadramento e continuidade.
- Confirme que o B-roll e a legenda reforçam a mesma informação, com o áudio principal inteligível.
- Registre o parecer visual da revisão após avaliar os frames, com o hash do artefato.
- Se a mudança exigir outra cena, recompile apenas o que está desbloqueado e recapture.

## Leitura sob demanda

- [motion-broll.md](references/motion-broll.md)

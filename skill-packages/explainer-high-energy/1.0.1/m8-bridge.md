# Integração Media8 · Explicativo de alta energia

## Montagem

1. Leia o manifesto e o manual da publicação pelo catálogo de skills.
2. No spec, use `{ "skills": [{"ref": "explainer-high-energy@1.0.1", "inputs": {}}] }`.
3. Se a técnica pertencer ao preset, publique uma versão derivada com o item em `skill_refs`.
4. Leia o exemplo [demo](examples/demo/index.html) para o padrão de chamada do runtime.
5. O compilador copia o runtime para `hf/assets/skills/explainer-high-energy/1.0.1/`.

O `scene.js` demonstra uma entrada 2D. A estrutura de gancho, prova e CTA é definida no spec.

## Composição e compatibilidade

- Mapeie gancho, proposta, evidência e ação em intervalos da transcrição.
- Marque a primeira palavra que muda o argumento com `word:...` e coloque um acento dominante.
- Combine `kinetic-headline@v1` com B-roll pontual. Faça as transições nos limites reais das ideias.
- Conserve fala inteligível e avalie a duração dos cortes pelo tempo de leitura de cada plano.
- Quando usar um Motion Module, declare `motion_instances` com ID, cena, track, camada, duração, área e props.
- Use `area` normalizada dentro do viewport. Valide o layout na zona segura do formato de destino.
- Mantenha a composição offline. Use mídia, fontes, bibliotecas e imagens locais.
- Forneça à cena o tempo do HyperFrames em segundos. Faça seek reversível e mantenha o frame independente da ordem de captura.
- Preserve cenas `locked` e deixe o scheduler aplicar o gpu-lock. Perfil declarado `dom-2d`.

## Evidência visual

- Leia o vídeo sem áudio e ouça apenas a fala em passagens separadas.
- Confira se as mudanças de plano reforçam as frases-chave e se o CTA termina em hold legível.
- Registre o parecer visual da revisão após avaliar os frames, com o hash do artefato.
- Se a mudança exigir outra cena, recompile apenas o que está desbloqueado e recapture.

## Leitura sob demanda

- [explainer-high-energy.md](references/explainer-high-energy.md)

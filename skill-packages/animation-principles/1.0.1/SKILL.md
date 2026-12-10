---
name: animation-principles
description: Dê intenção a entradas, ênfases e assentamentos de elementos 2D usando hierarquia e timing editorial.
---

# Princípios de animação

## Quando ativar

- Aplique quando texto ou forma precisa guiar o olhar entre dois pontos.
- Use acento curto em uma palavra importante, com uma pausa para leitura.
- Reserve elasticidade e overshoot para movimentos em que o repouso final seja claro.

## Roteiro de edição

1. Defina a pose inicial e a final antes de escolher a curva.
2. Ancore a entrada a `word:termo#2` ou a segundos da timeline quando o movimento depender de fala.
3. Use `kinetic-headline@v1` para a revelação por tokens e ajuste `max_lines` conforme o espaço.
4. Deixe tempo de repouso e reduza deslocamento de legendas ou elementos que o leitor precisa acompanhar.
5. Capture a composição e registre parecer associado à revisão e ao hash do artefato.

## Receita e render

- No projeto, declare `{ "skills": [{"ref": "animation-principles@1.0.1", "inputs": {}}] }`. No preset, use o mesmo item em `skill_refs`.
- Fixe a versão no projeto. O perfil do pacote é `dom-2d`. O perfil efetivo acompanha o maior custo das skills montadas.
- Preserve cenas `locked`. Planeje a zona segura da entrega final, incluindo rosto e legendas.
- Use apenas assets locais e tempo absoluto da timeline. Valide replay e seek.

## Conferência

- Compare o frame de repouso com a pose pretendida.
- Faça seek início → fim → meio → início para verificar estado repetível e opacidade.
- Verifique os parâmetros de integração em [m8-bridge.md](m8-bridge.md).

## Referências

- [animation-principles.md](references/animation-principles.md)

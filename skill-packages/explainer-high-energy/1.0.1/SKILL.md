---
name: explainer-high-energy
description: Organize falas promocionais ou explicativas em blocos rápidos que ainda preservem a compreensão.
---

# Explicativo de alta energia

## Quando ativar

- Escolha quando um gancho seguido de avanço visual favorece a explicação.
- Use prova visual enquanto a fala menciona o objeto, produto ou resultado.
- Mantenha o quadro estável em números, condições e chamadas para ação que exigem leitura.

## Roteiro de edição

1. Mapeie gancho, proposta, evidência e ação em intervalos da transcrição.
2. Marque a primeira palavra que muda o argumento com `word:...` e coloque um acento dominante.
3. Combine `kinetic-headline@v1` com B-roll pontual. Faça as transições nos limites reais das ideias.
4. Conserve fala inteligível e avalie a duração dos cortes pelo tempo de leitura de cada plano.
5. Capture a composição e registre parecer associado à revisão e ao hash do artefato.

## Receita e render

- No projeto, declare `{ "skills": [{"ref": "explainer-high-energy@1.0.1", "inputs": {}}] }`. No preset, use o mesmo item em `skill_refs`.
- Fixe a versão no projeto. O perfil do pacote é `dom-2d`. O perfil efetivo acompanha o maior custo das skills montadas.
- Preserve cenas `locked`. Planeje a zona segura da entrega final, incluindo rosto e legendas.
- Use apenas assets locais e tempo absoluto da timeline. Valide replay e seek.

## Conferência

- Leia o vídeo sem áudio e ouça apenas a fala em passagens separadas.
- Confira se as mudanças de plano reforçam as frases-chave e se o CTA termina em hold legível.
- Verifique os parâmetros de integração em [m8-bridge.md](m8-bridge.md).

## Referências

- [explainer-high-energy.md](references/explainer-high-energy.md)

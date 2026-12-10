---
name: motion-art-direction
description: Mantenha identidade visual e linguagem de movimento coerentes entre cenas.
---

# Direção de arte em motion

## Quando ativar

- Use quando uma marca define restrições de fundo, tipografia, contraste e hierarquia.
- Use quando uma referência apresenta um padrão de movimento que precisa ser traduzido para outra peça.
- Trate intenção, composição e movimento como decisões revisáveis no preset.

## Roteiro de edição

1. Consulte a identidade efetiva do `Brand-Kit`, se selecionado, e preserve seus tokens.
2. Extraia duas ou três regras observáveis do `ref-profile` e registre em `editorial_notes`.
3. Defina uma família de curvas e uma escala de intensidade para entrada, ênfase e saída.
4. Use a área normalizada e o track para preservar rosto, legendas e leitura dos grafismos.
5. Capture a composição e registre parecer associado à revisão e ao hash do artefato.

## Receita e render

- No projeto, declare `{ "skills": [{"ref": "motion-art-direction@1.0.1", "inputs": {}}] }`. No preset, use o mesmo item em `skill_refs`.
- Fixe a versão no projeto. O perfil do pacote é `dom-2d`. O perfil efetivo acompanha o maior custo das skills montadas.
- Preserve cenas `locked`. Planeje a zona segura da entrega final, incluindo rosto e legendas.
- Use apenas assets locais e tempo absoluto da timeline. Valide replay e seek.

## Conferência

- Compare frames de abertura, conteúdo e fechamento lado a lado.
- Verifique contraste, padding, atenção dominante e colisões com identidades já fixadas.
- Verifique os parâmetros de integração em [m8-bridge.md](m8-bridge.md).

## Referências

- [motion-art-direction.md](references/motion-art-direction.md)

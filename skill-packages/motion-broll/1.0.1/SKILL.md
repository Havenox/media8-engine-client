---
name: motion-broll
description: Insira cobertura visual coerente com a fala, com movimento que orienta o olhar e preserva continuidade.
---

# B-roll com motion

## Quando ativar

- Use um plano que mostre o que o narrador acaba de mencionar.
- Em material abstrato, prefira uma imagem que sustente uma ação ou contraste explícito.
- Volte ao rosto quando a confiança, emoção ou conclusão depender da presença dele.

## Roteiro de edição

1. Abra a folha de contato com `contact-sheet` antes de escolher a tomada.
2. Use `slice-broll` para um trecho contínuo e mapeie o arquivo com `assets` se um módulo precisar dele.
3. Para composição com recorte alfa, valide a máscara e combine as três camadas com `split-3layer@v2`.
4. Sincronize a entrada à palavra relevante e mantenha o plano até o fim da ideia ou gesto.
5. Capture a composição e registre parecer associado à revisão e ao hash do artefato.

## Receita e render

- No projeto, declare `{ "skills": [{"ref": "motion-broll@1.0.1", "inputs": {}}] }`. No preset, use o mesmo item em `skill_refs`.
- Fixe a versão no projeto. O perfil do pacote é `dom-2d`. O perfil efetivo acompanha o maior custo das skills montadas.
- Preserve cenas `locked`. Planeje a zona segura da entrega final, incluindo rosto e legendas.
- Use apenas assets locais e tempo absoluto da timeline. Valide replay e seek.

## Conferência

- Compare frame inicial, intermediário e final para preservar enquadramento e continuidade.
- Confirme que o B-roll e a legenda reforçam a mesma informação, com o áudio principal inteligível.
- Verifique os parâmetros de integração em [m8-bridge.md](m8-bridge.md).

## Referências

- [motion-broll.md](references/motion-broll.md)

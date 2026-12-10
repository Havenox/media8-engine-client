---
name: animated-infographic
description: Transforme uma comparação, sequência ou métrica verificável em uma visualização legível que acompanha a narração.
---

# Infográfico animado

## Quando ativar

- Use barras ordenadas para comparar grandezas na mesma unidade.
- Use uma sequência de poucos passos para um processo explicado em voz.
- Reserve callout para o dado que muda a compreensão do trecho.

## Roteiro de edição

1. Anote números, fontes e unidades antes de animar. Mantenha a escala consistente.
2. Encadeie categoria, valor e conclusão em três batidas visuais, com tempo de leitura.
3. Em gráfico de composição, revele o total antes de destacar a fração.
4. Use `kinetic-headline@v1` para o enunciado curto e cena `custom_html` para a geometria.
5. Capture a composição e registre parecer associado à revisão e ao hash do artefato.

## Receita e render

- No projeto, declare `{ "skills": [{"ref": "animated-infographic@1.0.1", "inputs": {}}] }`. No preset, use o mesmo item em `skill_refs`.
- Fixe a versão no projeto. O perfil do pacote é `dom-2d`. O perfil efetivo acompanha o maior custo das skills montadas.
- Preserve cenas `locked`. Planeje a zona segura da entrega final, incluindo rosto e legendas.
- Use apenas assets locais e tempo absoluto da timeline. Valide replay e seek.

## Conferência

- Revise um frame imediatamente antes da revelação, outro no pico e um no hold.
- Confirme rótulos e unidade no tamanho final e evite que a escala varie durante a comparação.
- Verifique os parâmetros de integração em [m8-bridge.md](m8-bridge.md).

## Referências

- [animated-infographic.md](references/animated-infographic.md)

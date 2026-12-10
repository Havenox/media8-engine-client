# Óptica e legibilidade de Liquid Glass

O runtime cria um mapa de deslocamento RGBA a partir das distâncias às bordas arredondadas. Um `feImage` alimenta `feDisplacementMap` e o `backdrop-filter` aplica a refração sobre a mídia sob o card. O centro fica mais estável, enquanto as bordas deslocam as linhas do fundo. O brilho interno e a sombra reforçam o contorno.

## Runtime e módulo

- `liquidGlass(root, {refract, luminance})` precisa de um elemento com ID exclusivo e dimensões renderizadas. O runtime usa raio interno de até 32 px no mapa e inicia com força 24 (ou zero com `refract: false`).
- No módulo, `radius_px` altera o raio CSS e `refraction_strength` ajusta a escala de deslocamento. Um valor moderado preserva texto e detalhes finos próximos da borda.
- `seek(t, luminance)` aceita segundos da timeline e luminância normalizada. `t` altera a orientação do brilho, sem usar relógio de parede. `dispose()` desmonta o filtro.
- O contraste segue a luminância entregue à função, com texto escuro sobre placa clara acima de 0,46 e texto branco sobre placa escura nos demais casos. O módulo usa um valor fixo por instância. Para mudanças fortes de fundo, separe em janelas ou prefira uma tarja mais opaca.

## Inspeção

1. Compare um frame com e sem escala de refração sobre linhas ou texturas de alto contraste. Procure deslocamento real na borda.
2. Verifique texto sobre o fundo mais claro, o mais escuro e o mais detalhado. Reserve margens do formato final e espaço para as legendas.
3. Evite vidro empilhado e áreas maiores do que o conteúdo exige. Uma caixa com dimensões estáveis evita um mapa inicial de tamanho zero.
4. Faça seek para trás e adiante no Studio. Aprove a evidência apenas quando a placa permanecer legível e dentro da zona segura.

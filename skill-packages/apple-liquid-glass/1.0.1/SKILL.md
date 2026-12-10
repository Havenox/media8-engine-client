---
name: apple-liquid-glass
description: Crie cartões, pílulas e lower thirds Media8 com refração de borda e contraste sobre vídeo. Use quando o pedido exigir vidro translúcido ou um grafismo de informação sobreposto.
---

# Apple Liquid Glass

## Quando ativar

- Use para título curto, identificação ou destaque que precisa preservar contexto do vídeo.
- Escolha entre `pill` para selo, `card` para duas linhas e `lower_third` para identificação.
- Prefira um grafismo sólido quando o fundo mudar bruscamente entre claro e escuro ou comprometer a leitura.

## Procedimento

1. Escolha a área dentro da zona segura do formato e deixe espaço entre vidro, rosto e legendas.
2. Pegue frames claros, escuros e com textura na mesma região do card. Defina `luminance` a partir desse recorte.
3. Use `liquid-glass-card@1.0.0` para o módulo integrado. O compilador monta automaticamente o runtime `apple-liquid-glass@1.0.0`.
4. Use a publicação `1.0.1` para ler estas instruções ou importe seu runtime apenas em uma cena customizada. Evite montar as duas versões no mesmo projeto.
5. Capture os frames de entrada, pico e final. Verifique refração real nas bordas e texto contínuo sobre as áreas mais difíceis.

## Custos e limites

- A placa usa Canvas 2D e filtro SVG. O perfil declarado é `dom-2d`, deixando a engine admitir até dois renders leves quando os demais orçamentos permitem.
- Contraste adapta a cor pelo valor informado de luminância. Em `luminance > 0.46`, o texto de runtime é escuro. Abaixo ou no limiar, é claro.
- Uma placa por região. O compilador rejeita vidro sobre vidro quando as janelas e áreas coincidem.
- Preserve `locked`, mantenha os assets offline e valide seek reversível no HyperFrames.

## Consulte conforme a dúvida

- [Bridge para Media8](m8-bridge.md) para parâmetros, versão e exemplo de instância.
- [Óptica e legibilidade](references/optica.md) para força de refração, luminância e inspeção.

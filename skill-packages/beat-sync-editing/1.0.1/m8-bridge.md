# Integração Media8 · Batidas e pulsos

## Contrato

- Declare em `skills`: `{"ref":"beat-sync-editing@1.0.1","inputs":{}}`.
- A skill orienta a composição e monta o runtime de exemplo. O alinhamento efetivo usa os eventos gerados pela engine e as instâncias em `motion_instances`.
- Use `event_source` relativo ao projeto e `target_events.events.beat` para uma análise medida externamente. Informe `target_events.source_sha256` da mesma mídia.
- Use os índices `beat:1`, `beat:2` e seletores de palavra como `word:agora#2`. Para o marcador editorial `bar:n`, converta o início do compasso em batida medida ou segundos. Confira existência e duração na composição.
- O [demo](examples/demo/index.html) é uma amostra de seek visual. Ele não analisa batidas.

## Pulso em evento

```json
{
  "id":"pulso-musica","module":"beat-zoom-pulse@v1","scene":"main",
  "track":51,"layer":12,"at":"beat:4","duration":"2_beats",
  "area":[0.1,0.2,0.8,0.55],
  "props":{"scale_from":1,"scale_peak":1.08,"scale_to":1,
           "origin":[0.5,0.5],"ease":"sine.inOut"}
}
```

- O módulo lê `assets/cut.mp4`. Ancore `origin` ao assunto e mantenha margens para o zoom.
- Para uma batida, use `"1_beats"`. Para meia batida, use segundos medidos. Com 0,52 s entre os dois marcadores, a duração é `0.26`.
- O pico do zoom ocorre no meio da janela. Se o pico precisa coincidir com uma batida específica, planeje a janela para começar antes dela.
- Resolva batidas, cortes e offsets usando a faixa final. Se faltar o marcador de fim, escolha segundos verificados ou outra janela.

## Conferência

- Faça seek para a batida anterior, o pico e o repouso no HyperFrames. Compare frames antes/depois e estime se a legenda continua legível.
- Mantenha assets offline, timestamps absolutos, cenas `locked` e execução pelo gpu-lock. A skill declara `dom-2d`.
- No primeiro compasso depois da fala, use um acento forte e pause antes do próximo para marcar a mudança.
- Registre parecer visual da revisão com evidência, sobretudo em zoom que altere enquadramento.

[Ritmo e leitura](references/animation-principles.md)

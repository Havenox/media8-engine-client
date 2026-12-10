# Ritmo, leitura e transição de fala para música

## Três escalas

| Decisão editorial | Duração no spec | Uso |
| --- | --- | --- |
| `half_beat` | Número em segundos, metade do intervalo medido | Acento curto de luz, escala ou tipografia |
| `1_beat` | `"1_beats"` | Ataque e repouso de um pulso |
| `2_beats` | `"2_beats"` | Plano com leitura ou acento mais espaçado |

A engine resolve `N_beats` pela diferença entre marcadores reais na faixa alvo. Para compassos, traduza o marcador editorial `bar:n` para a batida de início medida ou segundos antes de compilar. Evite derivar todos os tempos a partir de BPM fixo se a interpretação oscilar.

## Editar a virada

1. Localize a última palavra que precisa permanecer clara e a primeira batida musical que carrega a virada.
2. Dê espaço à última frase. Use `word:...` para um acento de fala e `bar:...` como intenção para a entrada musical. No spec, use a primeira batida medida do compasso.
3. Escolha uma batida dominante por frase musical. Em outras batidas, preserve plano ou faça movimentos de menor intensidade.
4. A palavra longa, um valor e o CTA precisam de hold de leitura. Uma batida sem corte mantém a contagem e reduz saturação visual.

## Conferir

- Confira a faixa alvo depois de qualquer troca, corte, mudança de velocidade ou remapeamento do início.
- Revise o acento no frame correto, o repouso do zoom e as legendas em velocidade normal.
- Se o extrator não produzir uma batida confiável, use segundos verificados no áudio. Não copie timestamps absolutos da referência.

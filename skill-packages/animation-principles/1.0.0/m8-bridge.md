# Integração Media8

Aplique a curva e as poses aos quadros-chave da instância. Registre tempos explícitos na receita.

A entrada é o tempo virtual do HyperFrames em segundos, o viewport e os parâmetros do manifesto. Cada seek(t) determina o frame inclusive após retrocesso. O runtime é offline e usa apenas assets locais. Respeite locked e gpu-lock. Renderize na camada indicada pela instância. Descarte os recursos no final. Nenhum hook de host.

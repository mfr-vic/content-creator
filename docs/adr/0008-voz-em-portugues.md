# ADR 8: oferecer português com um modelo aberto embutido

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

O projeto também gera vídeos em português do Brasil, e o exemplo do farol tem essa versão. O ADR 1 pede geração local e gratuita, e o ADR 3 exige que o modelo informe a duração de cada som.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Canora, o Kokoro retreinado para o Brasil | Mesma estrutura do Kokoro, então tempos e direção da voz funcionam sem mudança | Narração avaliada como ruim |
| ElevenLabs Eleven | Qualidade muito superior | Pago e fora da execução local |
| Fish Audio S2 Pro | Qualidade muito superior, com pesos abertos | Uso comercial exige licença separada, e o modelo não está integrado |
| Não oferecer português | Nada de resultado fraco no repositório | O roteiro em português ficaria sem voz |

## Decisão

A Canora vem integrada, com as vozes `beatriz` e `rafael`. O idioma do filme é deduzido da voz, para que os dois nunca discordem. Para publicação, a documentação recomenda gravar as falas com o ElevenLabs Eleven ou o Fish Audio S2 Pro.

## Consequências

- Nenhuma dependência nova além dos arquivos do modelo.
- O resultado em português serve como rascunho para ajustar texto e ritmo.
- Nomes lidos errado são corrigidos um a um em `RESPELL`, no `lab/voice.py`.

## Quando rever

Quando houver um modelo aberto em português claramente melhor, que rode localmente e informe os tempos.

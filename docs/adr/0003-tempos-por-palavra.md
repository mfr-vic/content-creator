# ADR 3: prender as imagens às palavras

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

Reescrever uma frase muda a duração dela e desloca tudo o que vem depois. Legendas, cenas e efeitos precisam acompanhar. O Kokoro, na forma distribuída, entrega apenas o áudio.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Marcar os tempos em segundos no roteiro | Simples de implementar | Qualquer edição obriga a remarcar tudo |
| Alinhar o áudio depois com um modelo de reconhecimento de fala | Funciona com qualquer voz | Acrescenta um modelo grande e erra em nomes e números |
| Estimar os tempos pelo tamanho das palavras | Sem dependências | Impreciso, principalmente em pausas e ênfases |
| Editar o modelo de voz para devolver a duração de cada som | Tempos exatos, sem segundo modelo | O código depende da estrutura interna do arquivo ONNX |

## Decisão

`open_up()`, em `lab/voice.py`, cria uma cópia do modelo que devolve a duração e a altura de cada som e aceita ritmo e altura ajustados. Os roteiros disparam cenas e efeitos citando palavras, como `w('lens', 'rings')`, e não segundos.

## Consequências

- O roteiro pode ser editado livremente.
- A mesma edição do modelo permite a direção da voz: ênfase, pausas e trechos rápidos.
- Trocar de modelo exige conferir a edição e atualizar a soma de verificação.
- Uma fala tem um tamanho máximo, o do próprio modelo. O programa avisa quando ela é longa demais.
- Uma gravação feita por fora não traz tempos, então eles são estimados pelo texto.
- Um filme em outro idioma precisa dizer qual palavra sua corresponde a cada palavra que a cena espera. Um teste falha quando falta alguma.

## Quando rever

Se o modelo passar a informar os tempos, ou se as gravações externas virarem o uso principal. Nesse caso o alinhamento por reconhecimento de fala passa a compensar.

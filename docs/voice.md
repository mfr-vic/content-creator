# Como dirigir a voz

Como escolher o leitor, marcar ênfase e pausas e usar gravações próprias.

## Qual voz usar

| O vídeo é em | Use | Como |
| --- | --- | --- |
| Inglês | [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) com `af_heart` | Já vem integrado. É a voz de um roteiro novo que não indica nenhuma |
| Português do Brasil | [Canora Portuguese](https://huggingface.co/empiriolabsai/canora-portuguese), voz `beatriz` ou `rafael` | Já vem integrado. Veja [abaixo](#português-do-brasil) |

Os dois são modelos abertos e pequenos, que rodam em um computador comum, e ambos permitem uso comercial sob a licença Apache 2.0. O Kokoro usa os arquivos do [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx). A Canora é o Kokoro retreinado para o Brasil. Os quatro filmes de exemplo em inglês são lidos pela Bella (`af_bella`).

A voz lê apenas palavras. Os efeitos sonoros são gravações, escritas como `[plop]`. Veja [Efeitos sonoros](sounds.md).

## Marcações no roteiro

| Escreva | O que faz |
| --- | --- |
| `*palavra*` | Enfatiza: um pouco mais aguda, um pouco mais longa |
| `/` `//` `///` | Espera um instante, espera mais, ou deixa no ar |
| `<algumas palavras>` | Passa por elas mais depressa |
| `[plop]` | Não diz nada e deixa um espaço para esse som |

> Aí o \*próximo\* professor assume. / Ele vai \*ver\* uma gota cair.

Um travessão ou `...` com espaços dos dois lados se junta à palavra anterior, e o travessão é lido como vírgula.

Enfatize uma palavra por frase, duas no máximo, para que o destaque continue audível. Escreva números e datas por extenso, para controlar como são lidos.

## Ajustes

| Ajuste | Nos exemplos em inglês | O que faz |
| --- | --- | --- |
| `speed` | 1.03 a 1.08 | Acima de 1.15 começa a soar apressado |
| `range` | 1.3 | Quanto a altura da voz varia. 1 é a leitura do próprio modelo |

Rode `python -m lab voices` para comparar seis leitores em inglês. Vozes que começam com `a` são americanas e com `b`, britânicas.

## Português do Brasil

Indique `beatriz` ou `rafael` como voz. O idioma do filme acompanha a voz: os títulos no texto da postagem, o nome do arquivo de legendas e o idioma enviado ao YouTube. Ênfase, pausas, `[sons]` e legendas no tempo exato de cada palavra funcionam como em inglês.

```json
"voice": {"voice": "beatriz", "speed": 1.07, "range": 1.15}
```

`farol` é o filme de exemplo em português. A primeira geração baixa a Canora, com cerca de 330 MB.

- Escreva números por extenso, como em inglês.
- Não coloque vírgula logo depois de um "E" no começo da frase, senão ele é lido como "É".
- Se um nome for lido errado, acrescente em `RESPELL`, no `lab/voice.py`, a grafia de como ele deve soar e esvazie `work/speech/`. As legendas mantêm a sua grafia.
- A pronúncia vem do `misaki`, que já está instalado. Não é preciso PyTorch nem um espeak-ng separado.
- Ela só conhece a pronúncia brasileira, e a narração foi avaliada como ruim. Para um vídeo que você pretende publicar, gere as falas no ElevenLabs Eleven ou no Fish Audio S2 Pro e [use como gravações](#usar-a-sua-própria-voz). Confira os termos antes.

Para traduzir um filme com cena 3D, veja [gatilhos em outro idioma](formats.md#um-filme-em-outro-idioma).

## Usar a sua própria voz

Coloque uma gravação em `voice/<filme>/<id da fala>.wav` e ela substitui aquela fala naquele filme. O nome do filme é o nome do arquivo do roteiro: `voice/lighthouse/fire.wav` substitui a fala `fire` somente em `films/lighthouse.json`. Se a fala tiver um `[som]`, deixe uma pausa no lugar. Nesse caso os tempos das legendas são estimados.

## Tratamento do áudio

O código varia o ritmo de uma frase para outra, acrescenta um leve som de ambiente entre as palavras e processa a voz o mínimo possível. Pausas iguais, fala acelerada e compressão pesada fazem a voz soar artificial. Ao mudar `close()` ou `room()` em `lab/voice.py`, ouça antes e depois.

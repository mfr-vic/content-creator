# Formatos

Referência dos campos de um roteiro. Cada arquivo em `films/` é um filme, e o nome do arquivo é o nome usado na linha de comando.

## Em todo filme

| Campo | O que é |
| --- | --- |
| `format` | `explainer` ou `feed` |
| `title` | Título do vídeo, com até 100 caracteres |
| `voice` | `voice`, `speed` e `range`. Cada um é opcional: os padrões são `af_heart`, 1.06 e 1.12. `beatriz` e `rafael` fazem um filme em português. Veja [Como dirigir a voz](voice.md) |
| `post` | `hook`, `made` (diga que houve uso de IA), `studies` (nome e link) e `tags` (até 500 caracteres somados, na contagem do YouTube) |

Toda fala pode ter um `shot`: uma frase que descreve o que se vê. Ela vai para a decupagem e não muda mais nada.

Uma fala tem até cerca de 90 palavras. Acima disso, a geração para e mostra o começo da fala que deve ser dividida.

## explainer: história narrada com imagens próprias

Usado por `lighthouse` e `crow`. As palavras ficam no roteiro e as imagens em uma página de `stage/`.

| Campo | O que é |
| --- | --- |
| `scene` | A página a filmar, como `lighthouse.html` |
| `lines` | `id`, `say`, `after` (segundos de silêncio depois da fala) |
| `sounds` | `[id da fala, palavra, som, volume, segundos depois]`. A mixagem [abaixa o som](sounds.md#como-a-mixagem-mantém-os-efeitos-abaixo-da-voz) se ele for encobrir a voz. Um som marcado para depois do fim do vídeo fica de fora, com um aviso |
| `hush` | `[id da fala, palavra, segundos]`. A música para logo antes dessa palavra |
| `notes` | `[id da fala, palavra, id da fala antes da qual some, texto]`. Letras miúdas para fontes |
| `tags` | `[id da fala, palavra, id da fala antes da qual some, texto]`. Uma etiqueta amarela grande |
| `hud` | `[id da fala, palavra, texto]`. Um rótulo no topo que fica até o próximo. Texto vazio apaga |
| `rewind` | Lista de ids de falas. A imagem corre como fita rebobinando logo antes de cada uma |
| `choice` | `[id da fala, palavra, texto, palavra, texto]`. Duas opções para o público votar |

Nas listas acima, uma palavra pode ser a própria palavra (`"crunch"`), a segunda vez que ela aparece (`"plop#2"`) ou um número, em que 0 é a primeira e -1 a última. Citar a palavra é o mais seguro, porque sobrevive a edições.

```json
"tags": [["lens", "fresnel", "far", "FRESNEL LENS"]],
"hud": [["hidden", "crunch", "SHIPS LOST  1"]],
"rewind": ["tower", "glass"]
```

Um som que ocupa o lugar de uma palavra vai na própria fala, entre colchetes. Ninguém o pronuncia. A voz para, a gravação toca e a voz continua:

```json
"say": "So she picks up a stone. // [plop]"
```

`[plop:0.9]` faz o espaço durar 0,9 segundo em vez de 0,6. Os gatilhos podem apontar para ele como para qualquer palavra. Escreva sempre o nome entre colchetes. Um "plop" solto no texto seria lido pela voz.

Os nomes disponíveis estão em [Efeitos sonoros](sounds.md).

### Um filme em outro idioma

A cena espera pelas palavras em inglês. Mantenha os ids das falas e deixe cada fala dizer qual palavra sua corresponde a cada uma:

```json
{"id": "lens", "say": "Então você cerca a chama com anéis de *vidro,* ...", "cues": {"rings": "anéis", "bend": "curvam"}}
```

`python -m pytest` avisa quando falta uma palavra de que a cena precisa. `sounds`, `tags` e as outras listas usam as suas próprias palavras diretamente.

## feed: cartões sobre um jogo

Usado por `drip`. Cada item de `items` tem `id`, `kind`, o `text` do cartão e o que a voz deve dizer em `say`.

| Tipo | Cartão | Também usa |
| --- | --- | --- |
| `fact` | Um cartão de curiosidade | `badge`, `foot` para a fonte, `art` para um desenho no topo |
| `meme` | Uma legenda sobre uma pintura | `picture` de `assets.json`, `look` como x, y, zoom |
| `post` | Uma postagem de uma conta inventada | `name` |
| `thread` | Uma postagem seguida de comentários lidos por vozes diferentes | `name`, `replies`, `reply`, `chorus`, `voices` (de uma a quatro, na mesma quantidade de `replies`) |
| `end` | O cartão final | `foot` |

Os textos fixos dos cartões, como o selo "VOCÊ SABIA?" e o rodapé do cartão final, seguem o idioma da voz. `badge` e `foot` os substituem.

- `[[colchetes duplos]]` borram o fim do texto até a voz chegar lá. O cartão conta para trás a mesma quantidade de palavras, então funciona melhor quando `say` termina igual. Se não terminar, use `hide` com o número de palavras faladas a contar para trás. O número não pode passar do total de palavras de `say`.
- `art` desenha uma cena acima do texto. `before` a descreve, e `after` diz o que muda quando as palavras borradas são lidas:

```json
"art": {"name": "pitch", "before": {"drop": 1, "prop": "cup"}, "after": {"fell": true}}
```

  `pitch` é o único desenho por enquanto. Ele aceita `drop` (0 a 1), `pool`, `fell`, `dark`, `asleep`, `prof` (onde o professor fica) e `prop`: `calendar` `cup` `camera` `cameras` `honey` `popcorn`. `sign` muda as palavras do calendário ou acima da xícara. Para acrescentar um desenho, escreva em `stage/art.mjs` uma função que devolva um SVG com 900 pixels de largura.
- `quip` é um comentário depois do texto, legendado em amarelo.
- `after` é o silêncio depois do cartão. Varie.
- `quiet_at` indica o item em que a música sai de vez.
- `gameplay` indica um vídeo de `media.json`. Sem o arquivo, roda o jogo embutido, que dura 81 segundos e mostra um contador em inglês.

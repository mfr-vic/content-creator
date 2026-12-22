# Desenvolvimento

Como o código está organizado e como acrescentar cenas e formatos. A visão geral da arquitetura está no [README](../README.md#arquitetura), e as razões das escolhas nos [registros de decisão](../README.md#decisões-de-arquitetura).

## O que acontece quando um filme é gerado

1. `lab/voice.py` lê cada fala e informa quando cada palavra começa.
2. O `plan()` do formato posiciona as falas no tempo. As etapas seguintes usam esses tempos.
3. Uma página de `stage/` ou um cartão vira quadros de 1080x1920.
4. `lab/short.py` acrescenta legendas e capa. `lab/sfx.py` fornece as gravações, e nos explainers `lab/mix.py` as equilibra com a voz.
5. `lab/package.py` escreve e confere o texto da postagem.

`python -m lab board` segue os mesmos passos, mas desenha um quadro por fala e não gera vídeo.

## Pastas

| Pasta | Conteúdo |
| --- | --- |
| `films/` | Roteiros |
| `lab/` | Python: voz, som, layout, formatos e postagem |
| `stage/` | Páginas das cenas, do jogo e dos cartões |
| `sounds/` | Efeitos gravados e o registro de autoria |
| `fonts/` | Fontes tipográficas incluídas |
| `tests/` | Testes, executados com `python -m pytest` |
| `output-examples/` | Vídeos de demonstração, versionados |
| `docs/previews/` | Prévias animadas do README |
| `work/`, `dist/` | Criadas durante o uso e ignoradas pelo git. Podem ser apagadas, mas apagar `work/model/` obriga a baixar os modelos de novo |

## Criar uma cena

Uma cena é uma página em `stage/` que define três funções:

```js
window.start = params => { /* keep params.lines: each has id, at, end and words as [word, start, end] */ }
window.frame = t => { /* draw the picture at t seconds */ }
window.shot = () => canvas.toDataURL('image/jpeg', .93)
```

`frame(t)` deve depender apenas de `t`. Duas abas do navegador dividem a filmagem, e o storyboard salta no tempo. Se um trecho muda uma posição, uma escala ou uma cor, o começo de `frame` precisa devolver o valor inicial. Use o `R()` com semente do kit no lugar de `Math.random()`.

Ligue o movimento às palavras. Com `cues` do kit, `w('lens', 'rings')` é o momento em que "rings" é dito na fala `lens`, e `at('lens')` é o começo da fala.

A cena não precisa ser 3D: `crow.html` desenha formas planas em um canvas comum. `stage/kit.js` oferece pessoas, poses como `walk` e `stand` e funções de suavização. Uma página também pode importar outro kit de three.js.

Para examinar um trecho de perto:

```
python -m lab board lighthouse --every 0.5
```

## Criar um formato

Crie `lab/<nome>.py` com duas funções. Um filme com `"format": "<nome>"` passa a usá-las, e o storyboard funciona sem outras mudanças.

- `plan(film)` devolve `(partes, segundos)`. Cada parte tem `at` e `end` e pode ter `look_at`, o melhor momento para o quadro do storyboard.
- `build(slug)` desenha com `render.Film(...).write(draw)` e termina com `short.finish(...)`.

Acrescente o nome aos formatos aceitos por `test_every_script_is_complete`.

## Testes

Os testes de montagem substituem a voz, a filmagem e o navegador por versões simuladas (a fixture `studio`, em `tests/test_lab.py`), então rodam sem gerar vídeo. Os testes dos modelos de voz são pulados enquanto os arquivos não estiverem em `work/model/`.

## Arquivos guardados entre execuções

- Cenas filmadas ficam em `work/` até o roteiro, a página, o kit ou o filmador mudarem. `--gpu` não conta como mudança, então apague o vídeo da cena para filmar com o outro processador.
- Falas ficam em `work/speech/`. Ao mudar `perform()`, em `lab/voice.py`, mude também o rótulo `directed4` em `speak()`, para que sejam lidas de novo.
- Os arquivos de modelo são conferidos com `SHA256`, em `lab/voice.py`, no download. Para trocar de modelo, mude o endereço e a soma juntos e apague o arquivo antigo.
- Cada filme usa os próprios arquivos de trabalho. Um arquivo compartilhado novo deve ser escrito em `unfinished(path)` e colocado no lugar com `keep()`, ambos em `lab/__init__.py`.

## Gatilhos

Cite a palavra sempre que puder. Um número passa a apontar para outra palavra quando o texto muda. Os testes pegam gatilhos que não apontam para nada, mas não os que caem na palavra errada.

## Refazer uma prévia do README

Cada prévia junta três trechos de 2,6 segundos de um vídeo. Mude os valores de `-ss` para escolher os trechos:

```
ffmpeg -y -ss 0.6 -t 2.6 -i output-examples/lighthouse.mp4 -ss 30 -t 2.6 -i output-examples/lighthouse.mp4 -ss 63 -t 2.6 -i output-examples/lighthouse.mp4 -filter_complex "[0:v][1:v][2:v]concat=n=3:v=1,fps=8,scale=240:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" docs/previews/lighthouse.gif
```

## Trabalho em aberto

- O vídeo do farol promete uma continuação sobre uma ponte ou um submarino, à escolha do público.
- [Como escrever uma história](writing.md#onde-achar-cada-hábito-aqui) lista recursos de montagem que ainda não existem.
- Falta testar com espectadores a ideia central do projeto. Uma forma é mostrar duas versões de uma história a 20 pessoas e perguntar no dia seguinte do que se lembram.

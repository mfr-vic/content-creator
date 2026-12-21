# Como usar vídeos e fotos de banco do Pexels e do Pixabay

O padrão de `visuals.routes` é `stock_video`, `stock_photo`, `title_card`. Sem chaves de
API, as duas rotas de banco informam "no stock provider API key is set" e todo shot vira
title card. Este guia configura as chaves e explica o que fica em cache e o que é registrado.

## 1. Obtenha as chaves

- Pexels: peça a chave na página da API do Pexels
  ([documentação da API do Pexels](https://www.pexels.com/api/documentation/)).
- Pixabay: a chave aparece na página de documentação da API quando você está logado
  ([documentação da API do Pixabay](https://pixabay.com/api/docs/)).

## 2. Configure as chaves

Coloque as chaves no ambiente ou no `.env` (nunca faça commit do `.env`; o `.env.example`
lista os nomes):

```bash
PEXELS_API_KEY=...
PIXABAY_API_KEY=...
```

`STORYFORGE_PEXELS_API_KEY` e `STORYFORGE_PIXABAY_API_KEY` também funcionam. Confira com
`uv run storyforge doctor`, que imprime `set` ou `not set` e nunca o valor.

Uma chave basta: cada rota tenta os provedores de `visuals.stock_video_providers` e
`visuals.stock_photo_providers` na ordem e pula o que não tem chave.

## 3. Escolha a ordem

```yaml
visuals:
  routes: [stock_video, stock_photo, title_card]
  stock_video_providers: [pexels, pixabay]
  stock_photo_providers: [pexels, pixabay]
```

O Pexels vem primeiro porque filtra resultados em retrato no servidor. O Pixabay não tem
filtro de retrato, então o adapter mantém só os arquivos mais altos que largos. Os termos da
API do Pixabay também proíbem "systematic mass downloads", por isso ele fica em segundo.

O Coverr está no registro, mas não tem adapter. Listar `coverr` como provedor resulta em
"no adapter" e a rota segue para o próximo.

## O que o adapter faz

Para cada shot:

1. Consulta: o `visual_intent` da linha (até 80 caracteres) ou, na falta dele, as três
   palavras de conteúdo mais longas.
2. Busca 15 resultados no Pexels ou 20 no Pixabay, com safe search ligado no Pixabay.
3. Pula clipes já usados neste vídeo e vídeos mais curtos que o shot.
4. Vídeo do Pexels: pega o menor MP4 com pelo menos 1080 de largura ou, se não houver, o
   mais largo. Vídeo do Pixabay: o arquivo em retrato mais largo. Fotos: `large2x` ou o
   original no Pexels; `largeImageURL` no Pixabay.
5. Baixa, confere com ffprobe, copia para `05_visuals/assets/` e grava uma entrada em
   `credits.json`.

Uma busca limitada por taxa (HTTP 429), um erro HTTP ou um download acima de
`visuals.max_download_mb` (200 MB) faz a rota passar para o próximo provedor ou para a
próxima rota. Não há retry com backoff.

## Cache

| Cache | Local | Chave | Validade |
|---|---|---|---|
| Resultados de busca | `<cache>/storyforge/stock-search/<sha>.json` | URL mais os parâmetros da consulta, sem o parâmetro `key` e sem os headers | `visuals.search_cache_hours` (24) |
| Arquivos baixados | `<cache>/storyforge/stock-files/<sha[:32]><ext>` | URL de download | não expira |

`<cache>` é `cas_dir`, se estiver definido, ou `platformdirs.user_cache_dir`. Os arquivos são
copiados para dentro do run, então cada run fica autocontido. As chaves de API nunca entram
em chave de cache nem em nome de arquivo.

## Licenças

As entradas do registro (`config/components.yaml`) permitem uso comercial para os dois
provedores. Confira os termos atuais antes de publicar:

| Provedor | Observações |
|---|---|
| Pexels | Gratuito, sem atribuição obrigatória; não permite vender cópias sem alteração nem retratar pessoas identificáveis de forma negativa. A API limita a 200 requisições por hora e 20.000 por mês. |
| Pixabay | Gratuito; a API proíbe downloads em massa sistemáticos e muitas consultas automatizadas. 100 requisições a cada 60 segundos; as requisições devem ficar em cache por 24 horas. |

Cada entrada de `credits.json` guarda o provedor, o id do asset, as URLs da página e do
download, o autor, o nome e a URL da licença, `commercial_use`, a consulta de busca, a janela
usada do arquivo de origem e o SHA-256 do arquivo. `license_checked_at` é uma data fixa
gravada pelo adapter, a data em que as licenças dos provedores foram lidas. O adapter não
confere a licença a cada download. A descrição do YouTube recebe uma linha
"Footage: Pexels (names).".

O adapter não evita nem sinaliza clipes com rostos reconhecíveis em temas sensíveis. Revise
os clipes em `storyforge approve`, que lista todas as URLs de origem.

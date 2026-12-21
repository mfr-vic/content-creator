# Estágio 5: visuals

Módulo: `src/storyforge/stages/visuals.py`; rotas em `src/storyforge/adapters/`. Pasta da
execução: `05_visuals/`.

## Objetivo

Planejar um shot por linha de narração, escolher e buscar uma fonte para cada shot
seguindo uma lista ordenada de rotas, conferir com ffprobe cada arquivo baixado e
registrar a licença de cada asset. As cenas são renderizadas depois, no
[assemble](assemble.md).

## Entradas

| Entrada | Uso |
|---|---|
| `03_critique/script.json` (ou `02_script/script.json`) | Linhas, `visual_intent` |
| `04_voice/timings.json` | Primeira palavra falada de cada linha |
| `04_voice/voice.wav` | Duração total |
| `config/components.yaml` | Licença e `commercial_use` de cada componente |
| APIs de banco de imagens, `visuals.gameplay_dir` | Fontes, conforme as rotas |

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `shots.json` | Lista de `Shot`: `id` (`S001`...), `line_ids`, `kind`, `start_s`, `end_s`, `asset`, `generator`, `source_in_s`, `query`, `params` |
| `credits.json` | `video_id`, `generated_at`, uma entrada por asset baixado (provedor, ids, URLs, criador, nome e URL da licença, `license_checked_at`, `commercial_use`, `search_query`, `in_s`, `out_s`, `sha256`), `description_credits` |
| `assets/` | Cópias dos arquivos usados: `<provider>-<kind>-<id>.<ext>` ou `gameplay-<clip>` |

## Chaves de configuração

O grupo `visuals` inteiro (`routes`, `stock_video_providers`, `stock_photo_providers`,
`gameplay_dir`, `max_download_mb` 200, `search_cache_hours` 24, `title_card_colors`, além
de `max_source_duration_s`, `agent_budget_usd` e `agent_timeout_s`, que hoje não são
lidas), `video.fps`. As chaves de API `PEXELS_API_KEY` e `PIXABAY_API_KEY` definem quais
rotas ficam disponíveis.

## Algoritmo

1. Monta as rotas a partir de `visuals.routes`. Nomes conhecidos: `stock_video`,
   `stock_photo`, `title_card`, `test`, `gameplay`, `gbro`, `opuscar`, `onetake`. Um nome
   desconhecido faz o estágio falhar. `title_card` é adicionada como último recurso,
   exceto quando `title_card` ou `test` já está na lista.
2. Planeja os shots: cada linha começa na sua primeira palavra falada (o primeiro shot em
   0) e termina onde a próxima começa (o último, no fim da narração). Um shot mais curto
   que `MIN_SHOT_S = 1.2` s (valor proposto) é unido ao vizinho dentro do mesmo beat,
   então os cortes secos caem nos limites de linha e de beat.
3. Consulta de cada shot: o `visual_intent` da primeira linha (80 caracteres); se não
   houver, as três palavras mais longas que não são stop words; se não houver,
   `abstract texture`.
4. Para cada shot, tenta as rotas em ordem. Quando `available()` devolve um motivo, ou
   `fetch()` lança `RouteUnavailableError`, passa para a rota seguinte.
   - As rotas de banco de imagens pesquisam cada provedor em ordem (Pexels, depois
     Pixabay), pulam clipes já usados neste vídeo e vídeos mais curtos que o shot, baixam
     para o cache entre execuções pelo hash da URL e copiam o arquivo para `assets/`. Veja
     [stock footage](../../how-to/stock-footage.md).
   - `gameplay` escolhe um clipe que tenha um arquivo `.licence.yaml` ao lado e um
     deslocamento de janela, os dois a partir do SHA-256 do id da execução e do id do
     shot. Veja [gameplay clips](../../how-to/gameplay-clips.md).
   - `gbro`, `opuscar` e `onetake` sempre informam por que estão indisponíveis. Veja
     [agent skills](../../how-to/agent-skills.md).
   - `title_card` (gradiente de duas cores em movimento) e `test` (`testsrc2` do ffmpeg)
     não precisam de arquivo.
5. Pós-condição para cada arquivo baixado: o ffprobe precisa conseguir ler o arquivo;
   imagens precisam ter tamanho; vídeos precisam ter um stream de vídeo, passar em
   `check_clip` e durar pelo menos `source_in_s + duration`. Se falhar, o shot passa
   pelas rotas mais uma vez (o clipe que falhou fica marcado como usado); na segunda
   falha, vira um title card.
6. O componente de cada asset precisa estar no registro. É de lá que o asset recebe a
   licença e o `commercial_use`.
7. Confere a cobertura: o primeiro shot começa em 0, o último termina no fim da narração
   e nenhuma lacuna passa de um frame (`1 / video.fps`).

## Componentes da chave de cache

Versão do código `1`; `03_critique/script.json`, `04_voice/timings.json`,
`04_voice/voice.wav`; `config/components.yaml`; as chaves de configuração acima mais
`commercial`; versão do `ffprobe`; chaves e hashes de saída dos estágios anteriores
`critique` e `voice`.

Os resultados de busca, a presença das chaves de API e o conteúdo de `gameplay_dir` não
entram na chave.

## Ferramentas externas e timeouts

| Chamada | Timeout |
|---|---|
| ffprobe (`media/ffprobe.py`) | 60 s |
| Busca e download de banco de imagens (httpx) | 30 s, 10 s para conectar; sem nova tentativa; HTTP 429 passa para a próxima opção |

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `visuals.routes` | `config` | `mm.one_idea_per_beat` |

## Modos de falha

| Condição | Resultado |
|---|---|
| Nome de rota desconhecido | `StageFailedError`, exit 1 |
| Todas as rotas falharam para um shot | `StageFailedError` com os motivos, exit 1 (não acontece enquanto `title_card` for a última) |
| Arquivo baixado, mas ffprobe ausente | `ToolMissingError`, exit 5 |
| Componente do asset fora do registro | `StageFailedError`, exit 1 |
| Os shots não cobrem a linha do tempo | `StageFailedError` listando as lacunas, exit 1 |
| Download acima de `max_download_mb` | esse candidato é descartado e o próximo é tentado |

## Testes

- `tests/unit/test_timing.py::test_shots_cover_the_timeline` (teste de propriedade de
  `plan_shots`).
- `tests/unit/test_licence_gate.py::test_asset_licences`.

Os adaptadores de banco de imagens não têm testes com respostas HTTP gravadas.

## Critérios de aceitação

- `shots.json` cobre `[0, total]` sem lacuna maior que um frame.
- Todo shot com arquivo tem um `asset` com licença e `commercial_use`, e uma entrada em
  `credits.json`.
- Sem chaves de banco de imagens, a execução ainda termina, usando title cards.

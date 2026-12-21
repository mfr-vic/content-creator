# Estágio 6: verify

Módulo: `src/storyforge/stages/verify.py`. Pasta da execução: `06_verify/`.

## Objetivo

Interromper a execução antes do encode final se a narração, um clipe de origem, o layout
das legendas ou a licença de um asset estiver errado. É por isso que o verify roda antes
do [assemble](assemble.md).

## Entradas

`03_critique/script.json` (ou `02_script/script.json`), `02_script/beats.json`,
`04_voice/timings.json`, `04_voice/voice.wav`, `05_visuals/shots.json`, os arquivos em
`05_visuals/assets/`, `config/components.yaml` e o `script.json` de até
`verify.similarity_window` execuções anteriores.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `report.json` | `VerifyReport`: lista de checagens (`id`, `label`, `blocking`, `status`, `detail`) e `passed` |

## Chaves de configuração

O grupo `verify` inteiro (`hook_window_s` 3.0, `contiguity_s` 0.5, `similarity_window` 10,
`similarity_max` 0.6), o grupo `audio` inteiro, o grupo `captions` inteiro e o grupo
`safe_zone` inteiro.

## Algoritmo

Falha com exit 5 se `ffprobe` ou `ffmpeg` está ausente e depois roda estas checagens:

| Id | Label | Bloqueia | Método |
|---|---|---|---|
| `clip.format` | fact | sim | o ffprobe lê cada asset; ele tem tamanho; as fontes de vídeo e de gameplay duram o suficiente para o shot |
| `voice.format` | fact | sim | `voice.wav` é `pcm_s16le` a 48 kHz |
| `voice.loudness` | proposed | sim | loudness integrado do `ebur128` dentro de `audio.tolerance_lu` (1 LU) de `audio.target_lufs` |
| `mm.temporal_contiguity` | proposed | não | nos shots de banco de imagens cujas palavras de consulta são faladas nas linhas do shot, a primeira dessas palavras começa a até `contiguity_s` do início do shot |
| `captions.safe_zone` | third-party | sim | a faixa estimada das legendas (a partir de `captions.y`, `font_size`, `outline`, `margin_x`) fica dentro de `safe_zone` |
| `hook.first_3_seconds` | lore | não | as palavras do gancho começam dentro de `hook_window_s` e um shot com uma linha de gancho começa dentro da janela |
| `licence.assets` | rule | sim | a verificação de licença sobre o asset de cada shot, no modo comercial da execução |
| `similarity.recent` | proposed | não | cosseno máximo (`hashing-bow-512`) entre esta narração e os roteiros recentes, comparado com `similarity_max` |
| `cut.at_action_change` | proposed | não | conta os cortes nos limites de beat e dentro dos beats; sempre `pass` (descritiva) |
| `collage.qa` | fact | não | `skipped` quando não há shots de colagem |
| `onetake.continuity` | non-commercial tool | não | `skipped` quando não há shots onetake |

Avisos e falhas não bloqueantes entram nos avisos do estágio, que `storyforge approve`
imprime. O estágio falha se alguma checagem bloqueante tiver status `fail`.

`clip.format` não compara codec, taxa de quadros nem formato de pixel dos arquivos de
origem. Esses valores são normalizados quando o assemble recodifica cada cena, e o
assemble confere a própria saída.

`collage.qa` e `onetake.continuity` ainda não fazem nenhuma checagem: quando existe um
shot de colagem ou onetake, nada é reportado para eles.

## Componentes da chave de cache

Versão do código `1`; `03_critique/script.json`, `02_script/beats.json`,
`04_voice/timings.json`, `04_voice/voice.wav`, `05_visuals/shots.json`;
`config/components.yaml`; as chaves de configuração acima mais `commercial`; versões do
`ffmpeg` e do `ffprobe`; chaves e hashes de saída dos estágios anteriores `script`,
`critique`, `voice` e `visuals` (os hashes incluem todos os arquivos em
`05_visuals/assets/`).

As execuções anteriores usadas por `similarity.recent` não entram na chave.

## Ferramentas externas e timeouts

| Ferramenta | Chamada | Timeout |
|---|---|---|
| ffprobe | uma leitura por asset e uma para `voice.wav` | 60 s cada |
| ffmpeg | `ebur128` sobre `voice.wav` | `tool_timeout_s` (900 s) |

## Decisões registradas

Nenhuma. O resultado é o `report.json` e os avisos do estágio.

## Modos de falha

| Condição | Resultado |
|---|---|
| ffmpeg ou ffprobe ausente | `ToolMissingError`, exit 5 |
| Alguma checagem bloqueante falha | `StageFailedError` com os nomes das checagens e o caminho do relatório, exit 1 |
| Erro do ffmpeg | `StageFailedError` com o caminho do log, exit 1 |

Quando uma checagem bloqueante falha, o erro aponta para `06_verify.failed/report.json`.
O orquestrador mantém a pasta de um estágio que falhou como `NN_stage.failed/` para
inspeção; ela nunca vai para o cache e é substituída na tentativa seguinte. Os ids das
checagens também aparecem na mensagem de erro, e os avisos ficam no manifesto.

## Testes

- `tests/golden/test_media_builders.py::test_default_caption_band_is_inside_safe_zone`.
- `tests/unit/test_licence_gate.py::test_asset_licences`.
- `tests/integration/test_e2e.py::test_full_run_to_publish_dry_run` confere que
  `report.json` tem `passed: true` (marcado como `slow` e `integration`; precisa do
  ffmpeg).

## Critérios de aceitação

- Uma narração em formato errado, um clipe ilegível ou curto demais, uma faixa de legenda
  fora da zona segura ou um asset não comercial em uma execução comercial fazem o estágio
  falhar.
- Checagens `lore` e `proposed` nunca bloqueiam. A exceção é `voice.loudness`, que é um
  alvo configurado e bloqueia.

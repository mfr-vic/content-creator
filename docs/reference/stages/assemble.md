# Estágio 7: assemble

Módulo: `src/storyforge/stages/assemble.py`; construtores de comandos em
`src/storyforge/media/ffmpeg.py`, legendas em `src/storyforge/media/ass.py`. Pasta da
execução: `07_assemble/`.

## Objetivo

Codificar uma cena por shot, juntar as cenas, montar as legendas, mixar a música quando
houver e escrever `final.mp4` em uma única passagem final, que queima as legendas e
multiplexa o áudio.

## Entradas

`03_critique/script.json` (ou `02_script/script.json`), `04_voice/timings.json`,
`04_voice/voice.wav`, `05_visuals/shots.json`, os assets em `05_visuals/assets/`, a fonte
das legendas (`captions.font_file`, padrão `assets/fonts/Montserrat-ExtraBold.ttf`) e as
faixas em `audio.music_dir`, se definido.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `final.mp4` | H.264 High 4.2 `yuv420p`, AAC 192 kb/s 48 kHz estéreo, `+faststart` |
| `subtitles.ass` | Legendas queimadas no modo configurado |
| `subtitles.srt` | Legendas completas para acessibilidade, nos dois modos |
| `cmd.json` | Todos os argv executados neste estágio, com o caminho do log de cada um |

Os arquivos intermediários (`scenes/`, `video.mp4`, `concat.txt`, `mix.wav`, `fonts/`) são
apagados antes de o estágio ser confirmado.

## Chaves de configuração

O grupo `video` inteiro (1080x1920, 30 fps, `crf` 18, `preset` slow, `maxrate` 12M,
`bufsize` 24M, `duration_tolerance_s` 0.5, `max_duration_s` 180), o grupo `audio` inteiro,
o grupo `captions` inteiro e `visuals.title_card_colors`.

## Algoritmo

1. Falha com exit 5 se `ffmpeg` ou `ffprobe` está ausente.
2. As durações das cenas são números inteiros de frames: os limites dos shots são
   arredondados para frames e cada cena é a diferença entre eles, então o vídeo unido não
   se afasta da narração.
3. Codifica cada cena só com vídeo, usando as opções de encoder compartilhadas (`enc_v`):
   vídeos de banco de imagens, gameplay, colagens e renders de agentes são ajustados para
   cobrir o quadro (ampliação com lanczos e corte central); imagens estáticas recebem um
   zoom lento; `test` usa `testsrc2`; title cards são um gradiente de duas cores em
   movimento.
4. Junta com o concat demuxer e cópia de stream. Isso é válido porque todas as cenas usam
   o mesmo `enc_v`.
5. Escreve `subtitles.ass` e `subtitles.srt` a partir dos tempos. Modo `engage`: blocos
   de até `max_words` palavras ou `max_chars` caracteres, divididos em lacunas maiores
   que `max_gap_s`, um evento por palavra com a palavra ativa destacada (`highlight_bgr`,
   pop opcional). Modo `signal`: só o `on_screen_text` de cada linha.
6. Copia a fonte para `fonts/`; falha se ela não existir.
7. Música: se `audio.music_dir` tem faixas com um arquivo `<track>.licence.yaml` ao lado,
   escolhe uma pelo SHA-256 do id da execução. Em uma execução comercial, uma faixa sem
   `commercial_use: true` não é usada. A música entra em loop, é reduzida em
   `music_gain_db` (-15 dB, valor proposto) e abaixada sob a voz por um compressor
   sidechain (a voz é o sidechain); a mixagem passa pelo loudnorm em duas passagens. Ao
   contrário do voice, este estágio não confere se a segunda passagem foi `linear`. Sem
   música, usa o `voice.wav` já normalizado.
8. Passagem final: `ass=subtitles.ass:fontsdir=fonts`, mapeia vídeo e áudio, `-shortest`.
9. Pós-condições com ffprobe: tamanho, fps, `h264`, `yuv420p`, `aac`, um stream de áudio,
   duração dentro de `duration_tolerance_s` da narração e no máximo `max_duration_s`;
   além disso, loudness integrado do `ebur128` dentro de `tolerance_lu` do alvo.

O orquestrador roda de novo a verificação de licença, incluindo os assets, antes deste
estágio.

## Componentes da chave de cache

Versão do código `1`; `03_critique/script.json`, `04_voice/timings.json`,
`04_voice/voice.wav`, `05_visuals/shots.json`; o arquivo da fonte das legendas; as chaves
de configuração acima mais `commercial`; versões do `ffmpeg` e do `ffprobe`; chaves e
hashes de saída dos estágios anteriores `critique`, `voice`, `visuals` e `verify`.

Os arquivos de música não entram na chave. Só o caminho `audio.music_dir` entra.

## Ferramentas externas e timeouts

Todas as chamadas ao ffmpeg passam por `ctx.tool` com `tool_timeout_s` (900 s) e
encerramento do grupo de processos: uma por cena (`scene-S001`...), `concat`, `duck`
quando há música, `loudnorm1`, `loudnorm2`, depois `final` e `ebur128`. O ffprobe tem
timeout de 60 s. Falhas do ffmpeg não são repetidas. O ffmpeg precisa ter sido compilado
com libass para o filtro `ass`.

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `assemble.music` | `rule` (só quando há música) | nenhum |
| `assemble.output` | `rule` | `mm.signal_sparse` |

O estágio também define `totals.output_duration_s` no manifesto.

## Modos de falha

| Condição | Resultado |
|---|---|
| ffmpeg ou ffprobe ausente | `ToolMissingError`, exit 5 |
| A verificação de licença recusa antes do estágio | exit 3 |
| Fonte das legendas ausente | `StageFailedError`, exit 1 |
| ffmpeg termina com código diferente de zero ou estoura o timeout | `StageFailedError` com o caminho do log de stderr, exit 1 |
| Uma pós-condição falha | `StageFailedError` listando os problemas, exit 1 |

Faixas de música sem o arquivo de licença são puladas com um aviso.

## Testes

- `tests/golden/test_media_builders.py::test_scene_builders`,
  `test_audio_and_final_builders`, `test_ass_engage_and_signal` (snapshots do syrupy em
  `tests/golden/__snapshots__/`).
- `tests/unit/test_timing.py::test_chunks_partition_words`.
- `tests/integration/test_e2e.py::test_full_run_to_publish_dry_run` inspeciona
  `final.mp4` com ffprobe (lento, precisa do ffmpeg com libass). Os testes nunca calculam
  hash de vídeo renderizado.

## Critérios de aceitação

- `final.mp4` passa nas pós-condições de ffprobe e de loudness.
- As legendas são renderizadas na fonte que acompanha o projeto.
- `cmd.json` lista todos os comandos usados.

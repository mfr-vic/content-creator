# Estágio 4: voice

Módulo: `src/storyforge/stages/voice.py`; engines em `src/storyforge/tts/`. Pasta da
execução: `04_voice/`.

## Objetivo

Sintetizar a narração linha por linha, produzir tempos de palavra que continuam válidos
depois do corte de silêncio, da junção e da normalização de loudness, e escrever um único
arquivo de narração normalizado.

## Entradas

| Entrada | Uso |
|---|---|
| `03_critique/script.json` (ou `02_script/script.json`, se não existir) | Linhas, voz, velocidade |
| `00_prepare/brief.json` | Duração alvo, para o aviso de duração |
| Cache de TTS entre execuções | `<cas_dir or user cache>/storyforge/tts/<key>.wav` e `.json` |

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `L001.wav`, `L002.wav`, ... | Áudio de cada linha já cortado, 24 kHz mono 16 bits |
| `timings.json` | Lista de `WordTiming`: `line_id`, `index`, `word`, `start_s`, `end_s` |
| `voice.wav` | Narração completa depois do loudnorm em duas passagens, 48 kHz estéreo `pcm_s16le` |

## Chaves de configuração

O grupo `tts` inteiro (engine, voz, velocidade, `lang_code`, `pause_within_beat_ms` 200,
`pause_section_ms` 500, `trim_threshold_db` -50, `aligner`, `min_match_ratio` 0.9,
`voicestudio`), o grupo `audio` inteiro, `script.duration_tolerance`. As durações das
pausas e `min_match_ratio` são valores propostos.

## Algoritmo

1. Falha com exit 5 se `ffmpeg` não está no `PATH`.
2. Para cada linha, consulta o cache entre execuções pelo SHA-256 de
   `(text, voice, speed, engine name, engine version, lang_code)`. Se não encontra,
   sintetiza; reamostra para 24 kHz se a engine devolve outra taxa; grava o WAV e a lista
   de palavras.
3. Corta o silêncio inicial e final abaixo de `trim_threshold_db` (20 ms são mantidos) e
   subtrai a duração removida do início de todos os tempos nativos de palavra.
4. Calcula o tempo das palavras exibidas:
   - quando a engine fornece tempos (Kokoro com `lang_code` `a` ou `b`, a engine fake),
     eles são reconciliados com as palavras exibidas (`tts/align.py`);
   - caso contrário, `aligner: faster-whisper` transcreve a linha cortada e reconcilia;
   - `aligner: ctc` falha (os pesos são só para pesquisa e não há adaptador);
   - `aligner: native` sem tempos da engine usa uma estimativa proporcional ao número de
     caracteres e emite um aviso.
5. Se a taxa de correspondência fica abaixo de `min_match_ratio`, sintetiza a linha de
   novo uma vez, ignorando o cache, e depois falha.
6. Junta as linhas com silêncios de duração conhecida: `pause_within_beat_ms` dentro de
   um beat, `pause_section_ms` na troca de beat. Soma o deslocamento acumulado a cada
   palavra.
7. Confere os invariantes: inícios não decrescentes, `start <= end`, nenhuma palavra
   depois do fim do áudio.
8. Roda o `loudnorm` em duas passagens (`audio.target_lufs` -14, `true_peak_db` -1.5,
   `lra` 11) sobre a narração já unida. Se a segunda passagem não for `linear`, emite um
   aviso.
9. Escreve `timings.json`; emite um aviso se o total estiver fora de
   `script.duration_tolerance` do alvo; registra `voice.engine`.

## Componentes da chave de cache

Versão do código `1`; `03_critique/script.json` e `00_prepare/brief.json`; as chaves de
configuração acima mais `commercial`; versão da ferramenta: primeira linha de
`ffmpeg -version`; chaves e hashes de saída dos estágios anteriores `prepare` e
`critique`. Sem prompts e sem modelo.

A versão do pacote de TTS não entra na chave do estágio. Ela entra na chave de cache de
cada linha.

## Ferramentas externas e timeouts

| Ferramenta | Chamada | Timeout |
|---|---|---|
| ffmpeg | `loudnorm1` (medição), `loudnorm2` (aplicação, `-ar 48000`) | `tool_timeout_s` (900 s); o grupo de processos é encerrado quando o tempo acaba |
| Kokoro | no próprio processo | nenhum |
| VoiceStudio | HTTP para `tts.voicestudio.url` | 660 s |
| faster-whisper | no próprio processo, modelo `small` em CPU | nenhum |

Os logs vão para `logs/voice.ffmpeg.<label>.<n>.stderr.log`.

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `voice.engine` | `config` | nenhum |

`config` indica que a escolha vem direto das configurações, sem passar por uma regra ou
por um modelo.

## Modos de falha

| Condição | Resultado |
|---|---|
| ffmpeg fora do `PATH` | `ToolMissingError`, exit 5 |
| Uma linha é sintetizada como silêncio | `StageFailedError`, exit 1 |
| Taxa de correspondência abaixo do limite duas vezes | `StageFailedError` com o nome da linha, exit 1 |
| `aligner: ctc` com uma engine sem tempos | `StageFailedError`, exit 1 |
| Invariantes de tempo violados | `StageFailedError` com até cinco problemas, exit 1 |
| ffmpeg termina com código diferente de zero ou estoura o timeout | `ToolError` encapsulado em `StageFailedError` com o caminho do log, exit 1 |
| Kokoro não instalado | `RuntimeError` citando `uv sync --extra tts-kokoro`, exit 1 |
| Voz clonada do VoiceStudio sem `consent_ref` | `VoiceRefusedError`, exit 1 |

## Testes

- `tests/unit/test_timing.py`: tempo proporcional, reconciliação de números e lacunas,
  ajuste monotônico, deslocamento exato do início depois do corte, deslocamento de
  palavras do TTS fake, `check_invariants`.
- `tests/golden/test_media_builders.py::test_audio_and_final_builders` guarda snapshots
  das linhas de comando do loudnorm.
- `tests/integration/test_e2e.py::test_missing_ffmpeg_exits_5`.

## Critérios de aceitação

- `timings.json` satisfaz os três invariantes.
- `voice.wav` é 48 kHz `pcm_s16le` (conferido de novo pelo [verify](verify.md)).
- Uma execução repetida com as mesmas linhas encontra todas elas no cache entre
  execuções.

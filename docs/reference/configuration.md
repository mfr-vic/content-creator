# Referência de configuração

A definição fica em `src/storyforge/settings.py`. O JSON Schema é exportado para
`schemas/settings.schema.json`.

## Fontes e precedência

Da maior para a menor:

1. Argumentos de inicialização. A CLI passa `--llm`, `--tts` e
   `--commercial/--non-commercial` por aqui.
2. Variáveis de ambiente com o prefixo `STORYFORGE_` e `__` entre os níveis, por exemplo
   `STORYFORGE_LLM__SCRIPT_MODEL=claude-sonnet-5-5` ou `STORYFORGE_COMMERCIAL=true`.
3. O `.env` do diretório de trabalho.
4. O arquivo YAML: `config/storyforge.yaml`, ou o arquivo passado com `-c/--config`. Se o
   arquivo não existe, essa camada fica vazia.
5. O diretório de segredos do pydantic-settings.
6. Os valores padrão abaixo.

Chaves desconhecidas no nível raiz são ignoradas (`extra="ignore"`). Chaves desconhecidas
dentro de um grupo são rejeitadas (`extra="forbid"`).

A configuração resolvida, sem segredos, é gravada em `runs/<id>/config.snapshot.yaml` e o
hash dela vai para `manifest.config_sha256`. A chave de cache de cada estágio inclui só as
chaves que aquele estágio lê; veja as páginas dos estágios.

## Coluna Status

| Valor | Significado |
|---|---|
| proposed | Padrão de projeto sem fonte citada. Mantenha na configuração e calibre. |
| open | Questão em aberto, sem valor de referência. |
| fact | Valor de plataforma ou de formato com fonte, ou constante técnica. |
| unread | Definido em `settings.py`, mas nenhum código lê. |
| (vazio) | Escolha de implementação. |

## Nível raiz

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `commercial` | `false` | | Com `true`, o gate de licença recusa componentes não comerciais ou não verificados. Fixado por execução na criação. |
| `runs_dir` | `runs` | | Coloque fora do repositório se você habilitar agent skills ([segurança](../explanation/security.md)) |
| `max_parallel` | `2` | unread | |
| `max_cost_usd` | `2.0` | proposed | Teto de gasto com LLM por execução, verificado antes de cada chamada |
| `tool_timeout_s` | `900.0` | | Timeout padrão de toda ferramenta externa executada por `ctx.tool` |
| `principles_dir` | `principles` | | |
| `prompts_dir` | `prompts` | | |
| `components_file` | `config/components.yaml` | | Registro de licenças |
| `cas_dir` | `null` | | Cache entre execuções; `null` equivale a `platformdirs.user_cache_dir("storyforge")` |

## llm

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `provider` | `anthropic` | | `anthropic`, `fake` (demonstração offline), `fixture` (respostas gravadas), `ollama` |
| `ideate_model` | `claude-sonnet-5-5` | proposed | Usado por prepare e ideate |
| `script_model` | `claude-opus-5-5` | proposed | Usado por script, e por critique nas revisões |
| `critique_model` | `claude-haiku-5-5` | proposed | Juízes |
| `arbitration_model` | `claude-opus-5-5` | unread | Não há passo de arbitragem |
| `ideate_effort` | `medium` | proposed | |
| `script_effort` | `high` | proposed | |
| `critique_effort` | `medium` | proposed | |
| `effort` | `high` | unread | |
| `max_tokens` | `8000` | | Dobrado uma vez quando a resposta para em `max_tokens` |
| `refusal_fallback` | `true` | | Beta de fallback de recusa no servidor para Opus 5.5 e Sonnet 5.5 |
| `fixtures_dir` | `tests/fixtures/llm` | | Onde o provedor fixture lê e onde a gravação escreve |
| `record` | `false` | | Com `true`, grava cada resposta validada como fixture ([guia](../how-to/record-llm-fixtures.md)) |
| `ollama_base_url` | `http://127.0.0.1:11434/v1` | | |

## tts

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `engine` | `kokoro` | | `kokoro`, `voicestudio`, `fake` |
| `voice` | `af_heart` | | Id da voz do Kokoro |
| `speed` | `1.0` | | |
| `lang_code` | `a` | | Idioma do Kokoro; tempos de palavra nativos só para `a` e `b` |
| `pause_within_beat_ms` | `200` | proposed | Faixa de 150 a 250 ms, convenção sem fonte |
| `pause_section_ms` | `500` | proposed | Faixa de 400 a 600 ms |
| `trim_threshold_db` | `-50.0` | | Limiar de silêncio para o corte |
| `aligner` | `native` | | `native`, `faster-whisper`, `ctc` (só para pesquisa; falha) |
| `min_match_ratio` | `0.9` | proposed | Abaixo disso, a linha é sintetizada de novo uma vez |

### tts.voicestudio

| Chave | Padrão | Notas |
|---|---|---|
| `url` | `http://127.0.0.1:3900` | |
| `model` | `tts-1` | |
| `engine_component` | `voicestudio-omnivoice` | Id do registro avaliado pelo gate (CC-BY-NC) |
| `voice` | `default` | |
| `clone` | `false` | |
| `consent_ref` | `null` | Obrigatório quando `clone` é true |

## visuals

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `routes` | `[stock_video, stock_photo, title_card]` | proposed | Tentadas em ordem para cada cena; também `test`, `gameplay`, `gbro`, `opuscar`, `onetake` |
| `stock_video_providers` | `[pexels, pixabay]` | proposed | |
| `stock_photo_providers` | `[pexels, pixabay]` | proposed | |
| `gameplay_dir` | `null` | | Pasta de clipes com arquivos `.licence.yaml` ao lado |
| `max_download_mb` | `200` | | Por arquivo |
| `max_source_duration_s` | `1800` | unread | |
| `search_cache_hours` | `24` | proposed | Validade do cache de busca |
| `agent_budget_usd` | `2.0` | unread | Previsto para as rotas de agent skill |
| `agent_timeout_s` | `3600` | unread | Idem |
| `title_card_colors` | `[0x1d3557, 0x457b9d, 0xe63946, 0x2a9d8f]` | | |

## captions

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `mode` | `engage` | proposed | `engage` (palavra por palavra) ou `signal` (só termos-chave) |
| `max_words` | `3` | proposed | Blocos de 2 a 5 palavras |
| `max_chars` | `18` | | |
| `max_gap_s` | `0.6` | | Uma pausa maior abre um bloco novo |
| `font_name` | `Montserrat ExtraBold` | | |
| `font_file` | `assets/fonts/Montserrat-ExtraBold.ttf` | | OFL-1.1; entra na chave de cache do assemble |
| `font_size` | `84` | | |
| `outline` | `6` | | |
| `shadow` | `2` | | |
| `y` | `1250` | proposed | Faixa aproximada de y 1150 a 1400 |
| `margin_x` | `120` | proposed | Linha de 840 px centralizada em x = 540 |
| `highlight_bgr` | `00E5FF` | | Cor ASS da palavra ativa |
| `pop` | `true` | | Animação curta de escala na palavra ativa |

## safe_zone

Em coordenadas de 1080x1920. São valores propostos a partir de estimativas de terceiros;
nenhuma plataforma publica números oficiais.

| Chave | Padrão |
|---|---|
| `top` | `260` |
| `bottom` | `1500` |
| `left` | `60` |
| `right` | `960` |

## audio

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `target_lufs` | `-14.0` | proposed | Não há alvo oficial de loudness para Shorts, Reels ou TikTok |
| `true_peak_db` | `-1.5` | proposed | |
| `lra` | `11.0` | | |
| `tolerance_lu` | `1.0` | proposed | Fora dessa margem, verify e assemble falham |
| `music_dir` | `null` | | Faixas com arquivos `.licence.yaml` ao lado ([guia](../how-to/music.md)) |
| `music_gain_db` | `-15.0` | proposed | Trilha de 12 a 18 dB abaixo da voz |

## video

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `width` | `1080` | fact | Um formato master para as três plataformas |
| `height` | `1920` | fact | |
| `fps` | `30` | | |
| `crf` | `18` | | |
| `preset` | `slow` | | |
| `maxrate` | `12M` | | |
| `bufsize` | `24M` | | |
| `duration_tolerance_s` | `0.5` | | `final.mp4` em relação à narração |
| `max_duration_s` | `180.0` | fact | Limite do YouTube Shorts |

## variation

| Chave | Padrão | Status |
|---|---|---|
| `window` | `10` | proposed |
| `max_reuse` | `{style: 3, arc: 4, template: 3, hook_archetype: 3}` | proposed |

## ideate

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `n_directions` | `8` | proposed | Faixa de 8 a 12 |
| `ideas_per_direction` | `2` | proposed | |
| `novelty_min` | `0.25` | proposed | Em relação à ideia padrão; calibrado para uso sem embedder |
| `pool_min_distance` | `0.15` | proposed | |
| `min_pool` | `6` | proposed | |

## script

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `words_per_minute` | `155.0` | open | Sem valor de referência |
| `duration_tolerance` | `0.25` | proposed | Fração da duração alvo |
| `default_audience` | `curious general audience, 18-45` | | |
| `default_platform` | `youtube_shorts` | | Também `tiktok`, `reels` |
| `default_duration_s` | `45.0` | | |

## critique

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `max_rounds` | `2` | open | Revisões; até `max_rounds + 1` rodadas de avaliação |
| `judge_samples` | `3` | proposed | |
| `hook_pass` | `7.0` | proposed | Só como fallback: `params.pass` de `hook.rubric_total` em `principles/hooks.yaml` tem precedência |

## verify

| Chave | Padrão | Status |
|---|---|---|
| `hook_window_s` | `3.0` | lore (o gancho de 3 segundos é folclore de quem produz) |
| `contiguity_s` | `0.5` | proposed |
| `similarity_window` | `10` | proposed |
| `similarity_max` | `0.6` | proposed |

## publish

| Chave | Padrão | Status | Notas |
|---|---|---|---|
| `platforms` | `[youtube]` | | `youtube`, `tiktok`, `instagram` |
| `privacy` | `private` | | Qualquer outro valor bloqueia o upload no YouTube |
| `dry_run` | `true` | | Nada sai da máquina enquanto isso não for `false` |
| `disclosure_default` | `true` | proposed | |
| `category_id` | `"22"` | | Valor provisório; confirme com `videoCategories.list` |
| `max_uploads_per_day` | `3` | proposed | Uploads reais somando todas as execuções em 24 horas |
| `oauth_client_file` | `null` | | JSON do cliente OAuth do YouTube |

## Segredos

Segredos são campos `SecretStr`, fora do snapshot e do manifesto. Cada um aceita o nome
convencional da variável ou a forma com `STORYFORGE_`.

| Campo | Variáveis | Lido por |
|---|---|---|
| `anthropic_api_key` | `ANTHROPIC_API_KEY`, `STORYFORGE_ANTHROPIC_API_KEY` | provedor Anthropic |
| `pexels_api_key` | `PEXELS_API_KEY`, `STORYFORGE_PEXELS_API_KEY` | rotas de stock |
| `pixabay_api_key` | `PIXABAY_API_KEY`, `STORYFORGE_PIXABAY_API_KEY` | rotas de stock |
| `gemini_api_key` | `GEMINI_API_KEY`, `STORYFORGE_GEMINI_API_KEY` | unread (a rota gbro não está implementada) |
| `omnivoice_api_key` | `OMNIVOICE_API_KEY`, `STORYFORGE_OMNIVOICE_API_KEY` | motor VoiceStudio |

O token OAuth do YouTube não é um ajuste de configuração. Ele fica no keyring do sistema
([upload no YouTube](../how-to/youtube-upload.md)).

## Valores nos YAML de principles

Alguns limiares também aparecem como `check.params` em `principles/*.yaml`. Quando o valor
existe nos dois lugares, o código não é consistente: `hook.rubric_total` usa o `pass` do
YAML antes de `critique.hook_pass`, enquanto o ideate usa `ideate.novelty_min` e
`ideate.pool_min_distance` e ignora o `min` e o `min_distance` do YAML. Ao mudar um, mude
o outro.

# Cache e manifesto

Esta página explica como o Storyforge decide se um estágio precisa rodar e o que o
manifesto registra.

## O diretório da execução

```text
runs/<run_id>/
  manifest.json          o registro da execução, regravado de forma atômica após cada estágio
  .lock                  mantido pelo processo que está rodando a execução
  config.snapshot.yaml   configuração resolvida, sem segredos
  input.json, inputs/    tema, arquivo de brief e cópias das fontes vindas da CLI
  00_prepare/ ... 08_publish/
  logs/<stage>.jsonl, logs/<stage>.<tool>.<label>.<n>.stderr.log
  llm/<call_id>.request.json, llm/<call_id>.response.json
  publish.state.json     depois de um upload real
  metrics.jsonl          depois de `storyforge metrics`
```

## A chave de cache

`Pipeline.cache_key` (`src/storyforge/pipeline/dag.py`) faz o hash de um objeto JSON
canônico com:

| Campo | Conteúdo |
|---|---|
| `stage` | Nome |
| `code_version` | `StageSpec.version`, incrementado à mão quando o código muda a saída |
| `inputs` | SHA-256 de cada arquivo declarado: entradas do repositório (principles, registro, fonte), arquivos de estágios anteriores, entradas raiz (`input.json`, `inputs/`) |
| `config` | Só as chaves de configuração que o estágio declara, mais `commercial`, mais o hash da aprovação no publish |
| `prompts` | SHA-256 do template de cada prompt declarado e do system prompt dele |
| `model` | Os ids de modelo configurados para o estágio, separados por vírgula |
| `tools` | Primeira linha de `<tool> -version` para cada ferramenta declarada, ou `missing` |
| `upstream` | Para cada dependência: a chave de cache e os hashes de saída dela |

Regras de determinismo: o hash é do conteúdo, nunca de caminhos ou datas de modificação;
JSON com chaves ordenadas e sem espaços; floats arredondados para 6 casas; texto
normalizado em NFC com `\n`; sem timestamps, hostnames ou segredos.

Como a chave inclui os hashes de saída das dependências, um `--force` que produz saída
diferente invalida os estágios seguintes, e um que produz saída idêntica não invalida.

## O contrato do estágio

1. Toda dependência precisa estar em `succeeded` ou `cached`, senão o estágio falha.
2. Antes de `assemble` e de `publish`, o gate de licença roda de novo, agora também sobre
   os assets.
3. A chave é calculada. Se o registro diz `succeeded` ou `cached` com a mesma chave, e toda
   saída registrada existe com o hash registrado, o estágio é marcado como `cached` e para
   por aí.
4. Caso contrário, o estágio é marcado como `running` e escreve em `NN_stage.tmp-<pid>/`.
   Em caso de sucesso, a pasta antiga é substituída com `os.replace`, cada arquivo de saída
   recebe seu hash e o manifesto é salvo.
5. Em caso de falha, a pasta temporária vai para `NN_stage.failed/` para inspeção (nunca
   entra no cache) e o estágio fica como `failed`, com o erro.

Uma queda no meio deixa a pasta antiga completa do estágio ou nenhuma. O `os.replace` só é
atômico dentro de um mesmo sistema de arquivos, então mantenha o `runs_dir` em uma única
montagem.

## O que não entra na chave

Algumas entradas são lidas mas não entram no hash:

| Estágio | Fora da chave |
|---|---|
| ideate | execuções anteriores (janela de variação, arquivo de novidade) |
| voice | a versão do pacote de TTS (ela está na chave de cache por linha) |
| visuals | resultados de busca de stock, presença de chave de API, conteúdo de `gameplay_dir` |
| verify | execuções anteriores usadas em `similarity.recent` |
| assemble | conteúdo dos arquivos de música |

Use `--force <stage>` quando uma delas mudar e você quiser que o estágio rode de novo.

## O cache entre execuções

Resultados puros e caros são compartilhados entre execuções em `cas_dir`, ou no diretório
de cache do usuário da plataforma:

| Pasta | Conteúdo | Chave |
|---|---|---|
| `tts/` | Áudio de cada linha e tempos das palavras | texto, voz, velocidade, nome e versão do motor, idioma |
| `stock-search/` | Respostas de busca, por `search_cache_hours` | URL e parâmetros públicos |
| `stock-files/` | Arquivos baixados | URL de download |

Os arquivos são sempre copiados para dentro da execução, então a pasta de uma execução é
autossuficiente.

## O que o manifesto registra

- Metadados da execução: versão do schema (1), id da execução, horário de criação, versão
  do storyforge, commit do git, `commercial`, `config_sha256`, `prices_as_of`, tema.
- `components`: o id de cada componente avaliado pelo gate de licença, com sua licença.
- `environment`: versão do Python, plataforma, versão do storyforge, linha de versão do
  ffmpeg, SHA-256 do `uv.lock`.
- Por estágio: status, chave de cache, horário de início e de fim, duração, tentativas,
  hashes de entrada e de saída, decisões, registros das chamadas de LLM, execuções de
  ferramentas (argv, cwd, código de saída, flag de timeout, duração, caminho do log, versão
  da ferramenta), avisos, erro.
- `approval`: aprovador, horário, SHA-256 do `final.mp4`, nota.
- `totals`: tempo de relógio dos estágios que rodaram de fato, custo de LLM, custo de
  agente, tokens de entrada e de saída, tempo em ferramentas externas, duração da saída.

Todo valor em dólar é uma estimativa calculada a partir de
`src/storyforge/llm/prices.yaml`. O que vale é a fatura.

## Decisões

Uma `Decision` tem `id` (como `script.template`), `stage`, `choice`, `alternatives`,
`rationale`, `principle_refs`, `decided_by` (`llm`, `rule`, `config` ou `human`) e um
`confidence` opcional. O `storyforge approve` imprime todas as decisões antes de pedir a
aprovação.

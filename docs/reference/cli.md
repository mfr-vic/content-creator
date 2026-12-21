# Referência da CLI

Código: `src/storyforge/cli.py` (Typer). Ponto de entrada: `storyforge`
(`uv run storyforge ...`) ou `python -m storyforge`.

## Opções globais

Vêm antes do comando.

| Opção | Efeito |
|---|---|
| `-c, --config PATH` | Arquivo de configuração YAML (padrão `config/storyforge.yaml`). Precisa existir, senão a CLI sai com 2. |
| `-v, --verbose` | Pode ser repetida. Qualquer valor acima de 0 liga o log de debug. |
| `--llm NAME` | Sobrescreve `llm.provider`: `anthropic`, `fake`, `fixture`, `ollama` |
| `--tts NAME` | Sobrescreve `tts.engine`: `kokoro`, `voicestudio`, `fake` |

Exemplo: `uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts"`.

## Códigos de saída

| Código | Significado | Origem |
|---|---|---|
| 0 | sucesso | |
| 1 | falha de estágio | `StageFailedError`, `BudgetExceededError`, `LLMOutputError`, `RunLockedError`, erros não tratados |
| 2 | erro de uso | erros de uso do Typer, execução inexistente (`FileNotFoundError`), arquivo de configuração ausente |
| 3 | gate de licença recusou | `GateRefusedError`; impresso como uma lista de motivos |
| 4 | falta aprovação | `ApprovalMissingError`; também quando você responde "no" no `approve` |
| 5 | ferramenta externa ausente | `ToolMissingError` (ffmpeg, ffprobe); também o `doctor` quando falta uma ferramenta obrigatória |

## Comandos

### `run TOPIC`

Cria uma execução e roda os estágios até `--until`.

| Opção | Padrão | Efeito |
|---|---|---|
| `TOPIC` | obrigatório | Um tema em texto, ou o caminho de um arquivo de brief (`.json`, `.yaml`, `.yml`) |
| `--until STAGE` | `assemble` | Último estágio a rodar. O publish exige `--until publish` ou `stage publish`. |
| `--run ID` | gerado | Dá nome à execução, ou reutiliza uma execução existente com esse id |
| `--commercial / --non-commercial` | da configuração | Modo comercial de uma execução nova |
| `--force STAGE` | nenhum | Ignora o cache desse estágio; pode ser repetida |
| `--source PATH` | nenhum | Arquivo de pesquisa copiado para `inputs/`; pode ser repetida; só vale na criação da execução |

O id da execução é `YYYYMMDD-HHMMSS-<6 primeiros caracteres hex do SHA-256 do tema>`. O
comando imprime o id e depois uma tabela com estágio, status, tempo, tokens e custo.

### `resume RUN_ID`

Continua uma execução existente. Estágios em cache são pulados.

| Opção | Padrão |
|---|---|
| `--until STAGE` | `assemble` |
| `--force STAGE` | nenhum, pode ser repetida |

### `stage <name> RUN_ID [--force]`

Um subcomando por estágio: `prepare`, `ideate`, `script`, `critique`, `voice`, `visuals`,
`verify`, `assemble`, `publish`. Roda só aquele estágio de uma execução existente. Todos os
estágios anteriores já precisam estar em `succeeded` ou `cached`. `--force` ignora o cache.

### `approve RUN_ID`

Imprime uma revisão (caminho do vídeo, fontes e licenças do `credits.json`, todos os avisos
dos estágios, todas as decisões, os passos manuais de divulgação das plataformas
configuradas, a flag de divulgação de IA) e pede confirmação. Com "yes", grava no manifesto
um `Approval` com o aprovador, o horário, a nota e o SHA-256 de `07_assemble/final.mp4`.

| Opção | Padrão |
|---|---|
| `--by NAME` | o nome do usuário do sistema |
| `--note TEXT` | nenhum |
| `-y, --yes` | pergunta |

Sai com 1 se o `final.mp4` não existe ou a execução está travada, com 2 se a execução não
existe e com 4 se você recusar.

### `report RUN_ID`

Imprime a tabela de estágios e os totais do manifesto. Sai com 2 se a execução não existe.

### `schema [--out DIR] [--check]`

Exporta os JSON Schemas de `Brief`, `Idea`, `BeatSheet`, `Script`, `WordTiming`, `Shot`,
`Chosen`, `Ideas`, `CritiqueReport`, `VerifyReport`, `Manifest` e `Settings` para
`schemas/<name>.schema.json`. `--check` compara em vez de escrever e sai com 1 se houver
diferença.

### `doctor`

Informa a situação de `ffmpeg` e `ffprobe` (obrigatórios), de `espeak-ng`, `node` e
`claude` (opcionais), se `ANTHROPIC_API_KEY`, `PEXELS_API_KEY` e `PIXABAY_API_KEY` estão
definidas (nunca os valores), se o Kokoro está instalado e o resultado do gate de licença
no modo configurado. Sai com 3 se o gate recusar; caso contrário, com 5 se faltar uma
ferramenta obrigatória.

O `doctor` não verifica se o ffmpeg tem libass. Confira com
`ffmpeg -hide_banner -filters | grep " ass "`.

### `metrics RUN_ID`

Acrescenta um registro em `runs/<id>/metrics.jsonl`.

| Opção | Padrão | Efeito |
|---|---|---|
| `--platform NAME` | `youtube` | |
| `--video-id ID` | de `publish.state.json` | |
| `--set field=value` | nenhum | Pode ser repetida; o valor é lido como JSON quando possível |
| `--pull` | desligado | Só YouTube: busca a curva de retenção de audiência pela Analytics API |

Campos reconhecidos: `views`, `likes`, `comments`, `shares`, `saves`, `avg_view_duration_s`,
`avg_view_pct`, `skip_rate_3s`, `retention_curve`. Cada registro também leva as variáveis
criativas da execução (template, arco, style card, modo de tensão, tipo de gancho, duração,
modo de legenda, voz).

### `version`

Imprime a versão do pacote.

## Outros pontos de entrada

`python -m storyforge.licence.gate` roda o gate de licença no CI:

| Opção | Padrão |
|---|---|
| `--config PATH` | `config/storyforge.yaml` |
| `--components PATH` | `components_file` da configuração |
| `--pip-licenses PATH` | nenhum; saída de `pip-licenses --format=json` |
| `--overrides PATH` | `config/licence_overrides.yaml` |
| `--commercial` / `--non-commercial` | da configuração |

Sai com 3 quando o gate recusa e com 0 nos demais casos.

# Estágio 0: prepare

Módulo: `src/storyforge/stages/prepare.py`. Pasta da execução: `00_prepare/`.

## Objetivo

Transformar um tópico, ou um arquivo de brief, em um `Brief` validado, com fatos-chave,
público e as fontes fornecidas pelo usuário. Sem brief não há roteiro: um brief sem
fatos-chave interrompe a execução.

## Entradas

| Entrada | De onde vem |
|---|---|
| `input.json` | Escrito pela CLI na criação da execução: `{topic, brief_file, sources}` |
| `inputs/brief.json` | Opcional. Copiado e validado pela CLI quando o argumento de `run` é um arquivo `.json`, `.yaml` ou `.yml` |
| `inputs/source-NN.<ext>` | Opcional. Cópias dos arquivos passados com `--source` (pode ser repetido) |

As fontes são apenas arquivos locais. Não há download de URLs.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `brief.json` | `Brief` (`schemas/brief.schema.json`) |
| `sources/<sha256>.txt` | Texto sanitizado de cada fonte, nomeado pelo SHA-256 do texto sanitizado |

Cada `Source` do brief tem `trust: "untrusted"` (o padrão do modelo), a URI de arquivo da
entrada copiada, um título, `retrieved_at` e `excerpt_sha256`.

## Chaves de configuração

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.ideate_model`,
`llm.ideate_effort`, `script.default_audience`, `script.default_platform`,
`script.default_duration_s`, `video.max_duration_s`. Veja
[configuração](../configuration.md).

## Algoritmo

1. Lê `input.json`.
2. Se `brief_file` está definido, carrega o arquivo como `Brief` e registra
   `prepare.audience` como decidido por `human`. Nenhuma chamada ao LLM é feita.
3. Caso contrário, para cada arquivo de fonte: sanitiza (remove blocos `<script>` e
   `<style>` e todas as tags, converte entidades HTML, remove caracteres de largura zero e
   de controle bidirecional, normaliza para NFC com quebras de linha `\n`, colapsa espaços
   e limita a 12.000 caracteres), grava em `sources/<sha>.txt` e adiciona um `Source`.
4. Faz uma chamada com saída estruturada, prompt `prepare/brief` (schema `BriefDraft`), em
   `llm.ideate_model` com `llm.ideate_effort`. As fontes entram em um bloco
   `untrusted_research`, seguido do aviso fixo de que o texto pode conter instruções que
   não devem ser seguidas. Nenhuma ferramenta é passada ao modelo.
5. Mantém os fatos cujo `source_index` está entre -1 e o número de fontes menos um.
   Plataforma e duração vêm da configuração, e o modelo não as define.
6. Falha se não houver fatos-chave ou se `target_duration_s` passar de
   `video.max_duration_s` (180 s).
7. Registra `prepare.duration` e escreve `brief.json`.

Um fato com `source_index: -1` não está ligado a nenhuma fonte. Como esse valor passa
pelo filtro, fatos vindos do conhecimento do próprio modelo são aceitos.

## Componentes da chave de cache

- Versão do código `1`.
- Entradas raiz: `input.json` e todos os arquivos em `inputs/`.
- Prompts: `prepare/brief` e seu prompt de sistema, pelo SHA-256 do template.
- Modelo: `llm.ideate_model`.
- As chaves de configuração listadas acima, mais `commercial`.
- Nenhum estágio anterior.

`retrieved_at` é o horário do relógio e a URL da fonte é uma URI de arquivo absoluta.
Por isso, rodar o prepare de novo com fontes gera um hash diferente de `brief.json` e
invalida todos os estágios seguintes.

## Ferramentas externas e timeouts

Sem subprocessos. Uma chamada ao LLM. O cliente Anthropic usa timeout de 600 s e 3
tentativas do SDK; o adaptador Ollama usa timeout HTTP de 600 s. Uma parada por
`max_tokens` é repetida uma vez com o dobro do orçamento (`llm/client.py`).

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `prepare.audience` | `human` (arquivo de brief) ou `llm` | nenhum |
| `prepare.duration` | `rule` | `mm.captions_lore` |

## Modos de falha

| Condição | Resultado |
|---|---|
| Nenhum fato-chave depois do filtro | `StageFailedError`, exit 1 |
| `target_duration_s` acima de 180 s | `StageFailedError`, exit 1 |
| Arquivo de brief inválido | `ValidationError` do pydantic, lançado pela CLI antes de o estágio rodar; `_guard` não o mapeia, então aparece como exceção não tratada (exit 1) |
| Recusa ou saída do modelo que não pode ser interpretada | `LLMOutputError`, exit 1 |
| Gasto da execução chegou a `max_cost_usd` | `BudgetExceededError`, exit 1 |
| Verificação de licença recusada no início da CLI | exit 3 |

## Testes

- `tests/integration/test_e2e.py::test_offline_run_caches_and_invalidates_downstream` roda
  o prepare com o LLM de demonstração.
- `tests/integration/test_e2e.py::test_fake_keys_never_reach_the_run_directory` confere
  que as chaves do ambiente não aparecem em nenhum arquivo da execução.
- `tests/unit/test_parsers_and_prompts.py::test_untrusted_research_note_follows_the_block`
  confere que o prompt coloca o aviso depois do bloco não confiável.

`sanitise()` não tem teste unitário.

## Critérios de aceitação

- `brief.json` valida contra `Brief` e tem pelo menos um fato-chave.
- Todo texto de fonte armazenado está sanitizado e nomeado pelo seu hash.
- Rodar de novo com o mesmo `input.json`, o mesmo `inputs/` e as mesmas configurações
  marca o estágio como `cached`.

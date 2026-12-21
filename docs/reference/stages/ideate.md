# Estágio 1: ideate

Módulo: `src/storyforge/stages/ideate.py`. Pasta da execução: `01_ideate/`.

## Objetivo

Gerar vários ângulos candidatos para o brief, pontuar novidade e utilidade em separado,
remover estruturas usadas demais e escolher uma ideia junto com o template, o arco, o modo
de tensão, o cartão de estilo e o modo de ideação que o roteiro vai usar (gerar e depois
selecionar).

## Entradas

| Entrada | Uso |
|---|---|
| `00_prepare/brief.json` | O brief |
| `principles/*.yaml`, `principles/styles/`, `principles/lexicons/` | Templates, arcos, modos de tensão, cartões de estilo, regras de criatividade, léxico `concrete` |
| Execuções anteriores em `runs_dir` | `01_ideate/chosen.json` de até 50 execuções anteriores (arquivo de novidade) e das últimas `variation.window` execuções (orçamento de variação) |

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `ideas.json` | `Ideas`: direções, o texto da ideia padrão, todas as ideias pontuadas, ids descartados, estatísticas do conjunto, nome do embedder, resultados das regras de criatividade |
| `chosen.json` | `Chosen`: a ideia, `template`, `arc`, `tension_mode`, `style_card`, `mode`, `transformed_rule`, `constraint`, `banned_words` |

## Chaves de configuração

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.ideate_model`,
`llm.ideate_effort`, o grupo `ideate` inteiro (`n_directions` 8, `ideas_per_direction` 2,
`novelty_min` 0.25, `pool_min_distance` 0.15, `min_pool` 6), o grupo `variation` inteiro
(`window` 10, `max_reuse`), `script.words_per_minute`.

`USEFULNESS_MIN = 5.0` é uma constante do módulo e não pode ser configurada.

## Algoritmo

1. `ideate/directions`: uma chamada devolve até `n_directions` direções.
2. Para cada direção, `ideate/generate` em uma chamada própria, sem contexto
   compartilhado. Os operadores se alternam entre `explore`, `combine` (segundo domínio
   tirado de uma lista fixa de 12, por hash), `remote` (proíbe até três palavras do
   tópico), `constraint` (um objeto de uma lista fixa de 12) e `transform`; `explore` e
   `transform` ficam dentro de um único estilo.
3. `ideate/default_idea`: uma ideia de prompt simples para o tópico, que serve de base
   para medir novidade.
4. Gera o embedding de cada ideia com `HashingEmbedder` (`hashing-bow-512`, um saco de
   palavras e bigramas com hash; as distâncias não são calibradas). Descarta
   quase-duplicatas mais próximas que `pool_min_distance`.
5. Se sobrarem menos de `min_pool` ideias, emite um aviso, gera mais uma vez com o dobro
   de direções e falha se o conjunto continuar pequeno.
6. `ideate/judge`: uma chamada pontua utilidade e adequação (0 a 10, com limite) e dá uma
   justificativa. A nota é `(usefulness + fit) / 2`. A novidade gravada é
   `1 - max cosine` contra a ideia padrão e o arquivo; o limite de descarte `novelty_min`
   é aplicado só contra a ideia padrão.
7. Orçamento de variação: conta estilo, arco, template e arquétipo de gancho na janela e
   registra o estado. Ideias cujo arquétipo de gancho está no teto são removidas.
8. Ideias elegíveis: não descartadas, utilidade de pelo menos 5, arquétipo abaixo do
   teto. Ordena por nota, depois novidade, depois id, e fica com a primeira.
9. Escolhe a estrutura: os templates cujos limites de duração cabem no brief e, entre
   eles, o menos usado abaixo do teto; o arco menos usado cujo `min_beats` o template
   consegue expressar; um modo de tensão escolhido por hash entre os que o template
   aceita (`suspense`, `curiosity`, `surprise` para templates de história, `curiosity` ou
   `none` nos demais); o cartão de estilo menos usado. Para uma ideia `transform`, uma
   regra rígida do cartão de estilo é retirada e registrada como
   `transformed_rule: "drop:<rule>"`.
10. Calcula as contagens do conjunto (fluência, flexibilidade, originalidade, elaboração)
    e os resultados das regras de criatividade, escreve os dois arquivos e falha se uma
    regra `reject` falhou.

Quase-duplicatas são descartadas e nenhuma ideia é gerada para substituí-las.

Para template, arco e estilo, quando todas as opções estão acima do teto o orçamento volta
a considerar todas. Por isso `variation.budget` sempre passa.

## Componentes da chave de cache

Versão do código `1`; `00_prepare/brief.json`; todos os arquivos de princípios; prompts
`ideate/directions`, `ideate/generate`, `ideate/default_idea`, `ideate/judge` e seus
prompts de sistema; modelo `llm.ideate_model`; as chaves de configuração acima mais
`commercial`; chave e hashes de saída do estágio anterior `prepare`.

O histórico de execuções é lido, mas não entra na chave: um ideate em cache continua
sendo reutilizado depois de novas execuções.

## Ferramentas externas e timeouts

Sem subprocessos. Cerca de `n_directions + 3` chamadas ao LLM (11 com os padrões), mais
quando o conjunto é ampliado. Timeouts do LLM como em [prepare](prepare.md).

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `ideate.variation_window` | `rule` | `variation.budget` |
| `ideate.idea` | `llm` (com `confidence = score / 10`) | `create.two_scores`, `create.novelty_min` |
| `script.template` | `rule` | `variation.budget`, `template.beats_covered` |
| `script.arc` | `rule` | `emo.declared_arc_matches`, `variation.budget` |
| `script.tension_mode` | `rule` | `tension.<mode>`, exceto quando o modo é `none` |
| `script.style` | `rule` | `style.hard_rules`, `variation.budget` |
| `ideate.mode` | `rule` | `create.mode_recorded` |

As quatro decisões `script.*` são registradas neste estágio, que é onde são escolhidas.

## Modos de falha

| Condição | Resultado |
|---|---|
| O conjunto falha na checagem de diversidade duas vezes | `StageFailedError`, exit 1 |
| Nenhuma ideia passa em novidade, utilidade e orçamento | `StageFailedError`, exit 1 |
| Uma regra de criatividade com severidade `reject` falha | `StageFailedError`, exit 1 |
| Recusa do LLM, corte da resposta ou limite de gasto | exit 1 |

Em caso de falha, a pasta do estágio, com `ideas.json`, é mantida como
`01_ideate.failed/`; o erro fica no manifesto.

## Testes

`tests/integration/test_e2e.py::test_offline_run_caches_and_invalidates_downstream`
confere que o ideate registra decisões; `tests/unit/test_principles.py` testa os
avaliadores de regras e os rótulos. A lógica de seleção e o orçamento de variação não têm
teste unitário.

## Critérios de aceitação

- `chosen.json` aponta um template, um arco, um modo de tensão, um cartão de estilo e um
  modo que existem em `principles/`.
- `ideas.json` guarda novidade e utilidade como dois números para cada ideia, e o estado
  da janela é registrado como `ideate.variation_window`.

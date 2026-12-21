# Estágio 3: critique

Módulo: `src/storyforge/stages/critique.py`; avaliadores de regras em
`src/storyforge/principles/checks.py`. Pasta da execução: `03_critique/`.

## Objetivo

Conferir o roteiro contra a biblioteca de princípios, começando pela camada mais barata,
e revisá-lo ou gerá-lo de novo até que nenhuma regra bloqueante falhe ou o limite de
rodadas seja atingido.

## Entradas

`00_prepare/brief.json`, `01_ideate/chosen.json`, `02_script/beats.json`,
`02_script/script.json` e todos os arquivos em `principles/`.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `critique.v1.json` | `CritiqueReport`: todas as rodadas com o resultado de cada regra (id, rótulo, severidade, status, detalhe, valor, dispersão), `passed`, `final_blocking` |
| `revisions.json` | Uma entrada por revisão: rodada, ids das regras bloqueantes, ação (`revise` ou `regenerate`), título antes e depois |
| `script.r<N>.json` | O roteiro depois da rodada de revisão N |
| `script.json` | O roteiro aceito; os estágios seguintes leem este arquivo e só usam `02_script/script.json` se ele não existir |

## Chaves de configuração

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.critique_model`,
`llm.critique_effort`, `llm.script_model`, `llm.script_effort`, o grupo `critique` inteiro
(`max_rounds` 2, `judge_samples` 3, `hook_pass` 7), o grupo `script` inteiro,
`verify.hook_window_s`, `tts.voice`, `tts.speed`.

`critique.hook_pass` é só um valor de reserva: `hooks.yaml` define `params: {pass: 7}` em
`hook.rubric_total`, e o valor do YAML prevalece.

## Algoritmo

Em cada rodada:

1. Roda os juízes em `llm.critique_model` com `llm.critique_effort`, `judge_samples`
   vezes cada (prompt de sistema `system/judge`):
   `critique/hook_judge` sobre o texto do beat de gancho; `critique/payoff_nli` sobre a
   pergunta do gancho e a frase de payoff; `critique/tension_judge` e
   `critique/belief_trace` quando o modo de tensão é diferente de `none`;
   `critique/beat_valence` no máximo duas vezes; e `critique/deletion_test` uma vez. Com
   os padrões, são 15 chamadas por rodada.
2. Avalia toda regra cujo `check.kind` é `deterministic`, `descriptor` ou `llm_judge` e
   cujo `applies_when` casa (regras do tipo `ideate` são avaliadas no
   [ideate](ideate.md); regras `manual` e `doc` não são avaliadas). As regras
   determinísticas cobrem duração, cobertura e ordem dos beats, payoff literal e sua
   posição, estimativa de tempo e especificidade do gancho, frases e palavras proibidas,
   regras de Chekhov, ligações "but/so", regras rígidas e metas flexíveis de estilo,
   sinalização, estilo conversacional e negatividade. Os descritores cobrem as
   inclinações do arco narrativo e a correspondência do arco emocional. Os juízes
   alimentam a rubrica de gancho (quatro itens julgados mais a especificidade
   determinística, de 0 a 10, média das amostras com a dispersão gravada), a implicação
   do payoff, o modo de tensão, o rastro de crenças e o teste de remoção.
3. Regras bloqueantes são as que têm severidade `reject` e status `fail`.
4. Se nada bloqueia, ou se esta foi a rodada `max_rounds + 1`, para. Caso contrário:
   - se `payoff.verbatim` ou `payoff.answers_question` bloqueia, gera o roteiro de novo a
     partir de `script/draft` (no modelo de roteiro) com as falhas como feedback;
   - nos outros casos, chama `critique/revise` em `llm.script_model` com o roteiro e as
     falhas.

As checagens de arco são descritivas. Elas são puladas em roteiros com menos de 150
palavras (`arc.never_gate`) e não alimentam nenhuma previsão. As taxas por lista de
palavras usam as listas fechadas de `principles/lexicons/`, que aproximam o LIWC; nenhum
modelo spaCy, VADER ou NRC-VAD é usado.

Controles de viés dos juízes: cada linha mostrada a um juiz é limitada a 400 caracteres e
o texto de um beat a 800; os critérios são pontuados por prompts separados; várias
amostras são tiradas e a dispersão é gravada; o modelo juiz (Haiku 5.5) é diferente do
modelo de roteiro (Opus 5.5). Os dois são modelos Claude, então por padrão não há uma
segunda família de modelos nem uma checagem humana.

## Componentes da chave de cache

Versão do código `1`; as quatro entradas da execução listadas acima; todos os arquivos de
princípios; prompts `critique/hook_judge`, `critique/payoff_nli`,
`critique/deletion_test`, `critique/belief_trace`, `critique/beat_valence`,
`critique/tension_judge`, `critique/revise`, `script/draft` e seus prompts de sistema;
modelos `llm.critique_model,llm.script_model`; as chaves de configuração acima mais
`commercial`; chaves e hashes de saída dos estágios anteriores `prepare`, `ideate` e
`script`.

## Ferramentas externas e timeouts

Sem subprocessos. 15 chamadas de juiz por rodada com os padrões, mais uma chamada de
revisão por rodada revisada. Timeouts do LLM como em [prepare](prepare.md).

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `critique.result` | `rule` | o id de toda regra com status pass, warn ou fail |

Cada regra com aviso também entra nos avisos do estágio como `rule <id> warned`.

## Modos de falha

| Condição | Resultado |
|---|---|
| Regras bloqueantes continuam depois de `max_rounds` revisões | `StageFailedError` com as regras não atendidas e os detalhes, exit 1 |
| O roteiro gerado de novo tem problemas estruturais | aviso, a avaliação continua |
| Recusa do LLM, corte da resposta ou limite de gasto | exit 1 |

Em caso de falha, a pasta do estágio é mantida como `03_critique.failed/` (com
`critique.v1.json`); as regras não atendidas também ficam no erro do manifesto.

## Testes

- `tests/unit/test_checks_and_style.py` (payoff literal, "and then", ordem dos beats,
  regras rígidas, transform).
- `tests/unit/test_principles.py::test_every_checked_rule_has_an_evaluator`,
  `test_hard_rules_all_have_checkers`, `test_demo_script_passes_blocking_rules`.
- O teste de ponta a ponta mostra que mudar `llm.critique_effort` roda de novo só o
  critique.

## Critérios de aceitação

- Toda regra avaliada aparece uma vez por rodada em `critique.v1.json`, com seu rótulo.
- Um roteiro com payoff ausente ou não literal é gerado de novo, sem remendo.
- Um roteiro aprovado com avisos segue adiante, e os avisos ficam no manifesto.

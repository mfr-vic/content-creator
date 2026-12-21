# Estágio 2: script

Módulo: `src/storyforge/stages/script.py`. Pasta da execução: `02_script/`.

## Objetivo

Montar a folha de beats a partir do template escolhido e escrever as linhas de narração
seguindo o arco, o modo de tensão e o cartão de estilo escolhidos. Aqui as checagens são
só estruturais; as checagens de regras ficam no [critique](critique.md).

## Entradas

| Entrada | Uso |
|---|---|
| `00_prepare/brief.json` | Tópico, duração, fatos, hashes das fontes |
| `00_prepare/sources/<sha>.txt` | Texto de pesquisa, lido pelo hash que está no brief |
| `01_ideate/chosen.json` | Ideia, template, arco, modo de tensão, cartão de estilo, restrição, palavras proibidas |
| `principles/` | Beats do template e suas proporções, arco, definição do modo de tensão, regras e metas flexíveis do cartão de estilo |

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `beats.json` | `BeatSheet`: `idea_id`, `structure`, `arc`, `tension_mode`, beats `B1..Bn` com `function`, `name`, `target_start_s`, `target_end_s` |
| `script.v1.json` | Primeira versão (`Script`) |
| `script.v2.json` | Segunda versão, só quando a primeira falhou nas checagens estruturais |
| `script.json` | A versão aceita |

`Script` tem `title`, `lines` (`L001`...; cada uma com `beat_id`, `text`, `voice`, `speed`,
`visual_intent` e `on_screen_text` opcional), `hook_question`, `payoff_sentence`,
`style_card_id` e `transformed_rule`.

## Chaves de configuração

`llm.provider`, `llm.max_tokens`, `llm.refusal_fallback`, `llm.script_model`,
`llm.script_effort`, o grupo `script` inteiro, `tts.voice`, `tts.speed` (copiados para
cada linha).

## Algoritmo

1. Monta a folha de beats: cada beat do template recebe `share * target_duration_s`; o
   último beat termina exatamente na duração alvo.
2. Renderiza `script/draft` (prompt de sistema `system/storyteller`) com: o brief, a
   ideia, os beats com suas proporções, o arco, a definição do modo de tensão, as regras
   rígidas efetivas do cartão de estilo (com `transformed_rule` aplicada) e as metas
   flexíveis, a restrição e as palavras proibidas, um texto fixo com a rubrica de gancho,
   o texto de pesquisa dentro do bloco não confiável e
   `target_words = target_duration_s * words_per_minute / 60`.
3. Chama `llm.script_model` para obter um `ScriptDraft` e o converte em `Script`,
   descartando linhas vazias.
4. Checagens estruturais: pelo menos uma linha; todo `beat_id` existe na folha de beats;
   duração falada estimada (contagem de palavras sobre `script.words_per_minute`) dentro
   de `script.duration_tolerance` do alvo; `payoff_sentence` aparece literalmente na
   narração.
5. Se alguma falhar, emite um aviso e escreve uma nova versão, uma única vez, passando os
   problemas como `feedback`. Se a segunda versão também falhar, o estágio falha.
6. Escreve `script.json` e registra as decisões de gancho e payoff.

## Componentes da chave de cache

Versão do código `1`; `00_prepare/brief.json` e `01_ideate/chosen.json`; todos os arquivos
de princípios; prompt `script/draft` e `system/storyteller`; modelo `llm.script_model`; as
chaves de configuração acima mais `commercial`; chaves e hashes de saída dos estágios
anteriores `prepare` e `ideate`.

Os textos de fonte em `00_prepare/sources/` não são listados diretamente. Eles estão
cobertos porque `brief.json` carrega seus hashes.

## Ferramentas externas e timeouts

Sem subprocessos. Uma ou duas chamadas ao LLM. Uma parada por `max_tokens` é repetida uma
vez com o dobro do orçamento; qualquer outro motivo de parada diferente de `end_turn` faz
a chamada falhar, e uma recusa falha na hora.

Com Opus 5.5 e Sonnet 5.5, o fallback de recusa do lado do servidor pode já ter repetido
a recusa em outro modelo dentro da mesma chamada.

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `script.hook.choice` | `llm` (a primeira linha) | `hook.rubric_total`, `hook.first_3_seconds` |
| `script.payoff` | `llm` | `payoff.verbatim`, `payoff.answers_question` |

`script.template`, `script.arc`, `script.tension_mode` e `script.style` são registradas
pelo [ideate](ideate.md).

## Modos de falha

| Condição | Resultado |
|---|---|
| As duas versões falham nas checagens estruturais | `StageFailedError` listando os problemas, exit 1 |
| Recusa do LLM, corte da resposta depois de uma repetição, limite de gasto | exit 1 |
| Estágio anterior não concluído nem em cache | `StageFailedError`, exit 1 |

## Testes

- `tests/unit/test_checks_and_style.py::test_payoff_must_be_verbatim`,
  `test_beats_out_of_order_fail`, `test_hard_rules`,
  `test_transform_drops_or_inverts_one_rule`.
- `tests/unit/test_principles.py::test_template_shares_sum_to_one_and_open_on_a_hook`.
- `tests/unit/test_principles.py::test_demo_script_passes_blocking_rules`, parametrizado
  sobre todos os templates e cartões de estilo.
- O teste de ponta a ponta roda de novo só script e critique quando `llm.script_effort`
  muda.

## Critérios de aceitação

- `beats.json` cobre `[0, target_duration_s]` com os beats do template em ordem.
- `script.json` passa nas quatro checagens estruturais.
- Mudar qualquer chave do grupo `script`, ou `llm.script_model`, faz este estágio rodar de
  novo, assim como os estágios seguintes que leem suas saídas.

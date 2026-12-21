# Avaliação de prompts

Briefs e rubricas fixos para comparar versões de prompt.

| Camada | O quê | Onde roda |
|---|---|---|
| 1. Determinística | as regras de critique em `principles/` (payoff literal, beats cobertos, duração, regras rígidas de estilo) | `evals/run.py`, com qualquer provedor; no CI, com o provedor demo ou fixture |
| 2. Juízes por rubrica | rubricas ancoradas de 1 a 5 em `evals/rubrics/`, pontuadas por um juiz LLM | manualmente, com teto de gasto |
| 3. Pareada | o mesmo caso em duas versões de prompt, julgado lado a lado em ordem aleatória | manualmente |
| 4. Conferência humana | 20 a 30 itens avaliados por uma pessoa, usados para calibrar as camadas 2 e 3 | manualmente |

Para rodar a camada 1 em todos os casos:

```bash
uv run python evals/run.py --llm fake            # offline
uv run python evals/run.py --llm anthropic       # real calls: costs money
```

Os resultados vão para `evals/runs/<timestamp>/summary.json` (fora do Git). As camadas com
juiz não são automatizadas. Para rodá-las em volume, use a Message Batches API com um teto
de gasto.

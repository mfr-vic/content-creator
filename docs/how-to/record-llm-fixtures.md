# Como gravar e reproduzir fixtures de LLM

Os testes nunca chamam uma API paga. Eles usam um destes dois provedores offline:

| Provedor | Como selecionar | Comportamento |
|---|---|---|
| `fake` (demo) | `--llm fake` ou `llm.provider: fake` | Escreve uma saída determinística, que respeita as regras, só a partir das variáveis do prompt. Exercita o encanamento; o texto é simples de propósito. |
| `fixture` | `--llm fixture` ou `llm.provider: fixture` | Reproduz respostas gravadas e falha em qualquer prompt que ainda não viu. |

Use fixtures quando quiser que um teste rode com saída real de modelo e falhe quando um
prompt mudar sem regravação. O repositório não traz fixtures gravadas
(`tests/fixtures/llm/` não existe).

## Como a chave funciona

Um arquivo de fixture fica em

```text
<llm.fixtures_dir>/<prompt id with "/" replaced by "__">/<first 16 hex of the rendered prompt SHA-256>.json
```

por exemplo `tests/fixtures/llm/script__draft/3f2a9c1d0b7e4a56.json`. Ele guarda a resposta
já interpretada, em JSON. O hash é calculado sobre o prompt de usuário renderizado, depois
da normalização NFC e de quebras de linha. O prompt de sistema e o id do modelo não entram.

Como cada prompt renderizado contém saídas de etapas anteriores, um conjunto de fixtures é
uma cadeia para um tema, uma configuração e um histórico de runs.

## Gravar

Gravar chama o provedor real e custa dinheiro. Faça à mão, nunca a partir de um teste.

1. Use um diretório de runs vazio, para que o orçamento de variação não veja histórico.
   Runs anteriores mudam o template, o arco e o estilo escolhidos e, com eles, o prompt do
   roteiro.
2. Rode com a gravação ligada:

   ```bash
   export ANTHROPIC_API_KEY=...            # or set it in .env
   STORYFORGE_RUNS_DIR=/tmp/sf-record \
   STORYFORGE_LLM__RECORD=1 \
   uv run storyforge run "Why octopuses have three hearts" --until critique --run rec1
   ```

   Cada chamada estruturada que dá certo também grava sua fixture em `llm.fixtures_dir`
   (padrão `tests/fixtures/llm`). Para mudar, use `STORYFORGE_LLM__FIXTURES_DIR`.
3. Revise os arquivos antes do commit. Eles contêm só saída de modelo, sem chaves, mas
   confira se o conteúdo é algo que você quer no repositório.

`STORYFORGE_LLM__RECORD=1` funciona com qualquer provedor, incluindo `ollama` e `fake`.

## Reproduzir

Use um segundo diretório de runs vazio, com a mesma configuração e o mesmo tema:

```bash
STORYFORGE_RUNS_DIR=/tmp/sf-replay \
uv run storyforge --llm fixture run "Why octopuses have three hearts" --until critique
```

Em um teste, passe as mesmas configurações por arquivo de config ou por variáveis de
ambiente, como `tests/integration/test_e2e.py` faz com `STORYFORGE_RUNS_DIR`.

## Quando a reprodução falha

Uma fixture ausente lança `LLMOutputError` com stop reason `fixture_missing`, o id do prompt
e o caminho esperado; a CLI sai com 1. Causas comuns:

- um template de prompt mudou (toda mudança precisa ser um arquivo `.vN.j2` novo, o que
  altera o texto renderizado);
- uma configuração que chega a um prompt mudou, como `script.words_per_minute` ou a
  duração;
- o diretório de runs tinha outros runs, então o ideate escolheu outra estrutura;
- um arquivo de princípios mudou (as regras do style card e os beats do template são
  renderizados no prompt do roteiro).

Regrave a cadeia depois de qualquer um desses casos. Chamadas reproduzidas informam zero
tokens e custo zero, e o manifest mostra o modelo como `fixture-<model>` em
`response_model`.

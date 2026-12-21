# Tutorial: sua primeira execução

Este tutorial parte de um clone novo e chega a uma execução offline dos quatro estágios de
texto, depois a um vídeo de teste renderizado, a uma aprovação e a uma publicação em
dry-run. Nenhuma chave de API é necessária.

Você vai:

1. instalar o projeto com o uv;
2. rodar prepare, ideate, script e critique offline com o LLM de demonstração;
3. ler o manifesto e as pastas dos estágios;
4. renderizar um vídeo completo com o perfil de smoke test;
5. aprovar o vídeo e rodar o publish em dry-run.

## 1. Instalar

Você precisa do [uv](https://docs.astral.sh/uv/) (o CI fixa a versão 0.14.0) e do Git. O
próprio uv instala o Python 3.12.

```bash
uv python install 3.12
uv sync --locked --dev
uv run storyforge version
```

`--dev` instala as ferramentas de teste e lint, sem PyTorch nem Kokoro. O LLM de
demonstração e o motor de TTS falso dispensam os dois.

## 2. Rodar os estágios de texto offline

```bash
uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts" --until critique
```

`--llm fake` seleciona o provedor de demonstração offline, que escreve roteiros
determinísticos que passam nas regras bloqueantes. `--tts fake` seleciona o narrador falso.
Opções globais como essas vêm antes do nome do comando.

O comando imprime o id da execução (no formato `YYYYMMDD-HHMMSS-<hex>`), linhas de log de
cada estágio e de cada chamada de LLM, e uma tabela de resumo:

```text
stage      status       time s    tokens    cost $
prepare    succeeded       0.3       214    0.0000
ideate     succeeded       1.6      5390    0.0000
script     succeeded       0.5      1063    0.0000
critique   succeeded       2.2      3709    0.0000
voice      pending           -         0    0.0000
...
```

Seus tempos e o id da execução serão outros. O custo é zero porque o provedor de
demonstração não é cobrado. Dois avisos do critique, como
`rule emo.declared_arc_matches warned`, são normais: regras do tipo warn ficam registradas
e não bloqueiam.

Rode de novo com `resume` e todos os estágios saem do cache:

```bash
uv run storyforge --llm fake --tts fake resume <run-id> --until critique
```

Os quatro estágios agora aparecem como `cached`.

## 3. Ler a execução

Tudo fica em `runs/<run-id>/`:

```text
manifest.json            o registro da execução
config.snapshot.yaml     configuração resolvida, sem segredos
input.json               tema e entradas, escrito pela CLI
00_prepare/brief.json
01_ideate/ideas.json     todas as ideias, com novidade e utilidade
01_ideate/chosen.json    ideia, template, arco, modo de tensão, style card
02_script/beats.json
02_script/script.v1.json
02_script/script.json
03_critique/critique.v1.json   resultado de cada regra, por rodada
03_critique/revisions.json
03_critique/script.json        o roteiro que os estágios seguintes usam
llm/<call_id>.request.json     prompt completo de cada chamada
llm/<call_id>.response.json    resposta já validada e consumo
logs/<stage>.jsonl             log estruturado por estágio
```

Para imprimir o resumo de novo a qualquer momento:

```bash
uv run storyforge report <run-id>
```

Abra o `manifest.json` em um editor e procure:

- `commercial`, `components` (a licença de cada componente em uso) e `environment`;
- `stages.<name>.cache_key`, `inputs` e `outputs` (SHA-256 de cada arquivo);
- `stages.<name>.decisions`: cada decisão tem `id`, `choice`, `rationale`, `decided_by` e
  `principle_refs`. Na execução acima, o ideate registrou
  `script.template = hook_turn_payoff`, `script.arc`, `script.tension_mode`, `script.style`
  e `ideate.mode`; o script registrou `script.hook.choice` e `script.payoff`.
- `stages.critique.llm_calls`: 15 chamadas de juiz, com modelo, hashes dos prompts e tokens.

Um jeito curto de listar as decisões:

```bash
uv run python -c "import json,sys; m=json.load(open(sys.argv[1])); [print(d['id'], '=', d['choice']) for s in m['stages'].values() for d in s['decisions']]" runs/<run-id>/manifest.json
```

Mude um ajuste que só o critique lê e veja que só o critique roda de novo:

```bash
STORYFORGE_LLM__CRITIQUE_EFFORT=low uv run storyforge --llm fake --tts fake resume <run-id> --until critique
```

(No PowerShell, defina antes `$env:STORYFORGE_LLM__CRITIQUE_EFFORT = "low"`.)

## 4. Renderizar um vídeo completo

Os estágios de mídia precisam de `ffmpeg` e `ffprobe` no `PATH`, e o ffmpeg precisa ter
sido compilado com libass por causa do filtro de legendas. Confira:

```bash
uv run storyforge doctor
ffmpeg -hide_banner -filters | grep " ass "
```

O `doctor` avisa quando falta ffmpeg ou ffprobe (saída 5), mas não verifica a libass. O dev
container em `.devcontainer/` instala o ffmpeg do Debian e o espeak-ng.

Use o perfil de smoke test, o mesmo do teste lento de ponta a ponta.
`tests/fixtures/config_smoke.yaml` define o LLM de demonstração e o TTS falso, duração alvo
de 20 segundos, uma rodada de critique com uma amostra de juiz, a rota visual `test` (o
padrão `testsrc2` do ffmpeg, sem downloads), quadros de 108x192 com preset rápido e
publicação em dry-run para YouTube, TikTok e Instagram. O `runs_dir` dele é
`tests/_artifacts/runs`, que o Git ignora.

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml run "Why octopuses have three hearts" --run smoke1
```

O `--until` padrão é `assemble`. Quando o comando termina com sucesso, você tem
`tests/_artifacts/runs/smoke1/07_assemble/final.mp4`, além de `subtitles.ass`,
`subtitles.srt` e `cmd.json`, e o `06_verify/report.json` com `passed: true`.

No Windows, instale o ffmpeg com `winget install Gyan.FFmpeg` (a build completa inclui a
libass) e abra um terminal novo para que ele entre no `PATH`. No padrão de 1080x1920 com
`preset: slow`, montar um vídeo de 40 segundos leva alguns minutos.

## 5. Aprovar e publicar (dry-run)

O publish recusa qualquer arquivo que não tenha sido aprovado:

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml stage publish smoke1   # exit 4
```

Revise e aprove. A revisão lista as fontes, todos os avisos, todas as decisões e os passos
manuais de divulgação. Responda `y` ou passe `--yes`:

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml approve smoke1 --by "your name" --note "first test"
```

A aprovação guarda o SHA-256 do `final.mp4`. Agora publique:

```bash
uv run storyforge -c tests/fixtures/config_smoke.yaml stage publish smoke1
```

Como `publish.dry_run` é true, nada é enviado. Veja em `08_publish/`:

- `upload.json`: o objeto de divulgação e, por plataforma, o modo (`dry_run` para o
  YouTube, `manual` para TikTok e Instagram) e o corpo exato da requisição que seria
  enviada;
- `tiktok_checklist.md` e `instagram_checklist.md`: os passos manuais de postagem,
  incluindo o rótulo de IA;
- `approval.json`.

Se o `final.mp4` mudar depois da aprovação, o publish volta a sair com 4 até você aprovar
o arquivo novo.

## Próximos passos

- [Usar vídeos reais de banco de imagens](../how-to/stock-footage.md)
- [Instalar o Kokoro](../how-to/kokoro.md)
- [Enviar para o YouTube](../how-to/youtube-upload.md)
- [Referência dos estágios](../reference/stages/prepare.md) e [referência da CLI](../reference/cli.md)

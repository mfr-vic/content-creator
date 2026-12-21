# O gate de licença

Um vídeo curto pronto junta muitas peças de terceiros: um modelo de linguagem, um modelo
de voz, um fonemizador, vídeos de banco de imagens, uma fonte, pacotes Python. Uma peça com
a licença errada pode inviabilizar o vídeo inteiro para um canal monetizado. O gate torna
essa verificação explícita e repetível.

## O registro

`config/components.yaml` lista todo componente que a configuração pode selecionar. Cada
entrada tem:

| Campo | Significado |
|---|---|
| `kind` | `llm`, `tts`, `aligner`, `phonemiser`, `stock`, `font`, `route` e assim por diante |
| `licence` | A licença como o dono a escreveu |
| `commercial_use` | Se essa licença permite uso comercial |
| `source` | Onde a licença foi lida |
| `pinned_commit` | Para código tirado de um repositório |
| `verified_on` | A data em que uma pessoa conferiu a licença, ou `null` |

Campos desconhecidos são rejeitados. Uma licença `""`, `unknown`, `per-model` ou
`uploader-label` conta como desconhecida.

## Quais componentes são avaliados

`enabled_components`, em `src/storyforge/licence/gate.py`, monta a lista a partir da
configuração resolvida, independentemente do que uma execução chega a usar:

- o provedor de LLM (`anthropic-api`, `fake-llm` para demonstração e fixture,
  `ollama-local`);
- o motor de TTS, com `espeak-ng` para o Kokoro e o motor selecionado para o VoiceStudio;
- o alinhador, quando o motor precisa de um (VoiceStudio, ou Kokoro em idioma diferente do
  inglês) e `tts.aligner` não é `native`;
- cada rota visual, expandida para seus provedores ou componentes (`gbro` acrescenta
  `gemini-omni`);
- a fonte `montserrat`, sempre.

## As regras

| Situação | Modo comercial | Modo não comercial |
|---|---|---|
| Componente fora do registro | Recusa | Recusa |
| `commercial_use: false` | Recusa | Avisa |
| `verified_on: null` | Recusa | Avisa |
| Licença desconhecida | Recusa | Avisa |
| Asset com `commercial_use: false` | Recusa | Avisa |

Os avisos ficam registrados no manifesto. O mapa de componentes (id para licença) é
guardado em `manifest.components` para auditoria posterior.

## Quando ele roda

1. No início de toda execução do pipeline (`Pipeline.run`, usado por `run` e `resume`),
   sobre a configuração. O `storyforge doctor` também mostra o resultado.
2. Antes de `assemble` e antes de `publish`, sobre a configuração e sobre cada asset em
   `05_visuals/assets.json`. Um asset é avaliado pela própria flag `commercial_use` e,
   quando indica um `component`, pela entrada desse componente no registro.
3. No CI, como `uv run python -m storyforge.licence.gate`.

Uma recusa levanta `GateRefusedError` e a CLI sai com 3. Nada em volta do gate é guardado
em cache, então uma edição no registro vale já no próximo comando.

## Por que a configuração padrão não roda em modo comercial

`anthropic-api` vem com `verified_on: null` no registro, porque ninguém registrou uma
revisão dos termos comerciais do provedor para este projeto. Com `commercial: true` e o
provedor Anthropic, o gate recusa. Isso é proposital: o registro só deve afirmar o que
alguém conferiu. Para rodar em modo comercial, leia os termos e preencha `verified_on` com
a data em que você fez isso.

## Pacotes Python

Com `--pip-licenses <file>`, a forma de CLI também lê a saída de
`pip-licenses --format=json`:

- Uma licença que casa com o padrão da allowlist passa. O padrão aceita MIT, BSD, Apache,
  ISC, PSF, MPL, Unlicense, CC0, Zlib, HPND, 0BSD, LGPL, Historical Permission e Public
  Domain.
- `overrides`, em `config/licence_overrides.yaml`, substitui a licença informada por um
  pacote, para pacotes com metadados vazios ou enganosos.
- `dev_only`, no mesmo arquivo, lista ferramentas de desenvolvimento que o storyforge nunca
  importa e que não acompanham um vídeo. Elas aparecem como avisos e não são avaliadas.
- Metadados vazios ou `UNKNOWN` são erro nos dois modos; adicione um override.
- Qualquer outra coisa é erro no modo comercial e aviso no outro.

A LGPL está na allowlist porque os pacotes são usados como bibliotecas sem modificação,
importadas dinamicamente. Isso é um julgamento do projeto e não vale como orientação
jurídica.

## O que o gate não cobre

- Os arquivos de música em `audio.music_dir` não aparecem no `assets.json` e não são
  avaliados. Veja [how-to/music](../how-to/music.md).
- Pesos de modelo só são cobertos pela entrada deles no registro, como `kokoro-82m`. O gate
  não inspeciona arquivos baixados.
- As regras das plataformas (divulgação de conteúdo alterado no YouTube, rótulos de IA no
  TikTok e no Instagram) ficam com o estágio publish.
- Uma licença pode mudar depois do `verified_on`. Confira as entradas de novo quando
  atualizar um componente.

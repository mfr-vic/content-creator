# Storyforge

<p align="center">
  <img src="docs/assets/demo.gif" alt="Trecho de um vídeo vertical gerado pelo Storyforge, com legendas palavra por palavra" width="270">
</p>

As plataformas de vídeo curto premiam uma fórmula fácil de reconhecer: um gancho nos três
primeiros segundos, uma pergunta que fica aberta, a resposta perto do fim, legendas que
aparecem palavra por palavra e imagens que nunca param. Este projeto nasceu de uma observação
sobre esse padrão: conteúdo com pouquíssima profundidade segura a atenção das pessoas, e
produzir esse conteúdo de forma automática é mais fácil do que parece.

A primeira versão deste repositório mostrou isso de um jeito bem cru. Ela pegava um post do
Reddit e gerava um vídeo narrado com capturas de tela e MoviePy
([vídeo gerado pela versão original](https://github.com/mfr-vic/content-creator/assets/149529717/bdafbcd9-81b0-4d37-b8ec-3ce736fa7762)).
O Storyforge torna a fórmula explícita. Cada "regra" de narrativa que o pipeline aplica está
escrita como dado, classificada pelo tanto de evidência que a sustenta, verificada por código e
registrada em um manifesto que explica por que cada vídeo ficou do jeito que ficou.

O projeto serve para duas coisas: gerar vídeos verticais de verdade e mostrar quão pouco da
fórmula dos vídeos curtos tem respaldo em pesquisa.

## Exemplo

A pasta [examples/polvo](examples/polvo) guarda uma execução completa para o tema
"Why octopuses have three hearts", feita sem rede e sem chave de API:

| Arquivo | O que é |
|---|---|
| [video.mp4](examples/polvo/video.mp4) | o vídeo final, reduzido para 540x960 (o original sai em 1080x1920) |
| [script.json](examples/polvo/script.json) | o roteiro aprovado pela etapa de crítica |
| [legendas.srt](examples/polvo/legendas.srt) | as legendas com os tempos de cada linha |
| [decisoes.json](examples/polvo/decisoes.json) | as 15 decisões criativas registradas no manifesto, com a justificativa de cada uma |
| [verify.json](examples/polvo/verify.json) | o resultado das verificações feitas antes da montagem |

A narração é do Kokoro-82M, as legendas são queimadas pelo ffmpeg e os fundos são cartões de
título, porque a execução não usou chaves de banco de imagens. O roteiro vem do LLM de
demonstração, que existe para exercitar o pipeline: o texto cumpre todas as regras e não diz
nada. Com `ANTHROPIC_API_KEY` configurada, o mesmo comando sem `--llm fake` pede o roteiro a
um modelo de verdade.

```bash
uv run storyforge --llm fake run "Why octopuses have three hearts"
```

## O que ele faz

Um tema passa por nove etapas com cache e sai como um arquivo 1080x1920, 30 fps, H.264/AAC,
aceito por YouTube Shorts, Instagram Reels e TikTok.

| # | Etapa | O que acontece |
|---|---|---|
| 0 | prepare | o tema e as fontes opcionais viram um briefing com fatos verificáveis; texto de pesquisa é tratado como não confiável |
| 1 | ideate | várias direções e operadores de criatividade geram ideias, que recebem nota de novidade e utilidade; depois são escolhidos o template, o arco emocional, o modo de tensão e o estilo, dentro de um limite de repetição entre vídeos |
| 2 | script | o template vira uma lista de batidas e a narração é escrita em cima dela |
| 3 | critique | regras determinísticas, medidas do texto e juízes LLM avaliam o roteiro, que é revisado ou gerado de novo |
| 4 | voice | cada linha é sintetizada (Kokoro-82M por padrão), o silêncio é cortado com ajuste exato dos tempos das palavras e o volume é normalizado em duas passadas |
| 5 | visuals | um roteador escolhe vídeo de banco, foto de banco, gameplay ou cartão de título para cada plano e registra a licença de cada arquivo |
| 6 | verify | formato dos clipes, volume, zona segura das legendas, tempo do gancho, licenças e semelhança com roteiros recentes são verificados antes da codificação final |
| 7 | assemble | as cenas usam a mesma codificação e são unidas sem recodificar; as legendas ASS são queimadas pelo ffmpeg |
| 8 | publish | só roda com uma aprovação humana ligada ao hash exato do arquivo; envia para o YouTube como privado e escreve listas de conferência para TikTok e Instagram |

## O que ele tem de diferente

As regras de narrativa são dados. `principles/*.yaml` tem 58 regras, cada uma marcada como
F (resultado de estudo), P (padrão proposto) ou L (costume de quem produz), com a fonte e a
verificação. A crítica grava um resultado por regra. A biblioteca também registra o que a
evidência deixa sem sustentação: o formato do arco narrativo não previu popularidade, e nenhum
estudo revisado por pares liga o texto do gancho, o ritmo de cortes ou o estilo de legenda à
retenção. Os detalhes estão em [docs/explanation/evidence.md](docs/explanation/evidence.md).

O manifesto explica o vídeo. `runs/<id>/manifest.json` guarda cada decisão (template, arco,
estilo, ideia, resposta final), cada chamada de LLM com o hash do prompt e o custo, cada
comando externo e a licença de cada componente usado.

O cache é endereçado por conteúdo. A chave de cada etapa cobre os arquivos de entrada, as
configurações que ela lê, os hashes dos prompts, os modelos, as versões das ferramentas e as
chaves das etapas anteriores. Rodar de novo sai de graça, e mudar um prompt invalida só as
etapas que dependem dele.

Há uma barreira de licenças. `config/components.yaml` declara cada modelo, ferramenta, fonte e
banco de imagens. Uma execução comercial recusa qualquer componente de uso não comercial ou
sem verificação, e a barreira roda de novo sobre os arquivos baixados antes da montagem e
antes da publicação.

A publicação é cautelosa. O aviso de conteúdo gerado por IA vem ligado, os envios sobem como
privados e nada sai da máquina até que `publish.dry_run` seja desligado e uma pessoa aprove o
arquivo.

## Como começar

Você precisa do [uv](https://docs.astral.sh/uv/), que instala o Python 3.12. Para renderizar,
também precisa de ffmpeg e ffprobe compilados com libass. No Windows,
`winget install Gyan.FFmpeg` resolve.

```bash
uv sync --locked --dev

# Sem rede: LLM de demonstração e voz falsa, sem chaves
uv run storyforge --llm fake --tts fake run "Why octopuses have three hearts" --until critique
uv run storyforge report <run-id>

# Vídeo completo sem rede, com o padrão de teste do ffmpeg no lugar das imagens de banco
uv run storyforge -c tests/fixtures/config_smoke.yaml run "Why octopuses have three hearts"
uv run storyforge approve <run-id>
uv run storyforge stage publish <run-id>      # simulação por padrão: só grava upload.json
```

Para um resultado real, defina `ANTHROPIC_API_KEY` (e `PEXELS_API_KEY` ou `PIXABAY_API_KEY`
para imagens de banco), instale o narrador com `uv sync --extra tts-kokoro` e rode sem
`--llm fake --tts fake`. Copie `.env.example` para `.env` para manter as chaves fora do
histórico do terminal. `uv run storyforge doctor` confere ferramentas, chaves e licenças.

O passo a passo está em [docs/tutorials/first-run.md](docs/tutorials/first-run.md).

## Mapa do repositório

| Caminho | Conteúdo |
|---|---|
| `src/storyforge/stages/` | um módulo por etapa |
| `src/storyforge/pipeline/` | o orquestrador, as chaves de cache, a pasta de execução e a leitura e escrita do manifesto |
| `src/storyforge/principles/` e `principles/` | os avaliadores das regras e os YAML de regras, templates, arcos, estilos e léxicos |
| `src/storyforge/llm/`, `prompts/` | a camada de provedores (Anthropic, Ollama, demonstração, fixture) e os prompts Jinja versionados |
| `src/storyforge/tts/`, `src/storyforge/media/` | narração e alinhamento de palavras; montagem dos comandos ffmpeg e legendas ASS |
| `src/storyforge/adapters/`, `src/storyforge/publish/` | rotas de imagem; aviso de IA, envio e listas de conferência |
| `config/` | configurações, registro de licenças dos componentes e exceções |
| `docs/` | tutorial, guias práticos, referência (uma página por etapa) e explicações |
| `examples/` | uma execução completa com vídeo, roteiro, legendas e decisões |
| `tests/` | testes unitários, de snapshot (syrupy), de propriedade (Hypothesis) e de ponta a ponta |

## Desenvolvimento

```bash
uv run pytest -m "not slow and not live"   # sem rede e sem API paga
uv run pytest -m "slow and not live"       # precisa de ffmpeg com libass
uv run ruff check . && uv run ruff format --check . && uv run mypy src
uv run python -m storyforge.licence.gate
```

A integração contínua roda lint, tipos, conferência dos schemas, os testes rápidos e os de
mídia, REUSE e a barreira de licenças.

## Limites atuais

- Os testes nunca chamam serviços pagos. O provedor Anthropic, os adaptadores de Pexels e
  Pixabay e o envio para o YouTube são testados só com respostas simuladas.
- As rotas de agent skills (gbro-collage-broll, lemo-opuscar, onetake) se declaram
  indisponíveis, e o roteador passa para a rota seguinte.
- O VoiceStudio tem um cliente HTTP, mas a voz padrão e testada é o Kokoro.
- Em um notebook sem GPU, o Kokoro leva dezenas de segundos por linha e a montagem em
  1080x1920 leva alguns minutos.

## Licença

O código está sob MIT (veja [LICENSE](LICENSE)). A fonte Montserrat incluída está sob a SIL
Open Font License 1.1 (`assets/fonts/OFL.txt`). Imagens de banco, músicas e vozes que você
usar têm licenças próprias, que a barreira registra por arquivo.

# Content Creator

Content Creator transforma um roteiro curto em um vídeo vertical pronto para postar, com narração, imagens, legendas, música, efeitos sonoros e o texto de cada plataforma. Tudo roda no seu computador, sem conta nem chave de API. Os exemplos contam histórias verdadeiras e curiosas em cerca de um minuto.

| Como construir um farol | O corvo e o jarro | Experimento da gota |
| --- | --- | --- |
| [![Prévia do vídeo do farol: um personagem acende uma fogueira, um navio bate e o farol fica pronto](docs/previews/lighthouse.gif)](output-examples/lighthouse.mp4) | [![Prévia do vídeo do corvo: um corvo em um jarro, um laboratório e uma criança alcançando um pote](docs/previews/crow.gif)](output-examples/crow.mp4) | [![Prévia do vídeo da gota: cartões sobre o experimento do piche com um jogo de parkour embaixo](docs/previews/drip.gif)](output-examples/dripping-experiment.mp4) |
| Desenho 3D narrado: como se constrói um farol, um naufrágio de cada vez | Teatro de sombras: a fábula do corvo e do jarro e os cientistas que a testaram | Cartões sobre um jogo: o experimento mais lento do mundo |

As prévias não têm som: clique em uma delas para abrir o vídeo completo, que também pode ser baixado. Os três vídeos são em inglês, idioma em que os modelos de voz abertos soam melhor. O projeto também gera vídeos em [PT-BR](#português-e-outras-vozes), embora não com o mesmo grau de eloquência (infelizmente os melhores são ou pagos ou exigentes no uso da GPU).

## Sumário

- [Como funciona](#como-funciona)
- [Instalação](#instalação)
- [Comandos](#comandos)
- [Criar o primeiro vídeo](#criar-o-primeiro-vídeo)
- [Escrever um roteiro](#escrever-um-roteiro)
- [Português e outras vozes](#português-e-outras-vozes)
- [Publicação](#publicação)
- [Arquitetura](#arquitetura)
- [Decisões de arquitetura](#decisões-de-arquitetura)
- [Qualidade](#qualidade)
- [Motivação](#motivação)
- [Projetos parecidos](#projetos-parecidos)
- [Limitações](#limitações)
- [Exemplos](#exemplos)
- [Glossário](#glossário)
- [Documentação](#documentação)

## Como funciona

Você escreve o roteiro em um arquivo de texto. O programa lê o roteiro com uma voz de inteligência artificial (IA), desenha cada cena no momento em que a palavra correspondente é dita, acrescenta legendas e sons e entrega o vídeo. Junto vem o texto da postagem para YouTube, Instagram e TikTok, com as fontes, os créditos e o aviso de que houve uso de IA.

Há dois formatos:

| Formato | O que aparece na tela | Precisa programar |
| --- | --- | --- |
| `feed` | Cartões lidos em voz alta sobre um jogo | Não |
| `explainer` | Uma história narrada com cenas desenhadas para ela | Sim, uma página em JavaScript por história |

O programa também:

- desenha um storyboard antes de gerar o vídeo, para corrigir o texto enquanto é barato;
- recusa imagens, sons e vídeos de fundo sem autor e licença registrados;
- reproduz o vídeo pronto para achar defeitos e confere os limites de cada plataforma;
- só envia uma postagem quando recebe `--confirm`.

## Instalação

Você precisa de [Python 3.10 a 3.12](https://www.python.org/downloads/), [Node.js](https://nodejs.org) e [ffmpeg](https://ffmpeg.org/download.html). Na pasta do projeto:

```
python -m venv .venv
.venv\Scripts\activate            # no macOS e no Linux: source .venv/bin/activate
pip install -r requirements.txt
npm install
npx playwright install chromium
```

O modelo de voz é baixado no primeiro filme que o usa: cerca de 350 MB em inglês e 330 MB em português. A soma de verificação de cada arquivo é conferida no download.

## Comandos

| Comando | Resultado |
| --- | --- |
| `python -m lab board lighthouse` | Storyboard e decupagem em `dist/lighthouse/`, com um quadro por fala. Não gera vídeo |
| `python -m lab board lighthouse --every 0.5` | O mesmo, com um quadro a cada meio segundo, para estudar um movimento |
| `python -m lab build lighthouse` | Vídeo, capa, legendas e texto da postagem em `dist/lighthouse/` |
| `python -m lab build all` | Todos os filmes de `films/` |
| `python -m lab post youtube lighthouse` | Ensaio da postagem. Nada é enviado |
| `python -m lab voices` | Um trecho lido por seis vozes em inglês, para escolher de ouvido |
| `python -m lab sources` | Baixa as pinturas e confere as somas de verificação |
| `python -m pytest` | Roda os testes |

Acrescente `--gpu` a `board` ou `build` para desenhar com a placa de vídeo. Em uma Intel HD Graphics 520, o jogo embutido foi filmado cerca de três vezes mais rápido, mas as nuvens saíram com bordas duras. Sem a opção, o desenho é feito no processador, para que toda máquina produza a mesma imagem.

Filmes diferentes podem ser gerados ao mesmo tempo. O mesmo filme não deve ser gerado duas vezes em paralelo.

## Criar o primeiro vídeo

Este exemplo usa o formato `feed`, em português.

1. Crie o arquivo `films/venus.json`. O nome do arquivo é o nome usado nos comandos.

```json
{
  "format": "feed",
  "title": "O dia mais longo que o ano",
  "voice": {"voice": "beatriz", "speed": 1.05, "range": 1.15},
  "items": [
    {
      "id": "v1",
      "kind": "fact",
      "badge": "VOCÊ SABIA?",
      "text": "Em Vênus, um dia dura mais que [[um ano inteiro.]]",
      "say": "Em Vênus, um dia dura mais que um ano inteiro."
    },
    {
      "id": "v2",
      "kind": "end",
      "text": "Para quem você vai contar?",
      "foot": "Narrado por uma voz de IA.",
      "say": "Para quem você vai contar?"
    }
  ],
  "post": {
    "hook": "Um dia em Vênus é mais longo que um ano em Vênus.",
    "made": "Roteiro lido por uma voz de IA.",
    "studies": [["NASA, fatos sobre Vênus", "https://science.nasa.gov/venus/venus-facts/"]],
    "tags": ["ciencia", "astronomia"]
  }
}
```

2. Rode `python -m lab board venus` e abra `dist/venus/storyboard.jpg`. Ajuste o texto até gostar do que vê.
3. Rode `python -m lab build venus`. O vídeo sai em `dist/venus/venus.mp4`.
4. Rode `python -m lab post youtube venus` para ler a postagem antes de enviar qualquer coisa.

Para uma história com desenho próprio, use o formato `explainer`. [Desenvolvimento](docs/developing.md#criar-uma-cena) explica como criar a página da cena, e [Como escrever uma história](docs/writing.md) ajuda a encontrar o que contar.

## Escrever um roteiro

A direção da voz vai dentro da própria fala:

| Escreva | Efeito |
| --- | --- |
| `*palavra*` | Ênfase, um pouco mais aguda e mais longa |
| `/`, `//`, `///` | Pausa curta, média ou longa |
| `<algumas palavras>` | Trecho dito mais rápido |
| `[plop]` | A voz para e uma gravação toca. `[plop:0.9]` define a duração do espaço |

O programa confere o roteiro e avisa quando algo não cabe:

| Regra | O que acontece se for quebrada |
| --- | --- |
| Uma fala tem até cerca de 90 palavras | A geração para e mostra o começo da fala que deve ser dividida |
| Um cartão `thread` tem de uma a quatro vozes, com uma resposta para cada | A geração para antes de gravar qualquer coisa |
| O trecho em `[[colchetes duplos]]` não passa do número de palavras faladas | A geração para antes de gravar qualquer coisa |
| Um efeito agendado cabe dentro do vídeo | O efeito é deixado de fora, com um aviso |

Os campos estão em [Formatos](docs/formats.md), as vozes em [Como dirigir a voz](docs/voice.md) e os sons disponíveis em [Efeitos sonoros](docs/sounds.md).

## Português e outras vozes

Escolha a voz `beatriz` ou `rafael` para fazer um vídeo em português do Brasil. O roteiro do farol tem uma versão em português, `farol`. Os textos fixos dos cartões, os títulos da postagem, o nome do arquivo de legendas e o idioma enviado ao YouTube acompanham a voz.

A voz embutida é a [Canora](https://huggingface.co/empiriolabsai/canora-portuguese), um modelo aberto e pequeno. A narração dela nos exemplos foi avaliada como ruim, então trate o resultado como um rascunho gratuito. Para publicar, o [ElevenLabs Eleven](https://elevenlabs.io) e o [Fish Audio S2 Pro](https://huggingface.co/fishaudio/s2-pro) são opções muito melhores.

Nenhum dos dois está integrado, mas o áudio deles pode ser usado. Gere um arquivo WAV por fala, salve como `voice/<filme>/<id da fala>.wav` e rode o `build`. A gravação substitui a voz daquele filme, e os tempos das legendas passam a ser estimados pelo texto. Confira os termos antes: o ElevenLabs é pago, e os pesos abertos do S2 Pro seguem a [Fish Audio Research License](https://huggingface.co/fishaudio/s2-pro/blob/main/LICENSE.md), que exige licença separada para uso comercial.

## Publicação

| Plataforma | O que `--confirm` faz |
| --- | --- |
| YouTube | Envia o vídeo como privado. Você publica pelo Studio |
| Instagram | Publica um reel público na hora |
| TikTok | Nada. O programa mostra os passos para postar à mão |

Sem `--confirm`, o comando só mostra o que seria enviado. As variáveis de ambiente e os cuidados estão em [Publicação](docs/posting.md).

## Arquitetura

```mermaid
flowchart LR
  A[films/nome.json] --> B[voice.py<br/>fala e tempo de cada palavra]
  B --> C[plan do formato<br/>posiciona as falas]
  C --> D[stage/<br/>Playwright filma cenas ou cartões]
  D --> E[short.py<br/>legendas e capa]
  C --> F[sfx.py e mix.py<br/>efeitos e música]
  E --> G[ffmpeg<br/>junta imagem e som]
  F --> G
  G --> H[package.py<br/>texto e conferências]
  H --> I[publish.py<br/>ensaio ou envio]
```

| Área | Ferramentas | Onde está |
| --- | --- | --- |
| Linguagens | Python (3.10 a 3.12) e JavaScript | `lab/` e `stage/` |
| Voz | Kokoro e Canora, executados com ONNX Runtime | `lab/voice.py` |
| Imagem | three.js e canvas filmados com Playwright, OpenCV e Pillow | `stage/`, `lab/render.py` |
| Som e vídeo | NumPy, SciPy e ffmpeg | `lab/mix.py`, `lab/short.py` |
| Integrações | API de dados do YouTube e Graph API do Instagram | `lab/publish.py` |
| Testes | pytest | `tests/` |

| Arquivo | Responsabilidade |
| --- | --- |
| `lab/voice.py` | Executa os modelos, interpreta as marcações e devolve o áudio com os tempos |
| `lab/explainer.py`, `lab/feed.py` | Um arquivo por formato, com `plan(film)` e `build(slug)` |
| `lab/gameplay.py` | Filma as páginas e guarda o resultado. Usa um vídeo seu quando houver |
| `lab/render.py` | Texto, pinturas e o vídeo sem som em 1080x1920, 30 quadros por segundo |
| `lab/short.py` | Legendas, capa e finalização |
| `lab/sfx.py`, `lab/mix.py`, `lab/sound.py` | Gravações de efeitos, mixagem e música sintetizada |
| `lab/package.py`, `lab/publish.py` | Texto das postagens, limites das plataformas e envio |
| `lab/gather.py` | Baixa material e recusa o que não tem permissão |
| `stage/` | Cena 3D (`lighthouse`), sombras (`crow`), jogo (`hop`) e cartões |

Três ideias explicam a maior parte do código:

1. Os tempos vêm da fala. Legendas, cenas e efeitos se apoiam no instante em que cada palavra começa. Como o modelo de voz não informa esses instantes, o projeto edita o arquivo do modelo para que ele devolva a duração e a altura de cada som.
2. Cada página de cena desenha um instante a partir de um número `t`. Isso permite dividir a filmagem entre duas abas do navegador e desenhar quadros avulsos para o storyboard.
3. O que é caro de produzir (modelos, falas e cenas filmadas) fica em `work/` e é refeito quando o que o gerou muda.

## Decisões de arquitetura

Cada registro descreve o contexto, as alternativas, a decisão e o que ela custa.

| Registro | Decisão |
| --- | --- |
| [ADR 1](docs/adr/0001-execucao-local.md) | Gerar os vídeos no próprio computador |
| [ADR 2](docs/adr/0002-imagens-por-codigo.md) | Desenhar as imagens com código |
| [ADR 3](docs/adr/0003-tempos-por-palavra.md) | Prender as imagens às palavras, obtendo os tempos do modelo de voz |
| [ADR 4](docs/adr/0004-efeitos-gravados.md) | Usar gravações nos efeitos sonoros |
| [ADR 5](docs/adr/0005-direitos-no-codigo.md) | Conferir direitos de uso no código |
| [ADR 6](docs/adr/0006-aviso-de-ia.md) | Inserir o aviso de IA automaticamente |
| [ADR 7](docs/adr/0007-publicacao-em-ensaio.md) | Publicar somente com uma ação deliberada |
| [ADR 8](docs/adr/0008-voz-em-portugues.md) | Oferecer português com um modelo aberto embutido |

## Qualidade

Os testes automáticos cobrem a conferência de direitos, a leitura das marcações, os tempos das palavras, a montagem de um vídeo em cada formato, os limites do roteiro, a mixagem, o modo de ensaio da postagem e a presença do aviso de IA. Nos testes de montagem, a voz e o desenho são substituídos por versões simuladas. Os testes que precisam dos modelos de voz são pulados em uma cópia recém-baixada, até que um filme em cada idioma tenha sido gerado.

Antes de dar um vídeo como pronto, o programa o reproduz do começo ao fim para achar corrupção, confere formato, resolução e duração e verifica os limites de texto de cada plataforma.

## Motivação

Ficou muito fácil fazer vídeos que prendem a atenção e não deixam nada. Poucas linhas de código pegam uma postagem, uma voz e um jogo e produzem algo que as pessoas assistem até o fim, sem que alguém precise ter o que dizer.

O projeto começou como uma demonstração dessa facilidade. Hoje ele faz também outra pergunta: se os formatos e as ferramentas são tão baratos, o que acontece quando carregam uma história de verdade? Os exemplos usam formatos que as pessoas já veem ao rolar a tela e colocam neles coisas que vale a pena saber.

Três estudos orientaram o trabalho:

- Pular de vídeo em vídeo não cura o tédio. Em [sete experimentos com 1.223 pessoas](https://doi.org/10.1037/xge0001639), trocar de vídeo deixou as pessoas mais entediadas. Uma história dá um motivo para ficar.
- Vídeos curtos podem ensinar. Histórias de um minuto [ensinaram 580 adolescentes](https://doi.org/10.1007/s10964-023-01867-7) em um ensaio randomizado.
- Está difícil saber quem fez uma coisa. Em um teste controlado, as pessoas escolheram a IA como se fosse o humano em [73% das vezes](https://arxiv.org/abs/2503.23674). Esse é o fundo de verdade da [teoria da internet morta](https://en.wikipedia.org/wiki/Dead_Internet_theory), cuja versão forte não se sustenta. Por isso toda postagem feita aqui avisa que usou IA.

Não há boa prova de que vídeos curtos danifiquem a atenção de forma permanente, nem de que a edição rápida faça mal. [Evidências](docs/evidence.md) separa o que pode e o que não pode ser afirmado.

## Projetos parecidos

A tabela resume o README de cada projeto, lido em 22 de dezembro de 2026. Confira se algo mudou.

| | Content Creator | [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | [short-video-maker](https://github.com/gyoridavid/short-video-maker) | [RedditVideoMakerBot](https://github.com/elebumm/RedditVideoMakerBot) |
| --- | --- | --- | --- | --- |
| Parte de | Um roteiro escrito por você | Um tema (um modelo de linguagem escreve o roteiro) ou o seu roteiro | Narração e termos de busca enviados como dados | Uma discussão do Reddit |
| Imagens | Cenas desenhadas por código, pinturas em domínio público, um jogo próprio | Vídeos de banco, seus arquivos ou serviços de vídeo por IA | Vídeos de banco do Pexels | Um vídeo de fundo |
| Voz | Kokoro, Canora ou gravações suas | Vários motores, incluindo ElevenLabs e Fish Audio | Kokoro, só em inglês | O README não diz |
| Chaves para gerar | Nenhuma | Um modelo de linguagem e, para vídeos de banco, um serviço | Pexels | Reddit |
| Publicação | YouTube e Instagram | TikTok, Instagram e YouTube Shorts | Nenhuma descrita | Manual |
| Interface | Linha de comando | Web, API, linha de comando e outras | API REST e MCP | Script interativo |

Para produzir muitos vídeos a partir de temas com pouco trabalho, o MoneyPrinterTurbo é a melhor escolha e faz muito mais do que este projeto. O Content Creator serve a quem quer controlar o que aparece na tela em cada palavra e deixar fontes e direitos registrados em cada filme. O short-video-maker está marcado como arquivado no GitHub.

## Limitações

- Filmar é demorado. Em um PC Windows com 8 GB de memória, dois filmes gerados ao mesmo tempo levaram de 23 a 62 minutos cada.
- A voz em português é fraca. Veja [Português e outras vozes](#português-e-outras-vozes).
- O envio para YouTube e Instagram foi testado apenas contra servidores simulados. Nada foi publicado em nenhuma plataforma.
- Uma história com desenho próprio exige programar a cena.
- O jogo embutido dura 81 segundos e mostra um contador em inglês. Filmes mais longos precisam de um vídeo de fundo seu.

## Exemplos

| Roteiro | Formato | História | Ver |
| --- | --- | --- | --- |
| `lighthouse` | Desenho 3D | Um farol construído um naufrágio de cada vez | [vídeo](output-examples/lighthouse.mp4), [storyboard](docs/storyboards/lighthouse.md) |
| `crow` | Teatro de sombras | O corvo e o jarro, testados por cientistas | [vídeo](output-examples/crow.mp4), [storyboard](docs/storyboards/crow.md) |
| `drip` | Cartões sobre um jogo | O experimento da gota de piche | [vídeo](output-examples/dripping-experiment.mp4), [storyboard](docs/storyboards/drip.md) |

## Glossário

| Termo | Significado neste projeto |
| --- | --- |
| TTS | Texto transformado em fala |
| ONNX | Formato de arquivo para executar modelos de IA |
| Navegador sem tela | Um navegador controlado por código, usado para desenhar as cenas |
| LUFS | Unidade de volume percebido, usada pelas plataformas de vídeo |
| ADR | Registro curto de uma decisão de arquitetura |

## Documentação

O código, os comentários e as mensagens do programa estão em inglês.

| Assunto | Documento |
| --- | --- |
| Encontrar e montar uma história | [Como escrever uma história](docs/writing.md) |
| Todos os campos de um roteiro | [Formatos](docs/formats.md) |
| Ênfase, pausas, ritmo e vozes | [Como dirigir a voz](docs/voice.md) |
| Biblioteca de sons e mixagem | [Efeitos sonoros](docs/sounds.md) |
| Código, cenas e formatos novos | [Desenvolvimento](docs/developing.md) |
| Pinturas, vídeos de fundo e créditos | [Fontes e direitos](docs/rights.md) |
| YouTube, Instagram e TikTok | [Publicação](docs/posting.md) |
| A pesquisa por trás da motivação | [Evidências](docs/evidence.md) |

## Licença

O código está sob a [licença MIT](LICENSE). As fontes tipográficas incluídas e o three.js mantêm as próprias licenças, guardadas junto deles. Cada efeito sonoro está listado com autor e licença em `sounds/sounds.json`.

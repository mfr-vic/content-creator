# Documentação do Storyforge

O Storyforge transforma um tema em um vídeo curto narrado de 1080x1920, passando por nove
estágios com cache. As páginas seguem a organização Diátaxis.

## Tutoriais

| Página | O que você vai fazer |
|---|---|
| [Primeira execução](tutorials/first-run.md) | Instalar, rodar o pipeline de demonstração offline, examinar o manifesto |

## Guias práticos

| Página | Tarefa |
|---|---|
| [Vídeos de banco de imagens](how-to/stock-footage.md) | Usar as chaves do Pexels e do Pixabay e o cache de busca |
| [Upload no YouTube](how-to/youtube-upload.md) | Configurar o OAuth, aprovar e enviar como privado |
| [Agent skills](how-to/agent-skills.md) | Os limites das rotas gbro, opuscar e onetake |
| [Clipes de gameplay](how-to/gameplay-clips.md) | Usar suas próprias gravações de gameplay |
| [Gravar fixtures de LLM](how-to/record-llm-fixtures.md) | Gravar e reproduzir chamadas de LLM nos testes |
| [Kokoro](how-to/kokoro.md) | Instalar o motor de TTS local Kokoro |
| [Música](how-to/music.md) | Adicionar uma trilha de fundo |

## Referência

| Página | Conteúdo |
|---|---|
| [CLI](reference/cli.md) | Comandos, opções, códigos de saída |
| [Configuração](reference/configuration.md) | Cada ajuste, seu valor padrão e sua variável de ambiente |
| [prepare](reference/stages/prepare.md) | Do tema e das fontes ao brief |
| [ideate](reference/stages/ideate.md) | Ideias candidatas, pontuação, escolha da estrutura |
| [script](reference/stages/script.md) | Beats e narração |
| [critique](reference/stages/critique.md) | Verificação de regras e juízes LLM |
| [voice](reference/stages/voice.md) | Áudio da narração e tempo de cada palavra |
| [visuals](reference/stages/visuals.md) | Plano de cenas e assets |
| [verify](reference/stages/verify.md) | Verificações antes da montagem |
| [assemble](reference/stages/assemble.md) | Legendas, mixagem, render final |
| [publish](reference/stages/publish.md) | Divulgação de conteúdo sintético, metadados, upload |

## Explicação

| Página | Assunto |
|---|---|
| [Por que o Storyforge existe](explanation/why-storyforge.md) | O problema e as escolhas de projeto |
| [Evidências](explanation/evidence.md) | O que a pesquisa sustenta e o que não sustenta |
| [Cache e manifesto](explanation/caching-and-manifest.md) | Chaves de cache, estrutura da execução, o que fica registrado |
| [Gate de licença](explanation/licence-gate.md) | Registro de componentes e regras do gate |
| [Segurança](explanation/security.md) | Segredos, redação de logs, texto não confiável, caminhos |

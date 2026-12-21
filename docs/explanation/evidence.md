# O que as evidências sustentam e o que não sustentam

A biblioteca de princípios (`principles/*.yaml`) codifica regras de narrativa, criatividade
e multimídia. Esta página explica quanto peso cada tipo de regra aguenta.

## Rótulos

| Rótulo | Significado | O que permite |
|---|---|---|
| F | Achado de um estudo | Pode ser citado como evidência, dentro da população e da medida do estudo |
| P | Padrão proposto, escrito para este projeto | Um valor inicial para manter na configuração e calibrar |
| L | Folclore de quem produz | Tratar como hipótese; nunca como comprovado |
| F/P | O achado de base é F; a verificação ou o limiar que o Storyforge aplica é P | A definição é evidência; a verificação não é |

Nenhuma regra P ou L pode ser descrita como comprovada, seja no código, nos prompts, no
texto gerado ou nesta documentação.

## Três achados que limitam qualquer afirmação

1. O formato do arco não previu popularidade. Boyd, Blackburn e Pennebaker não encontraram
   ligação relevante entre o formato do arco narrativo e as avaliações de romances ou
   filmes, e concluíram que a estrutura não tinha relação com o quanto o público gostava
   de uma história
   ([Boyd et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7413736/)).
2. Características codificadas a partir de teoria quase não previram sucesso no TikTok. Um
   estudo que codificou cerca de 10.000 vídeos do TikTok em 77 variáveis derivadas de
   teoria encontrou a maioria delas sem relação com o sucesso na plataforma e só ganhos
   modestos sobre uma linha de base de tamanho da conta
   ([arXiv:2606.16053](https://arxiv.org/abs/2606.16053)).
3. Não foi encontrado experimento sobre retenção em vídeo curto. Nenhum experimento
   revisado por pares testa texto de gancho, ritmo de cortes, presença de legenda ou
   duração contra retenção no TikTok, no Reels ou no Shorts.

Os arcos, templates e ganchos são, portanto, parâmetros de planejamento e verificações
descritivas. Eles dão a cada vídeo uma estrutura declarada que pode ser verificada e
variada. Não preveem visualizações.

## O que os dados descritivos mostram

É na abertura que o público vai embora. Nos anúncios de TikTok de um anunciante finlandês,
cerca de 85% de quem começou a assistir já tinha saído antes da marca de 25%
([Salminen et al. 2024](https://jyx.jyu.fi/bitstreams/e568795f-bef8-4663-bc9d-444feb27a09a/download)).
Em dados doados por 347 usuários do TikTok, cerca de 45% das visualizações foram até o fim
e 40% foram puladas antes da metade
([Zannettou et al. 2024](https://pure.mpg.de/rest/items/item_3594318_1/component/file_3594319/content)).
As duas amostras são pequenas ou de fonte única. Elas justificam cuidar dos primeiros
segundos, mas não mostram quais aberturas funcionam. Por isso `hook.first_3_seconds` tem o
rótulo L.

## Ganchos e payoff

Nos experimentos de trivia de Kang e colegas, a curiosidade seguiu um U invertido em
relação à confiança, com pico perto de 50%, em três amostras pequenas de 19, 16 e 30
pessoas
([Kang et al. 2009](https://www.cmu.edu/dietrich/sds/docs/loewenstein/WickCandleLearning.pdf)).
No arquivo do Upworthy, um working paper preliminar encontrou mais cliques com linguagem
de referência adiante, números e concretude, e menos cliques com perguntas e tratamento
direto ao leitor, na ordem de 3% relativos por desvio padrão
([Banerjee & Urminsky 2021](https://home.uchicago.edu/ourminsky/Banerjee_Urminsky_Headlines.pdf)).
São resultados de trivia e de manchetes, usados como priors fracos. Toda regra de gancho é
P, e a faixa de "conhecimento parcial" de 0.2 a 0.7 deve ser calibrada com avaliações
humanas, porque juízes LLM são confiantes demais.

Loops abertos não se justificam pela memória: uma meta-análise de 2025 não encontrou
vantagem geral de memória para tarefas inacabadas, embora a tendência de retomar tarefas
interrompidas tenha se confirmado
([Ghibellini & Meier 2025](https://ideas.repec.org/a/pal/palcom/v12y2025i1d10.1057_s41599-025-05000-w.html)).
`hook.no_zeigarnik_claim` (F) registra isso.

## Arcos emocionais

Reagan e colegas encontraram seis formatos de arco em 1.327 romances do Project Gutenberg,
usando janelas de 10.000 palavras
([Reagan et al. 2016](https://epjdatascience.springeropen.com/articles/10.1140/epjds/s13688-016-0093-1)).
O mesmo grupo mostrou que o sentimento por dicionário é pouco confiável em texto curto: o
melhor dicionário chegou a F1 0.44 em frases isoladas
([arXiv:1512.00531](https://ar5iv.labs.arxiv.org/html/1512.00531)). O achado vale para
romances. Um roteiro de 60 a 150 palavras é um objeto muito diferente, então as regras de
correspondência de arco são P e só geram aviso.

## Regras de multimídia

O capítulo de Mayer traz tamanhos de efeito medianos de estudos de aprendizagem em
laboratório (coerência d = 0.86, sinalização d = 0.70, redundância d = 0.10, contiguidade
temporal d = 1.31, segmentação d = 0.67, personalização d = 1.00, voz humana sobre voz de
máquina d = 0.74)
([Mayer](https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf)).
Eles vêm de aulas instrucionais medidas por testes, na maioria com estudantes, e não de
vídeo de entretenimento nem de tempo de exibição. As regras construídas sobre eles são F/P.
Um experimento de legendas com 125 falantes não nativos praticamente não encontrou efeito
das legendas nas notas dos testes
([van der Zee et al.](https://econtent.hogrefe.com/doi/10.1027/1864-1105/a000208)), então o
benefício das legendas para retenção continua sendo folclore (`mm.captions_lore`, L). O
resultado da voz humana sobre a de máquina é anterior ao TTS neural moderno
(`mm.voice_open`).

## Pontuações de criatividade

Distância semântica e avaliações humanas de criatividade tiveram correlação de apenas .52
a .55 em uma comparação entre chatbots e pessoas
([Koivisto & Grassini 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10502005/)), então a
pontuação automática de novidade não mede criatividade. Em um experimento pré-registrado,
o acesso a ideias do GPT-4 aumentou a novidade das histórias em 8,1% e a utilidade em
9,0%, e deixou as histórias mais parecidas entre si
([Doshi & Hauser 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11244532)). Por esse motivo
o Storyforge mantém novidade e utilidade como dois números separados
(`create.two_scores`, P).

O embedder de novidade é um bag of words com hashing, sem dependências
(`hashing-bow-512`). Ele pega quase duplicatas e não foi validado contra avaliações
humanas.

## Folclore e experimentos

"Um corte a cada 2 a 3 segundos", "legendas queimadas aumentam a retenção" e "a duração
ideal é de 21 a 34 segundos" só foram encontrados como afirmações de quem produz. O projeto
trata essas afirmações como variáveis de experimento.
`principles/experiments/caption-mode.yaml` é uma comparação pré-registrada desse tipo
(status `draft`): legendas engage contra signal, taxa de permanência aos 3 segundos no
YouTube Shorts, pelo menos 20 vídeos por variante, um teste de permutação.

## Como a implementação restringe isso ainda mais

- As verificações de arco nunca bloqueiam roteiros com menos de 150 palavras e nunca
  alimentam uma previsão de popularidade (`arc.never_gate`, F).
- LIWC, spaCy, VADER e NRC-VAD não são usados. As taxas por lista de palavras vêm de listas
  pequenas e fechadas em `principles/lexicons/`, que aproximam categorias do LIWC. Todo
  número calculado a partir delas é indicativo.
- Um juiz LLM mede a concordância com uma rubrica. Ele não mede qualidade nem retenção.

A única verdade de referência que o projeto aceita são os dados de retenção de vídeos
publicados. Depois de algumas dezenas de vídeos, o `metrics.jsonl` cruzado com os
manifestos forma um conjunto de dados que testa essas regras em vídeo curto.

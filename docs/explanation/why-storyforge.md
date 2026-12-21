# Por que o Storyforge existe

## A observação

O projeto parte de uma observação sobre como as pessoas usam redes sociais: vídeos curtos
e rasos (um fato narrado, um formato de história conhecido, legendas, algum vídeo de fundo
em movimento) seguram a atenção o suficiente para circular bastante no TikTok, no YouTube
Shorts e no Instagram Reels. Produzir esse conteúdo de forma automática é simples: pegar um
texto, ler em voz sintética, colocar sobre imagens. O resultado se parece com boa parte do
que esses feeds já exibem.

Isso é uma observação, sem medição por trás. O projeto não afirma que esse tipo de conteúdo
retém mais atenção do que outros; veja [o que as evidências sustentam](evidence.md).

## O que o Storyforge registra

O Storyforge escreve a receita em vez de escondê-la. Cada execução escolhe e grava no
`manifest.json`:

- um modo de ideação (explore, combine, transform) e a ideia escolhida de um conjunto
  pontuado;
- um template narrativo, um arco emocional, um modo de tensão e um style card;
- um gancho, a pergunta do gancho e a frase de payoff;
- o resultado de cada regra da biblioteca de princípios, cada uma rotulada como achado de
  estudo (F), padrão proposto (P) ou folclore de quem produz (L).

Limiares são valores de configuração, marcados como "proposed" quando nada os sustenta.
Regras que só descrevem um roteiro nunca o bloqueiam nem preveem sua popularidade.

## Por que deixar a fórmula explícita

São três motivos.

1. Medição. Uma estrutura declarada pode ser verificada e variada, e os dados de retenção
   dos vídeos publicados podem depois ser cruzados com ela pelo `metrics.jsonl`. A
   literatura revisada para o projeto não traz nenhum teste revisado por pares de texto de
   gancho, ritmo de cortes ou legendas contra retenção em vídeo curto. Para saber se a
   fórmula funciona, o caminho é registrar tudo.
2. Rotulagem. Escrever cada regra com sua fonte e seu rótulo mostra quanto do conselho
   comum sobre vídeos curtos é folclore. A maioria das "regras" que uma ferramenta dessas
   segue são padrões propostos ou afirmações de quem produz, sem estudo por trás.
3. Crítica. Se um pipeline de algumas centenas de linhas consegue produzir um vídeo curto
   plausível a partir de um tema, isso diz algo sobre o formato. Deixar cada passo visível,
   com os motivos e a evidência fraca ao lado, permite examinar o formato além de
   explorá-lo.

## Restrições que o projeto se impõe

- Uma pessoa aprova cada vídeo, e a aprovação fica presa ao SHA-256 do arquivo exato.
- Voz sintética é sempre divulgada. O YouTube recebe a flag pela API; TikTok e Instagram
  recebem um passo manual no checklist.
- O payoff precisa responder ao gancho. As regras em `principles/ethics.yaml` (todas P)
  dizem para não otimizar loops ou cliffhangers que não acrescentam informação, não usar
  negatividade como isca de clique além do que o conteúdo justifica e não apresentar o
  narrador como um especialista humano.
- Um orçamento de variação e uma verificação de similaridade evitam que o mesmo vídeo seja
  produzido várias vezes, o que as políticas de originalidade das plataformas também
  penalizam.
- As licenças passam por um gate, e o uso comercial é recusado para tudo que não foi
  liberado.

Uma meta-análise de 71 estudos encontrou correlação entre o uso de vídeos curtos e pior
atenção (r = -.38) e pior controle inibitório (r = -.41)
([Psychological Bulletin 151(9), 2025](https://ifp.nyu.edu/2025/journal-article-abstracts/bul0000498/)).
Uma crítica publicada em revista observa que o desenho do estudo não permite mostrar
causalidade
([Reason, 31 December 2025](https://reason.com/2025/12/31/study-short-form-video-isnt-rotting-your-brain)).
O projeto não resolve essa questão. Ela é um dos motivos para as regras de ética existirem.

## O que o Storyforge não é

- Ferramenta de crescimento: nada nele prevê visualizações.
- Prova de que a fórmula funciona: ele serve para coletar essa evidência.
- Serviço web: é uma CLI que roda em uma única máquina.

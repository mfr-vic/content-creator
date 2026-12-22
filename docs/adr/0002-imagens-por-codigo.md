# ADR 2: desenhar as imagens com código

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

Uma história como a do farol depende de a imagem mostrar exatamente o que a frase diz, no momento em que diz: o navio bate na palavra da batida, a lente aparece quando é nomeada.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Vídeos de banco escolhidos por palavra-chave | Rápido e sem programação | A imagem combina com a frase só de forma aproximada |
| Vídeo gerado por IA | Visual variado | Pouco controle sobre o momento e a continuidade, e custo ou hardware fora do alcance do ADR 1 |
| Animação em um editor | Controle total | O trabalho é refeito à mão quando o roteiro muda |
| Cenas programadas em um navegador | Controle por instante, versionável e reproduzível | Cada história visual nova exige JavaScript |

## Decisão

Cada história é uma página em `stage/` que expõe `start(params)`, `frame(t)` e `shot()`. O Playwright abre a página sem tela e a filma quadro a quadro. O desenho de um quadro depende apenas de `t`. Por padrão a renderização usa o processador, para que máquinas diferentes produzam a mesma imagem.

## Consequências

- Duas abas dividem a filmagem, e o storyboard desenha qualquer instante isolado.
- Toda cena precisa redefinir o próprio estado no início de cada quadro. Um valor herdado do quadro anterior faz o mesmo instante sair diferente conforme a ordem.
- O formato `feed`, com cartões sobre um jogo, cobre quem não quer programar.

## Quando rever

Se surgir um formato intermediário, em que cenas sejam montadas por dados a partir de peças prontas, sem uma página nova por história.

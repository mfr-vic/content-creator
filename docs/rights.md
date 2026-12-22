# Fontes e direitos

Regras que o programa aplica a imagens, sons e vídeos de fundo, explicadas no [ADR 5](adr/0005-direitos-no-codigo.md). Este é um guia prático e não substitui orientação jurídica.

## Imagens

`assets.json` lista cada imagem com autor, datas, endereço fixo, prova da situação legal e soma de verificação. `python -m lab sources` baixa e confere. O código recusa tudo que não seja domínio público ou CC0, obras de quem morreu há 70 anos ou menos e qualquer arquivo que tenha mudado.

As pinturas vêm do [Standard Ebooks](https://standardebooks.org/artworks), que pesquisa cada uma, mas afirma apenas acreditar que são de domínio público nos Estados Unidos. Museus podem ter regras próprias para as fotografias deles.

## Jogo de fundo

O jogo de parkour embutido foi feito para este projeto, então não precisa de crédito.

Para usar outro vídeo, salve em `media/` com o nome indicado em `media.json` e coloque o `id` correspondente em `gameplay` no seu roteiro. Os vídeos listados ali não vêm incluídos. Os termos foram lidos na data indicada, então leia de novo antes de postar.

- Só a imagem é usada, nunca o som do vídeo.
- A linha de crédito entra em toda postagem. Um vídeo sem termos e crédito registrados é recusado.
- A permissão de quem gravou o vídeo não cobre o jogo em si. Cada estúdio tem as próprias regras.

## Efeitos sonoros

Toda gravação está em `sounds/sounds.json` com autor, página, licença e soma de verificação. Um som sem esses dados é recusado, assim como uma licença que proíbe ganhar dinheiro. Créditos exigidos por uma licença entram em toda postagem. [Efeitos sonoros](sounds.md) diz quais sites podem ser usados.

## Fatos

Todo filme lista as fontes em `studies`, e elas vão para a postagem. Os testes falham se não houver nenhuma.

## O que é original

Otto, o capitão, o corvo, as cenas, o jogo e a música foram feitos para este projeto e seguem a licença dele.

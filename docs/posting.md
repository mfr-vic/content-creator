# Publicação

Como sair do vídeo pronto até a postagem. As razões do modo de ensaio estão no [ADR 7](adr/0007-publicacao-em-ensaio.md).

`python -m lab build` cria uma pasta em `dist/` com o vídeo, a capa, as legendas e o `posts.json`, que tem o texto de cada plataforma. O texto sempre avisa que houve uso de IA e sempre lista créditos e fontes.

`python -m lab post <plataforma> <filme>` é um ensaio. Ele mostra a postagem e não envia nada. Acrescente `--confirm` para enviar.

| Plataforma | O que `--confirm` faz | O que você precisa |
| --- | --- | --- |
| YouTube | Envia como privado. Você publica pelo Studio | `YOUTUBE_ACCESS_TOKEN` com o escopo `youtube.upload` |
| Instagram | Publica um reel público na hora | Conta profissional, `INSTAGRAM_ACCESS_TOKEN` e `INSTAGRAM_USER_ID` |
| TikTok | Nada. Mostra os passos para postar à mão | O aplicativo do TikTok |

Comece pelo YouTube, que deixa conferir tudo em privado.

- Defina os tokens no terminal, nunca em um arquivo que vá para o git.
- Ligue o rótulo de IA da própria plataforma. O envio para o YouTube já marca. No Instagram e no TikTok você liga manualmente.
- O TikTok continua manual porque as [diretrizes de compartilhamento](https://developers.tiktok.com/doc/content-sharing-guidelines) não aceitam ferramentas que só enviam para contas que você administra.
- O código de envio foi testado contra servidores simulados, não contra contas reais.

# ADR 7: publicar somente com uma ação deliberada

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

Uma publicação pública é difícil de desfazer: pode ser vista, copiada e indexada antes de ser apagada. Cada plataforma oferece garantias diferentes.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Gerar e publicar no mesmo comando | Menos passos | Um engano vai direto para o público |
| Só gerar os arquivos e postar tudo à mão | Risco mínimo | Trabalho repetitivo em toda publicação |
| Comando separado, que ensaia por padrão | O envio exige intenção | Um passo a mais |

## Decisão

`post` mostra o que seria enviado e só envia com `--confirm`. No YouTube o envio é sempre privado. No TikTok não há envio: o programa lista os passos, porque as [diretrizes de compartilhamento](https://developers.tiktok.com/doc/content-sharing-guidelines) não aceitam ferramentas que só enviam para contas do próprio autor.

## Consequências

- O Instagram não tem estado privado. Ali, `--confirm` publica para todos, e o ensaio avisa isso.
- Os tokens são lidos de variáveis de ambiente e não ficam em arquivos do projeto.
- O envio foi testado contra servidores simulados. O primeiro envio real deve ser acompanhado.

## Quando rever

Se o projeto passar a ser oferecido a outras pessoas como serviço, o que mudaria as regras do TikTok.

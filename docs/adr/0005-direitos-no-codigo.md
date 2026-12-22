# ADR 5: conferir direitos de uso no código

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

Um vídeo combina pinturas, sons e, às vezes, a gravação de um jogo feita por outra pessoa. Uma licença que se pretende conferir depois costuma ficar sem conferir, e o problema só aparece com o vídeo publicado.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Uma lista de verificação na documentação | Flexível | Depende de memória e disciplina |
| Aceitar qualquer arquivo e listar créditos à mão | Rápido | Créditos esquecidos e material proibido passam |
| Registro obrigatório por arquivo, verificado na geração | O erro aparece antes da publicação | Recusa material que talvez pudesse ser usado |

## Decisão

As regras variam por tipo de material:

| Material | Registro | Aceito |
| --- | --- | --- |
| Imagens | `assets.json` | Domínio público ou CC0, com autor, prova e soma de verificação. Obras em domínio público exigem autor morto há mais de 70 anos |
| Efeitos sonoros | `sounds/sounds.json` | Domínio público, CC0, CC BY com crédito, ou uso apenas em vídeo para arquivos locais |
| Vídeos de fundo | `media.json` | Permissão escrita, com os termos, a data da leitura e a linha de crédito |

Os créditos exigidos entram automaticamente no texto da postagem.

## Consequências

- Muito material aparentemente utilizável fica de fora.
- As regras são um critério prático e não substituem orientação jurídica. Veja [Fontes e direitos](../rights.md).
- Os termos podem mudar depois da data registrada, então vale relê-los antes de publicar.

## Quando rever

Ao publicar em um país com prazos diferentes, ou ao precisar de um tipo de licença hoje recusado.

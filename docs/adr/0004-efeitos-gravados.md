# ADR 4: usar gravações nos efeitos sonoros

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

As histórias usam sons como a pedra caindo na água ou o corvo grasnando. Quando uma voz sintética pronuncia "plop", quem ouve entende como erro.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Deixar a voz imitar o som | Nada a baixar nem licenciar | Soa como defeito |
| Sintetizar os efeitos no código | Sem questão de direitos | Sons de animais e de água ficam artificiais |
| Gravações de bibliotecas, com licença registrada | Soa real | É preciso achar, conferir os termos e dar crédito quando exigido |

## Decisão

Um som entre colchetes, como `[plop]`, abre um silêncio na fala e toca uma gravação. Cada arquivo está em `sounds/sounds.json` com autor, página, licença e soma de verificação. Nos explainers, a mixagem mede cada efeito em relação à voz e aplica um teto de volume por tipo.

## Consequências

- Arquivo alterado, sem registro ou com licença que impede ganhar dinheiro é recusado.
- Sons cujos termos permitem o uso em vídeo, mas não a redistribuição, ficam em `sounds/local/`, fora do git.
- Acrescentar um som dá mais trabalho do que copiar um arquivo para a pasta.
- A música de fundo é sintetizada pelo próprio código e não depende de licença de terceiros.

## Quando rever

Se o projeto precisar de muitos sons novos com frequência, uma fonte única de licença conhecida reduziria o trabalho de conferência.

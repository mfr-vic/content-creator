# ADR 1: gerar os vídeos no próprio computador

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

Os exemplos precisam ser reproduzíveis por qualquer pessoa que baixe o repositório. Um vídeo depende de voz, desenho, mixagem e codificação, e cada uma dessas etapas pode ser contratada como serviço ou executada localmente. O computador usado como referência tem 8 GB de memória e uma placa de vídeo integrada.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Serviços pagos de voz, imagem e renderização | Vozes mais naturais e resultado mais rápido | Exige conta, chave de API e cobrança. O resultado muda quando o serviço muda |
| Mistura: voz paga, o resto local | Melhora o ponto mais fraco | A geração passa a depender de uma chave, mesmo para testar um roteiro |
| Tudo local, com modelos abertos | Sem cadastro nem custo por vídeo. Funciona sem rede depois dos downloads | Filmagem lenta e vozes menos naturais |

## Decisão

Fala, desenho, mixagem e codificação rodam na máquina de quem usa. Gerar um vídeo não pede chave de API. Os modelos de voz são baixados uma vez, de endereços fixos, e conferidos por soma de verificação.

## Consequências

- A rede só é necessária para os downloads iniciais e para postar.
- Um vídeo pode levar dezenas de minutos para ser filmado. O storyboard existe para que os erros apareçam antes disso, e as cenas filmadas são reaproveitadas enquanto não mudarem.
- A qualidade da voz é limitada pelos modelos pequenos disponíveis. Quem precisar de mais pode gravar as falas em outro lugar e colocá-las em `voice/`.

## Quando rever

Se um modelo aberto muito melhor passar a rodar no mesmo computador, ou se o projeto precisar produzir muitos vídeos por dia.

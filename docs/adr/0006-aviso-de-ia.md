# ADR 6: inserir o aviso de IA automaticamente

## Situação

Aceita. Registrada em 22 de dezembro de 2026, a partir do código e da documentação existentes.

## Contexto

Os vídeos são narrados por vozes sintéticas. Quem assiste tem direito de saber, e as plataformas pedem que conteúdo sintético seja sinalizado. Um aviso que depende de lembrança acaba faltando.

## Alternativas

| Alternativa | A favor | Contra |
| --- | --- | --- |
| Cada autor escreve o aviso | Liberdade de redação | Fácil de esquecer |
| O programa monta o texto da postagem com o aviso | Sempre presente e testável | O campo `made` do roteiro precisa dizer que houve IA |

## Decisão

`lab/package.py` monta o texto de cada plataforma a partir do roteiro. O texto inclui a linha `made`, as fontes e os créditos, e o envio ao YouTube marca `containsSyntheticMedia`. Os testes falham quando um roteiro não menciona IA.

## Consequências

- No Instagram e no TikTok, o rótulo de IA da própria plataforma ainda precisa ser ligado à mão. O programa lembra disso.
- A legenda do Instagram e do TikTok leva a versão curta das fontes.

## Quando rever

Quando as interfaces do Instagram e do TikTok permitirem ligar o rótulo no envio.

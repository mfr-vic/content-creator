# Efeitos sonoros

Os efeitos são gravações de bibliotecas de sons, pelas razões do [ADR 4](adr/0004-efeitos-gravados.md). Esta página lista os nomes, explica a mixagem e mostra como acrescentar um som.

## Usar um efeito

Escreva entre colchetes no ponto em que ele deve ser ouvido, e a voz espera:

> So she picks up a stone. // [plop]

Para tocar um som *por baixo* da voz, use `sounds` em um [explainer](formats.md#explainer-história-narrada-com-imagens-próprias).

| Para | Nomes |
| --- | --- |
| Coisas que acontecem | `crunch` `plop` `poof` `splash` `thud` `whoosh` `clinks` `slide` |
| Lugares e clima | `waves` `wind` `thunder` `crackle` `crickets` |
| Animais | `caw` `flap` `quack` `gulls` |
| Rótulos e momentos | `pop` `pops` `ding` `fanfare` `ticks` `rewind` |

`sounds/sounds.json` diz quem fez cada um.

## Como a mixagem mantém os efeitos abaixo da voz

Nos explainers, `lab/mix.py` mede cada efeito em relação à voz. O número no roteiro pode deixar um som mais baixo que estes tetos, nunca mais alto. Os valores são em decibéis abaixo da voz:

| Tipo | Enquanto alguém fala | Em uma pausa |
| --- | --- | --- |
| Lugares e clima | 28 | 21 |
| `splash` `plop` `thunder` `quack` | 18 | 10 |
| Outros efeitos | 14 | 7 |
| Um som entre colchetes, pelo qual a voz espera | 4 | 2 |

O resto do que ela faz:

- Redução automática. Um som que invade a próxima fala recua em 50 ms e volta em cerca de um terço de segundo. A música faz o mesmo, em 4 dB.
- Equalização. Água, trovão e clima perdem um pouco do chiado e um pouco da faixa onde ficam as consoantes.
- Entradas e saídas. O clima entra e sai suavemente. Trechos sobrepostos viram um só, e uma gravação curta se repete com transição.
- Altura. O mesmo efeito usado de novo toca um pouco mais agudo ou mais grave.
- Redução de ruído. Acrescente `"denoise": true` a uma gravação com ruído de fundo. Não use em chuva, ondas ou vento, em que o ruído é o próprio som.
- Ritmo. A pausa depois de uma fala é o `after`, em segundos. Velocidade e altura da voz vêm de `voice` no roteiro.

O arquivo final é ajustado para cerca de -15 LUFS, com picos perto de -2 dBFS. A mixagem foi conferida medindo volumes, sem audição crítica, então ouça no alto-falante de um celular e em fones antes de postar. Os tetos ficam em `CEILING`, em `lab/mix.py`.

O formato feed não usa essa mixagem. Seus poucos efeitos têm volume fixo em `lab/feed.py`.

A maioria são gravações do som real. Os pequenos sons de interface e o `poof` vêm de um conjunto cujos sons são gerados por código.

## Acrescentar um som

1. Coloque o arquivo em `sounds/`, por exemplo `sounds/door.ogg`.
2. Registre em `sounds/sounds.json`:

```json
{"file": "door.ogg", "title": "Old door", "creator": "Someone", "rights": "CC0-1.0", "page": "https://freesound.org/s/123/", "use": [0.2, 1.4], "sha256": "..."}
```

3. Use o nome: `[door]`.

`use` é o trecho a tocar, em segundos, e pode ser omitido. Este comando imprime a soma de verificação:

```
python -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" sounds/door.ogg
```

## Onde procurar

Termos lidos em 22 de dezembro de 2026. Leia de novo antes de confiar.

| Biblioteca | Em vídeo que gera receita | Em repositório público | `rights` |
| --- | --- | --- | --- |
| [Freesound, só CC0](https://freesound.org/search/?f=license%3A%22Creative+Commons+0%22) | Sim | Sim | `CC0-1.0` |
| Freesound, Attribution | Sim, com crédito | Sim, com crédito | `CC-BY-4.0` ou `CC-BY-3.0` |
| [BudgetPixel](https://budgetpixel.com/sfx) | Sim, creditando "BudgetPixel AI" | Sim, com crédito | `CC-BY-4.0` |
| [Pixabay](https://pixabay.com/sound-effects/) | Sim | Não como arquivos soltos | `video-only` |
| [SFX Engine](https://sfxengine.com/sound-effects) | Sim. Baixar exige plano pago | Não como arquivos soltos | `video-only` |
| [BBC Sound Effects](https://sound-effects.bbcrewind.co.uk/search) | Não, a menos que se compre uma licença | Não | Recusado |

- Comece pelo filtro CC0 do Freesound. Ele não exige nada, e muitos dos sons daqui vieram de lá. Baixar exige uma conta gratuita.
- Arquivos `video-only` ficam em `sounds/local/`, que o git ignora. Escreva `"file": "local/door.mp3"`. O seu vídeo usa o som e o repositório nunca o distribui.
- O acervo da BBC é gratuito apenas para uso pessoal, educacional e de pesquisa. Um canal com anúncios não é nenhum desses.
- O BudgetPixel informa que seus sons são feitos com IA. Avise na postagem se usar.
- Leia a descrição além da licença. Um "corvo" gratuito era, na verdade, uma pessoa imitando um corvo.

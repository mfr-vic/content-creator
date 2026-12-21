# Como adicionar música de fundo

O assemble pode mixar uma faixa de música por baixo da narração. A música vem de uma pasta
local com faixas que uma pessoa baixou, e a licença é anotada na hora de importar.

## 1. Crie uma pasta de música com sidecars

Extensões aceitas: `.mp3`, `.wav`, `.flac`, `.m4a`, `.ogg`. Ao lado de cada faixa, crie um
sidecar com o mesmo nome base e o sufixo `.licence.yaml`:

```text
music/
  calm-loop.mp3
  calm-loop.licence.yaml
```

```yaml
# calm-loop.licence.yaml
licence: "CC0-1.0"
commercial_use: true
source_url: https://example.org/track-page    # optional, for your records
checked_on: 2026-12-21                        # optional
```

| Campo | Lido pelo código | Significado |
|---|---|---|
| `licence` | sim, vai para a decisão `assemble.music` | O nome da licença |
| `commercial_use` | sim | Precisa ser `true` para a faixa entrar em um run comercial |
| outros campos | guardados como texto, sem uso | Anotações suas |

Faixas sem sidecar são puladas com um aviso.

## 2. Aponte a configuração para a pasta

```yaml
audio:
  music_dir: music
  music_gain_db: -15     # proposed: bed 12 to 18 dB below the voice
```

## O que acontece

1. O assemble lista as faixas que têm sidecar e escolhe uma pelo SHA-256 do id do run,
   então o mesmo run sempre recebe a mesma faixa.
2. Em um run comercial, uma faixa cujo sidecar não tem `commercial_use: true` fica de fora;
   o vídeo sai sem música e com um aviso.
3. A faixa entra em loop, é atenuada em `music_gain_db` e passa por ducking sob a voz com
   um compressor sidechain. A mixagem é normalizada com loudnorm em duas passadas até
   `audio.target_lufs`.
4. A decisão `assemble.music` registra o nome da faixa, a licença e o ganho.

## Limites

- A música não é um asset no gate de licença: não está em `shots.json`, não passa por
  `licence.assets` no verify e não aparece em `credits.json` nem na descrição do YouTube.
  Adicione os créditos à mão se a licença exigir.
- Os arquivos de música não entram na chave de cache do assemble. Trocar o conteúdo de uma
  faixa sem mudar as configurações de `audio` não faz o assemble rodar de novo; use
  `--force assemble`.
- No YouTube, um Short com mais de um minuto e qualquer reivindicação de direitos autorais
  ativa é bloqueado no mundo todo, e as músicas da YouTube Audio Library não recebem
  reivindicação de Content ID
  ([Ajuda do YouTube](https://support.google.com/youtube/answer/15424877)).

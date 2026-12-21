# Como usar clipes de gameplay "free to use"

A rota `gameplay` usa gravações locais de gameplay como camada em movimento por baixo da
narração. "Free to use" é um rótulo dado por quem publicou o clipe, sem valor de licença
padrão, e o material mostra um jogo de terceiros. Por isso o componente `gameplay-clips`
está registrado com licença `uploader-label`, `commercial_use: false` e `verified_on: null`,
e o gate de licença o recusa em todo run comercial.

## 1. Junte os clipes, cada um com seu sidecar

Coloque os clipes (`.mp4`, `.mov`, `.mkv` ou `.webm`) em uma pasta. Ao lado de cada clipe,
crie um sidecar com o mesmo nome base e o sufixo `.licence.yaml`:

```text
clips/
  surf-01.mp4
  surf-01.licence.yaml
  parkour-02.mp4
  parkour-02.licence.yaml
```

```yaml
# surf-01.licence.yaml
source_url: https://www.youtube.com/watch?v=...
uploader_terms: "Text of the uploader's terms, copied when you checked them."
checked_on: 2026-12-21
```

| Campo | Significado |
|---|---|
| `source_url` | De onde você pegou o clipe |
| `uploader_terms` | O que quem publicou diz que você pode fazer, nas palavras dele |
| `checked_on` | Quando você leu esses termos |

Clipes sem sidecar são ignorados. O código não valida os campos; ele os copia para
`credits.json` como `source_page_url`, `license_note` e `license_checked_at`. Leia também as
regras da publicadora do jogo para uso de gameplay.

## 2. Ative a rota

```yaml
commercial: false
visuals:
  gameplay_dir: clips
  routes: [gameplay, title_card]
```

Coloque `gameplay` antes ou depois das rotas de banco, conforme o que você quer como padrão.

## Como o clipe é escolhido

Para cada shot, o clipe e o início da janela saem do SHA-256 de `<run id>:<shot id>`. A
escolha parece aleatória, mas é reproduzível e fica registrada. Um clipe mais curto que o
shot é pulado. O deslocamento da janela fica em `[0, duration - shot - 1 s]`. O clipe é
copiado para `05_visuals/assets/gameplay-<name>`, e `credits.json` registra a URL de origem,
os termos de quem publicou, a data da checagem, `commercial_use: false` e os valores `in_s`
e `out_s` da janela. O assemble ajusta o clipe em cover para 1080x1920.

## Limites

- O gameplay não tem relação com o roteiro. Isso vai contra as regras de coerência e de
  segmentação da biblioteca de princípios, e o mesmo clipe em muitos vídeos é a repetição
  que as políticas de originalidade das plataformas descrevem.
- O orçamento de variação não limita o reuso por clipe. Ele cobre só estilo, arco, template
  e arquétipo de gancho.
- Cada shot escolhe o clipe de forma independente, então um vídeo pode cortar de um clipe
  para outro.

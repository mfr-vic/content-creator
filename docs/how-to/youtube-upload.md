# Como enviar para o YouTube

O Storyforge envia com `videos.insert` e sempre como `private`, para que quem aprova possa
conferir o vídeo processado no YouTube Studio antes de torná-lo público. Os testes
automatizados não chamam a API real do YouTube, nem para o upload nem para
`metrics --pull`. No primeiro upload, confira cada passo à mão.

## 1. Instale o extra de upload

```bash
uv sync --locked --dev --extra upload
```

Isso adiciona `google-api-python-client`, `google-auth-oauthlib` e `keyring`.

## 2. Crie um cliente OAuth

Em um projeto do Google Cloud, ative a YouTube Data API v3 e a YouTube Analytics API e crie
um cliente OAuth do tipo "Desktop app" (o código usa o fluxo de app instalado). Baixe o
arquivo JSON e guarde fora do repositório e fora de `runs/`. O `.gitignore` já ignora
`client_secret*.json` e `token*.json`.

Os escopos pedidos são `https://www.googleapis.com/auth/youtube.upload` e
`https://www.googleapis.com/auth/yt-analytics.readonly` (o segundo serve para
`metrics --pull`).

## 3. Configure

```yaml
publish:
  platforms: [youtube]
  privacy: private          # anything else blocks the upload
  dry_run: false            # default true: nothing is sent
  oauth_client_file: C:/secrets/storyforge-oauth-client.json
  category_id: "22"         # placeholder; look yours up with videoCategories.list
  max_uploads_per_day: 3
```

Na primeira passada, mantenha `dry_run: true` e leia `08_publish/upload.json`: ele contém o
corpo exato da requisição.

## 4. Primeira autorização

O primeiro upload real abre o navegador para o consentimento
(`InstalledAppFlow.run_local_server`). O JSON do token, com o refresh token, fica no keyring
do sistema operacional, no serviço `storyforge-youtube`, usuário `token`. Ele nunca é gravado
no diretório do run. As execuções seguintes renovam o token a partir do keyring.

Em apps OAuth com status "Testing", o refresh token expira em 7 dias. Se a autorização
falhar depois de uma semana, publique o app OAuth ou autorize de novo.

O código usa uma única entrada fixa no keyring e não tem fallback para arquivo. Sem um
backend de keyring, o upload falha.

## 5. Aprove e publique

```bash
uv run storyforge approve <run-id>
uv run storyforge stage publish <run-id>
```

O que é enviado (`part=snippet,status`): título, descrição, tags, `categoryId`,
`defaultLanguage: en` e `status` com `privacyStatus: private`,
`selfDeclaredMadeForKids: false`, `containsSyntheticMedia`, `embeddable: true` e
`license: youtube`. O arquivo sobe pelo protocolo resumable em blocos de 8 MiB. Erros de
rede e 5xx são repetidos até 5 vezes com backoff exponencial.

Depois do sucesso, o id do vídeo, a URL (`https://youtube.com/shorts/<id>`), o modo e o
horário são gravados na hora em `runs/<id>/publish.state.json`. Se o publish rodar de novo,
ele encontra o id e não posta outra vez.

## Declaração de conteúdo sintético

`containsSyntheticMedia` é true sempre que `publish.disclosure_default` é true, que é o
padrão, e também sempre que a voz é sintética, o que vale para todos os engines que o
Storyforge usa. O YouTube não devolve esse campo em `videos.list`, então o valor enviado
fica guardado em `upload.json`.

O YouTube exige a declaração para conteúdo alterado ou sintético que pareça real
([Ajuda do YouTube 14328491](https://support.google.com/youtube/answer/14328491)). Como não
fica claro se um narrador TTS genérico sobre imagens de banco entra nessa regra, o
Storyforge declara por padrão.

## Cota e limites

`videos.insert` custa 1 unidade de uma cota própria, limitada a 100 chamadas por dia. Sem
`privacyStatus`, o upload sairia como público
([cota](https://developers.google.com/youtube/v3/determine_quota_cost);
[histórico de revisões](https://developers.google.com/youtube/v3/revision_history)).
O limite do próprio Storyforge, `max_uploads_per_day`, conta os uploads reais de todos os
runs nas últimas 24 horas e recusa o que passar disso. O título tem limite de 100
caracteres, a descrição de 5.000 e as tags de 500 no total. O Storyforge corta as tags e
recusa título ou descrição acima do limite.

## Leitura da retenção

```bash
uv run storyforge metrics <run-id> --pull
```

O comando busca `audienceWatchRatio` e `relativeRetentionPerformance` por
`elapsedVideoTimeRatio` e acrescenta um registro em `runs/<id>/metrics.jsonl`.

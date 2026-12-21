# Estágio 8: publish

Módulo: `src/storyforge/stages/publish.py`; código das plataformas em
`src/storyforge/publish/`. Pasta da execução: `08_publish/`.

## Objetivo

Enviar um `final.mp4` aprovado para as plataformas configuradas com a declaração correta
de uso de IA ou, no modo dry-run (o padrão), escrever exatamente o que seria enviado.
Registrar o resultado para que uma nova execução nunca publique duas vezes.

## Entradas

| Entrada | Uso |
|---|---|
| `07_assemble/final.mp4` | O arquivo; seu SHA-256 precisa ser igual ao da aprovação |
| `manifest.approval` | Escrito por `storyforge approve` |
| `03_critique/script.json`, `00_prepare/brief.json`, `01_ideate/chosen.json` | Título, descrição, tags |
| `05_visuals/shots.json`, `05_visuals/credits.json` | Declaração e créditos da descrição |
| `publish.state.json` (raiz da execução) | Ids de plataforma de uploads reais anteriores |
| `publish.state.json` de outras execuções | Contagem de uploads nas últimas 24 horas |

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `approval.json` | Cópia da aprovação |
| `upload.json` | Id da execução, arquivo, SHA-256, aprovador, objeto de declaração, metadados, resultados por plataforma (modo `dry_run`, `api` ou `manual`, e o corpo da requisição enviado ou que seria enviado) |
| `tiktok_checklist.md`, `instagram_checklist.md` | Passos de publicação manual, quando essas plataformas estão configuradas |
| `../publish.state.json` | Escrito na raiz da execução depois de um upload real, fora da pasta do estágio |

`metrics.jsonl` e `publish.state.json` ficam na raiz da execução, então sobrevivem quando
este estágio roda de novo.

## Chaves de configuração

O grupo `publish` inteiro (`platforms` `[youtube]`, `privacy` private, `dry_run` true,
`disclosure_default` true, `category_id` "22", `max_uploads_per_day` 3,
`oauth_client_file`) e o grupo `tts` inteiro (para o registro da declaração).

## Algoritmo

1. Recusa com exit 4 se não há aprovação, ou se o `output_sha256` dela é diferente do
   SHA-256 de `final.mp4`. Escreve `approval.json`.
2. Monta o objeto de declaração: `ai_voice` é sempre true (toda engine é sintética);
   `voice_source`, `cloned_from` e `consent_ref` para clones do VoiceStudio;
   `generative_visuals` (shots de colagem e de render de agente); e
   `contains_synthetic_media`, que é true quando `disclosure_default` é true, quando uma
   voz sintética é usada ou quando existe um visual generativo. O YouTube recebe a
   declaração pela API; TikTok e Instagram exigem um passo manual.
3. Metadados: título vindo do roteiro; descrição com a pergunta do gancho, os créditos
   das imagens e "Narration: synthetic voice."; tags a partir do tópico, do ângulo e do
   template, cortadas no total de 500 caracteres do YouTube. Título com mais de 100
   caracteres ou descrição com mais de 5.000 é um problema bloqueante. Quando o TikTok
   está configurado, texto queimado no vídeo que pareça uma URL é um problema bloqueante.
4. Para cada plataforma, pula com um aviso se `publish.state.json` já tem um id de vídeo
   dessa plataforma.
5. YouTube: a privacidade precisa ser `private`. Com `dry_run`, registra o corpo de
   `videos.insert` (`privacyStatus` sempre definido, `containsSyntheticMedia` vindo da
   declaração). Caso contrário, confere o teto de uploads em 24 horas entre execuções,
   envia com o protocolo resumable (`part=snippet,status`, blocos de 8 MiB, até 5
   tentativas com backoff exponencial em erros de rede e 5xx) e escreve
   `publish.state.json` em seguida.
6. TikTok e Instagram: confere os limites de legenda (2.200 unidades UTF-16; no
   Instagram, 30 hashtags) e escreve o checklist.
7. Escreve `upload.json` e registra `publish.mode`.

O orquestrador roda de novo a verificação de licença, incluindo os assets, antes deste
estágio.

## Componentes da chave de cache

Versão do código `1`; `07_assemble/final.mp4` e `05_visuals/credits.json`; todos os
arquivos de princípios e `config/components.yaml`; as chaves de configuração acima mais
`commercial` e o `output_sha256` da aprovação, de modo que uma nova aprovação faz o
publish rodar de novo; chaves e hashes de saída dos estágios anteriores `prepare`,
`ideate`, `critique`, `visuals` e `assemble`.

## Ferramentas externas e timeouts

Sem subprocessos. As chamadas ao YouTube usam `google-api-python-client` (extra `upload`)
com credenciais OAuth guardadas no keyring do sistema operacional; nenhum timeout HTTP
explícito é definido.

## Decisões registradas

| Id | decided_by | principle_refs |
|---|---|---|
| `publish.mode` | `config` | nenhum |

Se o estágio falha depois de um upload, o `publish.state.json` na raiz da execução já tem
o registro, então uma nova execução não publica de novo.

## Modos de falha

| Condição | Resultado |
|---|---|
| Sem aprovação, ou aprovação de outro arquivo | `ApprovalMissingError`, exit 4 |
| A verificação de licença recusa antes do estágio | exit 3 |
| Metadados acima dos limites, privacidade diferente de private, URL no texto queimado (TikTok) | `StageFailedError`, exit 1 |
| Teto de uploads atingido | `StageFailedError`, exit 1 |
| Arquivo do cliente OAuth ausente, extra `upload` não instalado | `RuntimeError`, exit 1 |

## Testes

- `tests/unit/test_publish.py::test_disclosure_defaults_to_true_for_synthetic_voice`,
  `test_youtube_body_always_sets_privacy`, `test_metadata_limits`.
- `tests/integration/test_e2e.py::test_full_run_to_publish_dry_run`: exit 4 antes da
  aprovação, modos dry-run por plataforma, checklist presente, exit 4 depois que o
  arquivo muda (lento, precisa do ffmpeg).

## Critérios de aceitação

- O publish nunca roda sem uma aprovação ligada ao arquivo exato.
- `upload.json` registra o valor de declaração enviado ou a enviar.
- Uma nova execução depois de um upload real não publica de novo.

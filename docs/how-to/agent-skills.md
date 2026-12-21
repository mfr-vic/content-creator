# Como implementar uma rota de agent skill

Três rotas visuais, `gbro` (gbro-collage-broll), `opuscar` (lemo-opuscar) e `onetake`, têm
só o contrato do adapter. Listar qualquer uma em `visuals.routes` é seguro: cada uma informa
por que está indisponível e o roteador segue para a próxima rota. Este guia descreve o
contrato e o que uma implementação precisa fazer. Leia antes a página de
[segurança](../explanation/security.md).

## O contrato

`src/storyforge/adapters/agents.py`, classe `AgentSkillRoute`:

| Método | Hoje | Contrato |
|---|---|---|
| `prepare(ctx)` | Devolve um motivo: skill não comercial em run comercial (só onetake), CLI `claude` fora do `PATH`, `claude-agent-sdk` não instalado (`uv sync --extra agent`) ou o aviso "adapter boundary only" | Devolver `None` quando o ambiente está pronto |
| `author(ctx, req)` | Lança `RouteUnavailableError` | A única fase que depende de LLM: roda o agente headless e devolve `AgentJob(session_id, cost_usd, workdir)` |
| `collect(ctx, req, job)` | Lança `RouteUnavailableError` | Determinístico: renderiza de novo ou verifica chamando os scripts da skill diretamente, confere o arquivo com ffprobe, copia o MP4 para `05_visuals/assets/` e devolve `Fetched` |
| `fetch(ctx, req)` | Chama os três em ordem e soma `job.cost_usd` em `ctx.extra["agent_cost_usd"]`, que o orquestrador soma em `totals.agent_cost_usd` | Manter como está |

Cada skill está em `config/components.yaml` com commit fixado e licença. O gate de licença
recusa `onetake` (PolyForm Noncommercial) em runs comerciais, e a própria rota também se
recusa.

## Passos para implementar `author()` e `collect()`

1. Remova de `prepare()` o retorno "adapter boundary only" daquela rota e confira o que mais
   a skill precisa (node, ffmpeg 7 para o lemo-opuscar, uma fonte de imagem para os stills
   do gbro).
2. Crie uma pasta de trabalho nova por shot, fora do repositório Git do Storyforge. Defina
   `runs_dir` fora do repositório ou use uma pasta temporária e copie de volta só as saídas
   conferidas. Copie a skill fixada para a pasta de skills de projeto que o Claude Agent
   SDK lê dentro de `<workdir>`. Nunca use o clone da skill como pasta de trabalho e nunca
   copie o `settings.json` nem o `.mcp.json` dele.
3. Chame o Claude Agent SDK com:
   - `cwd=<workdir>`, `setting_sources=["project"]`, `skills=[<skill>]`;
   - `allowed_tools` mínimo, `disallowed_tools=["WebFetch", "WebSearch"]`,
     `permission_mode="dontAsk"` (nunca `bypassPermissions`);
   - `max_turns`, `max_budget_usd=visuals.agent_budget_usd` e um
     `asyncio.timeout(visuals.agent_timeout_s)` por fora;
   - um `env` explícito e mínimo e um `HOME` dedicado;
   - regras de Bash com escopo, como `Bash(ffmpeg *)`, só com o sandbox do Bash ligado e
     escrita limitada à pasta de trabalho.
   Confira na mensagem `init` se a skill carregou. Registre `total_cost_usd`, os turnos, o
   id da sessão e o subtype.
4. Em `collect()`, considere que o agente pode ter saído com 0 sem um arquivo válido.
   Confira se o arquivo existe, se o ffprobe consegue ler e se tamanho, taxa de quadros e
   duração estão dentro da tolerância. O gbro gera 720x1280, 24 fps, cerca de 5 s, sem
   faixa de áudio; o assemble faz upscale com lanczos.
5. Rode as skills que controlam um navegador em um container endurecido: `--cap-drop ALL`,
   `--security-opt no-new-privileges`, `--read-only`, `--network none` com um proxy que
   injeta a chave de API.
6. Guarde os resultados no cache entre runs, com o hash da linha do roteiro como chave,
   porque os renders de agente são lentos ou pagos.
7. Preencha os placeholders de verify `collage.qa` e `onetake.continuity`.
8. Inclua o custo do agente na checagem de orçamento por run (`max_cost_usd` hoje só é
   conferido antes das chamadas de LLM).

## Pendências por skill

| Skill | Resolver antes de implementar |
|---|---|
| gbro-collage-broll | O modelo de vídeo padrão do Google que ela usa foi desativado; o corpo da requisição para `gemini-omni-1.1-flash`, o preço por segundo, as cotas e os termos comerciais do Google para vídeo gerado precisam ser confirmados; não há gerador de imagem para os stills fora do Codex |
| lemo-opuscar | Qualidade em retrato não testada; 30 a 60 minutos de agente por filme; precisa de ffmpeg 7 ou mais novo |
| onetake | Não comercial, a menos que uma licença Pro esteja registrada; o verificador dela mede em 1920x1080 |

Confira também o JSON de configuração do sandbox e o tipo `SandboxSettings` do SDK em
Python antes de escrever as regras do passo 3.

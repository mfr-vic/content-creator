# Como instalar e usar o Kokoro

O Kokoro-82M é o narrador padrão (`tts.engine: kokoro`). A licença é Apache-2.0, a saída é
mono em 24 kHz e, em inglês, ele entrega os timestamps por palavra sem custo extra
([model card](https://huggingface.co/hexgrad/Kokoro-82M)).

## 1. Instale o extra

```bash
uv sync --locked --dev --extra tts-kokoro
```

Isso instala `kokoro>=0.9.4,<0.10` e `soundfile`, que trazem o PyTorch junto. O wheel do
`kokoro` só suporta Python abaixo de 3.13, um dos motivos de o projeto fixar a versão 3.12.

No Windows, `uv sync --extra tts-kokoro` instala o PyTorch, que ocupa vários GB. Reserve
espaço em disco e tempo de download.

## 2. Instale o espeak-ng

O fonemizador do Kokoro precisa do pacote de sistema `espeak-ng`:

```bash
sudo apt-get install -y espeak-ng      # Debian, Ubuntu, the dev container, CI
```

Em outros sistemas, instale o espeak-ng a partir do projeto dele e confira se está no
`PATH`. `uv run storyforge doctor` informa se o `espeak-ng` foi encontrado e se o Kokoro
importa.

O espeak-ng é GPL-3.0. O registro o marca como utilizável comercialmente porque o
Storyforge o executa como processo separado, sem linkar nem redistribuir.

## 3. Primeira execução

A primeira síntese baixa os pesos do modelo do Hugging Face (`hexgrad/Kokoro-82M`), então
a primeira etapa de voz precisa de rede. As execuções seguintes usam o cache do Hugging
Face, e cada linha sintetizada também fica no cache entre runs do Storyforge
(`<cache>/storyforge/tts/<key>.wav`), com chave formada por texto, voz, velocidade, versão
do engine e idioma.

```bash
uv run storyforge run "Why octopuses have three hearts"
```

Não precisa da flag `--tts`; o Kokoro é o padrão.

## Configurações

| Chave | Padrão | Observações |
|---|---|---|
| `tts.voice` | `af_heart` | Nota A no `VOICES.md` do Kokoro; uma lista separada por vírgulas, como `af_heart,af_bella`, mistura vozes |
| `tts.speed` | `1.0` | |
| `tts.lang_code` | `a` | `a` inglês americano, `b` inglês britânico; também `e`, `f`, `h`, `i`, `p`, `j`, `z` |
| `tts.aligner` | `native` | Usado só quando o engine não entrega os tempos das palavras |

## Timestamps por palavra

Com `lang_code` `a` ou `b`, o Kokoro devolve `start_ts` e `end_ts` por token. O Storyforge
soma o deslocamento acumulado quando uma linha gera vários chunks, cola no termo anterior
os tokens de pontuação que vêm sem tempo e depois reconcilia os tokens com as palavras
exibidas.

O código de timestamps do Kokoro tem um TODO upstream sobre um deslocamento de 3 frames no
início dos chunks. Espere erros de dezenas de milissegundos nesses pontos.

Os outros idiomas não trazem timestamps. Nesse caso:

- `aligner: native` cai para uma estimativa proporcional ao número de caracteres e emite um
  aviso por linha;
- `aligner: faster-whisper` transcreve cada linha e faz o alinhamento. O faster-whisper não
  está em nenhum extra; instale com `uv pip install faster-whisper`. Ele é MIT e está
  liberado no registro;
- `aligner: ctc` falha: os pesos CTC padrão são CC-BY-NC e não existe adapter.

## Limites

- O Kokoro funciona melhor com cerca de 100 a 200 tokens por chamada e pior abaixo de uns
  10 a 20. O Storyforge faz uma chamada de síntese por linha e não agrupa linhas curtas.
- Homógrafos como "bass", "bow", "lead" e "wind" não são desambiguados. Use o override
  inline do Kokoro no texto do roteiro, por exemplo `[Kokoro](/kˈOkəɹO/)`.
- A síntese roda no próprio processo, na CPU, a menos que o PyTorch encontre uma GPU. Em
  um notebook só com CPU, uma linha de 4 segundos leva dezenas de segundos.
- O job de CI que instala o Kokoro é só manual (`workflow_dispatch`).

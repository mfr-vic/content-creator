# Léxicos

Listas de palavras mantidas pelo projeto. Versione as listas junto com as regras que as
leem.

| Arquivo | Usado por | Observação |
|---|---|---|
| `staging.txt` | `arc.staging_falls` | Artigos e preposições; aproxima o staging do LIWC (DET com PronType=Art mais ADP) |
| `plot_progression.txt` | `arc.plot_rises` | Pronomes, auxiliares, negações e conjunções, mais uma lista fechada de advérbios |
| `cognitive_tension.txt` | `arc.tension_peak` | Lista inicial; aproxima os processos cognitivos do LIWC |
| `concrete.txt` | `hook.specificity`, metas flexíveis de estilo | Lista inicial pequena de substantivos físicos e sensoriais; amplie |
| `banned_phrases.txt` | `hook.banned_phrases` | Frases prontas de clickbait |
| `negative.txt` | `ethics.negativity` | Lista inicial pequena de palavras fortemente negativas |
| `imperative_verbs.txt` | `imperative_rate` de estilo | Verbos em início de frase contados como imperativos |

As listas do LIWC2015 são proprietárias e o NRC-VAD é só para pesquisa, então nenhum dos
dois vem junto. Todo número calculado a partir destas listas é indicativo.

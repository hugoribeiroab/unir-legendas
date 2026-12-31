# Como publicar uma versão

1. Envie os arquivos alterados para este repositório.
2. Abra **Actions > Publicar versão > Run workflow**.
3. Digite um número maior que o último, sempre com três partes (2.0.1, 2.1.0), e o que mudou.
4. Espere ficar verde. A versão aparece em **Releases**, e os apps instalados passam a avisar.

O GitHub gera os três apps (Windows, Mac Apple Silicon e Mac Intel), abre e testa cada um num
computador de verdade (os dois modos, H.264, H.265 e todos os idiomas) e só publica se todos
passarem. Se ficar vermelho, nada foi publicado: abra a etapa que
falhou para ver o motivo.

Que número usar: só correções, mude o último (2.0.**1**); recurso novo, o do meio (2.**1**.0).

## Como a atualização funciona

`atualizador.py` lê a última versão publicada, baixa o arquivo e confere o tamanho e a soma
SHA-256 informados pelo GitHub antes de trocar. Só aceita arquivos deste repositório.
Quem controla esta conta controla o que os apps instalam: mantenha a verificação em duas etapas
ligada e não aceite colaboradores que você não conhece.

Não mude o nome dos arquivos publicados (`ARQUIVOS` em `atualizador.py`), nem o nome do
repositório: as versões já instaladas procuram por eles.

## Gerar o app no próprio Mac

Com o Python 3.13 instalado, na pasta do projeto:

```bash
./ferramentas/gerar_mac.sh
```

O app do chip daquele Mac fica em `dist/`. O script usa `ferramentas/mac/montar.py`, que baixa
tudo com versão e soma fixas. Ao trocar o ffmpeg de Mac, mude `FFMPEG` nesse arquivo,
`FFMPEG_VERSAO` em `unir_legendas_app.py`, a lista `bibliotecas-mac.tsv`, o README e a etapa
Publicar em `.github/workflows/publicar.yml`.

O código é um só. O que for só de um sistema fica atrás de `os.name == "nt"` ou `MAC`.

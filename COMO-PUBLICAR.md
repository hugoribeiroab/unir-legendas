# Como publicar uma versão

1. Envie os arquivos alterados para este repositório.
2. Abra **Actions > Publicar versão > Run workflow**.
3. Digite um número maior que o último, sempre com três partes (2.0.1, 2.1.0), e o que mudou.
4. Espere ficar verde. A versão aparece em **Releases**, e os apps instalados passam a avisar.

O GitHub gera o app, abre e testa num Windows de verdade (os dois modos, H.264, H.265 e todos os
idiomas) e só publica se tudo passar. Se ficar vermelho, nada foi publicado: abra a etapa que
falhou para ver o motivo.

Que número usar: só correções, mude o último (2.0.**1**); recurso novo, o do meio (2.**1**.0).

## Como a atualização funciona

`atualizador.py` lê a última versão publicada, baixa o arquivo e confere o tamanho e a soma
SHA-256 informados pelo GitHub antes de trocar. Só aceita arquivos deste repositório.
Quem controla esta conta controla o que os apps instalam: mantenha a verificação em duas etapas
ligada e não aceite colaboradores que você não conhece.

Não mude o nome dos arquivos publicados (`ARQUIVOS` em `atualizador.py`), nem o nome do
repositório: as versões já instaladas procuram por eles.

## Incluir o Mac

O código do Mac foi adaptado à parte e precisa ser juntado aqui. No Mac:

1. Clone este repositório e aplique as adaptações de Mac por cima, sem mudar o Windows.
   Tudo o que for só de um sistema deve ficar atrás de `os.name == "nt"` ou
   `sys.platform == "darwin"`.
2. Crie `ferramentas/gerar_mac.sh`, que baixa o ffmpeg conferindo a soma, gera o `.app`, assina
   com `codesign -s -` e compacta com `ditto -c -k --keepParent` em
   `dist/Unir-Legendas-Mac-Apple-Silicon.zip` e `dist/Unir-Legendas-Mac-Intel.zip`.
3. Em `.github/workflows/publicar.yml`, crie o job `mac` (runners de Apple Silicon e de Intel),
   rode o app gerado com `--autoteste relatorio.txt` e mude para `needs: [windows, mac]`.
4. Teste em `atualizador.py` a parte de Mac, que ainda não foi testada: troca do `.app`, app
   aberto direto da pasta Downloads (AppTranslocation) e certificados HTTPS no app empacotado.
5. Ajuste a etapa Publicar e o README, que hoje só falam do Windows e do ffmpeg dele.

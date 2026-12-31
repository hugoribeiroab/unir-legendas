# Unir Legendas

Junta vídeos e legendas em um só arquivo, em poucos cliques. Um de cada vez ou vários de uma vez.

![Tela principal do Unir Legendas, com três vídeos e suas legendas na lista](telas/principal.png)

## Baixar

[**Baixar a versão mais nova**](../../releases/latest)

O app avisa quando sai uma versão nova e se atualiza com um clique. Não precisa instalar nada
além dele.

### No Windows

Baixe `Unir-Legendas-Windows.exe` e dê dois cliques.
Se aparecer "O Windows protegeu o computador", clique em **Mais informações** e em
**Executar assim mesmo**: o aviso aparece porque o app não tem assinatura digital paga.

### No Mac

Precisa do macOS 12 ou mais novo. Em **menu Apple > Sobre Este Mac**, veja qual baixar:

- Chip Apple (M1 ou mais novo): `Unir-Legendas-Mac-Apple-Silicon.zip`
- Processador Intel: `Unir-Legendas-Mac-Intel.zip`

Abra o arquivo baixado e arraste o **Unir Legendas** para a pasta **Aplicativos**. Na primeira
vez, o macOS bloqueia o app, porque ele não tem assinatura digital paga:

1. Abra o app. Quando o aviso aparecer, feche-o sem mover o app para o Lixo.
2. Vá em **Ajustes do Sistema > Privacidade e Segurança** e desça até o fim.
3. Clique em **Abrir Mesmo Assim** e confirme.

Se o macOS pedir acesso à pasta Downloads, permita: é nela que os vídeos prontos são salvos.

## O que ele faz

- **Legenda fixa (MP4):** gravada na imagem, aparece em qualquer aparelho.
- **Legenda opcional (MKV):** liga e desliga no player, sem perder qualidade.
- Usa a placa de vídeo (NVIDIA, Intel, AMD ou Apple) quando ela é compatível.
- Grava em H.264 ou H.265 e converte vídeos HDR para as cores comuns.
- Forma os pares de vídeo e legenda pelo nome ou pelo número do episódio.
- Em português, alemão, inglês, espanhol, francês, russo e chinês (simplificado e tradicional).

Os vídeos não saem do seu computador. O app só acessa a internet para procurar versões novas
no GitHub, e isso pode ser desligado na engrenagem.

## Licença

Este projeto é distribuído sob a [GPLv3](LICENSE). O app inclui o
[FFmpeg](https://ffmpeg.org), também sob a GPLv3:

- Windows, FFmpeg 9.0.2: [código-fonte](https://github.com/FFmpeg/FFmpeg/tree/n9.0.2),
  [compilação usada](https://github.com/GyanD/codexffmpeg/releases/tag/9.0.2) e
  [bibliotecas incluídas](bibliotecas.tsv).
- Mac, jellyfin-ffmpeg 8.1.4, com as alterações do projeto Jellyfin:
  [código-fonte](https://github.com/jellyfin/jellyfin-ffmpeg/tree/v8.1.4-1),
  [compilação usada](https://github.com/jellyfin/jellyfin-ffmpeg/releases/tag/v8.1.4-1) e
  [bibliotecas incluídas](bibliotecas-mac.tsv).

Para publicar uma versão, veja [COMO-PUBLICAR.md](COMO-PUBLICAR.md).

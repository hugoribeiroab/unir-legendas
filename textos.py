"""Textos do aplicativo em todos os idiomas."""
import re
import subprocess
import sys

# Português primeiro; os demais em ordem alfabética do nome que aparece no botão.
# Código: (nome no próprio idioma, código da faixa de legenda, codificação antiga das legendas)
IDIOMAS = {
    "pt": ("Português", "por", "cp1252"),
    "de": ("Deutsch", "ger", "cp1252"),
    "en": ("English", "eng", "cp1252"),
    "es": ("Español", "spa", "cp1252"),
    "fr": ("Français", "fre", "cp1252"),
    "ru": ("Русский", "rus", "cp1251"),
    "zh": ("简体中文", "chi", "gb18030"),
    "zt": ("繁體中文", "chi", "cp950"),
}
atual = "pt"

# Cada linha traz as traduções nesta ordem: pt, es, fr, en, de, zh, ru.
# O chinês tradicional (zt) fica em TRADICIONAL, mais abaixo.
ORDEM = ("pt", "es", "fr", "en", "de", "zh", "ru")
TEXTOS = {
    # tela inicial
    "lema": (
        "Junte um vídeo e uma legenda em um só arquivo.",
        "Une un vídeo y un subtítulo en un solo archivo.",
        "Réunissez une vidéo et ses sous-titres dans un seul fichier.",
        "Combine a video and its subtitles into a single file.",
        "Video und Untertitel in einer einzigen Datei vereinen.",
        "将视频和字幕合并为一个文件。",
        "Объедините видео и субтитры в один файл."),
    "passo1": (
        "Escolha o vídeo e a legenda. Pode ser mais de um de cada vez.",
        "Elige el vídeo y el subtítulo. Puedes elegir varios a la vez.",
        "Choisissez la vidéo et les sous-titres. Vous pouvez en choisir plusieurs.",
        "Choose the video and the subtitles. You can pick several at once.",
        "Video und Untertitel auswählen. Auch mehrere auf einmal sind möglich.",
        "选择视频和字幕，可一次选择多个。",
        "Выберите видео и субтитры. Можно выбрать сразу несколько."),
    "passo2": (
        "Decida se a legenda fica fixa na imagem ou se pode ser desligada.",
        "Decide si el subtítulo queda fijo en la imagen o se puede desactivar.",
        "Décidez si les sous-titres sont incrustés dans l’image ou désactivables.",
        "Decide whether the subtitles stay on the picture or can be turned off.",
        "Festlegen, ob die Untertitel fest im Bild stehen oder abschaltbar sind.",
        "决定字幕是固定在画面上，还是可以关闭。",
        "Решите, будут ли субтитры вшиты в изображение или отключаемы."),
    "passo3": (
        "Clique em Unir e acompanhe o progresso.",
        "Haz clic en Unir y sigue el progreso.",
        "Cliquez sur Fusionner et suivez la progression.",
        "Click Merge and follow the progress.",
        "Auf „Zusammenfügen“ klicken und den Fortschritt verfolgen.",
        "点击“合并”并查看进度。",
        "Нажмите «Объединить» и следите за ходом работы."),
    "privacidade": (
        "Seus vídeos não saem do seu computador, e os originais não são alterados.",
        "Tus vídeos no salen de tu equipo, y los originales no se modifican.",
        "Vos vidéos ne quittent pas votre ordinateur, et les originaux ne sont pas modifiés.",
        "Your videos never leave your computer, and the originals are not changed.",
        "Ihre Videos verlassen Ihren Computer nicht, und die Originale bleiben unverändert.",
        "您的视频不会离开您的电脑，原始文件也不会被更改。",
        "Ваши видео не покидают компьютер, а исходные файлы не изменяются."),
    "idioma": ("Idioma", "Idioma", "Langue", "Language", "Sprache", "语言", "Язык"),
    "comecar": ("Começar", "Empezar", "Commencer", "Get started", "Los geht’s", "开始", "Начать"),

    # tela principal
    "video": ("Vídeo", "Vídeo", "Vidéo", "Video", "Video", "视频", "Видео"),
    "legenda": ("Legenda", "Subtítulo", "Sous-titres", "Subtitles", "Untertitel", "字幕",
                "Субтитры"),
    "escolher": ("Escolher…", "Elegir…", "Choisir…", "Choose…", "Auswählen…", "选择…", "Выбрать…"),
    "nenhum_arquivo": (
        "Nenhum arquivo escolhido", "Ningún archivo elegido", "Aucun fichier choisi",
        "No file chosen", "Keine Datei ausgewählt", "未选择文件", "Файл не выбран"),
    "fixa": (
        "Legenda fixa (MP4)", "Subtítulo fijo (MP4)", "Sous-titres incrustés (MP4)",
        "Permanent subtitles (MP4)", "Feste Untertitel (MP4)", "固定字幕 (MP4)",
        "Вшитые субтитры (MP4)"),
    "fixa_dica": (
        "Aparece sempre, em qualquer aparelho. Demora mais.",
        "Aparece siempre, en cualquier dispositivo. Tarda más.",
        "Toujours visibles, sur tous les appareils. Plus long.",
        "Always visible, on any device. Takes longer.",
        "Immer sichtbar, auf jedem Gerät. Dauert länger.",
        "在任何设备上始终显示，耗时较长。",
        "Видны всегда и на любом устройстве. Занимает больше времени."),
    "opcional": (
        "Legenda opcional (MKV)", "Subtítulo opcional (MKV)", "Sous-titres facultatifs (MKV)",
        "Optional subtitles (MKV)", "Optionale Untertitel (MKV)", "可选字幕 (MKV)",
        "Отключаемые субтитры (MKV)"),
    "opcional_dica": (
        "Liga e desliga no player. Fica pronta em instantes, sem perder qualidade.\n"
        "Pode não ser compatível com algumas TVs e celulares.",
        "Se activa y desactiva en el reproductor. Listo en instantes, sin perder calidad.\n"
        "Puede no ser compatible con algunos televisores y teléfonos.",
        "Activables dans le lecteur. Prêt en quelques instants, sans perte de qualité.\n"
        "Peut être incompatible avec certains téléviseurs et téléphones.",
        "Turn them on or off in the player. Ready in moments, with no quality loss.\n"
        "May not work on some TVs and phones.",
        "Im Player ein- und ausschaltbar. In wenigen Augenblicken fertig, ohne Qualitätsverlust.\n"
        "Funktioniert auf manchen Fernsehern und Handys eventuell nicht.",
        "可在播放器中开启或关闭，很快完成，画质无损。\n"
        "可能与部分电视和手机不兼容。",
        "Включаются и выключаются в плеере. Готово за считаные секунды, без потери качества.\n"
        "Может не работать на некоторых телевизорах и телефонах."),
    "abrir_pasta": ("Abrir pasta", "Abrir carpeta", "Ouvrir le dossier", "Open folder",
                    "Ordner öffnen", "打开文件夹", "Открыть папку"),
    "unir": ("Unir", "Unir", "Fusionner", "Merge", "Zusammenfügen", "合并", "Объединить"),
    "cancelar": ("Cancelar", "Cancelar", "Annuler", "Cancel", "Abbrechen", "取消", "Отмена"),
    "fechar": ("Fechar", "Cerrar", "Fermer", "Close", "Schließen", "关闭", "Закрыть"),
    "escolha_ambos": (
        "Escolha o vídeo e a legenda.", "Elige el vídeo y el subtítulo.",
        "Choisissez la vidéo et les sous-titres.", "Choose the video and the subtitles.",
        "Bitte Video und Untertitel auswählen.", "请选择视频和字幕。",
        "Выберите видео и субтитры."),
    "falta_legenda": (
        "Agora escolha a legenda.", "Ahora elige el subtítulo.",
        "Choisissez maintenant les sous-titres.", "Now choose the subtitles.",
        "Jetzt die Untertitel auswählen.", "现在请选择字幕。", "Теперь выберите субтитры."),
    "falta_video": (
        "Agora escolha o vídeo.", "Ahora elige el vídeo.", "Choisissez maintenant la vidéo.",
        "Now choose the video.", "Jetzt das Video auswählen.", "现在请选择视频。",
        "Теперь выберите видео."),
    "tudo_certo": (
        "Tudo certo. Será salvo em: {pasta}", "Todo listo. Se guardará en: {pasta}",
        "Tout est prêt. Enregistrement dans : {pasta}", "All set. It will be saved to: {pasta}",
        "Alles bereit. Speicherort: {pasta}", "准备就绪。将保存到：{pasta}",
        "Всё готово. Папка сохранения: {pasta}"),
    "titulo_video": ("Escolha o vídeo", "Elige el vídeo", "Choisissez la vidéo",
                     "Choose the video", "Video auswählen", "选择视频", "Выберите видео"),
    "titulo_legenda": (
        "Escolha a legenda", "Elige el subtítulo", "Choisissez les sous-titres",
        "Choose the subtitles", "Untertitel auswählen", "选择字幕", "Выберите субтитры"),
    "tipo_videos": ("Vídeos", "Vídeos", "Vidéos", "Videos", "Videos", "视频", "Видео"),
    "tipo_legendas": ("Legendas", "Subtítulos", "Sous-titres", "Subtitles", "Untertitel", "字幕",
                      "Субтитры"),

    # andamento
    "preparando": ("Preparando…", "Preparando…", "Préparation…", "Preparing…", "Vorbereitung…",
                   "正在准备…", "Подготовка…"),
    "analisando": (
        "Analisando o vídeo…", "Analizando el vídeo…", "Analyse de la vidéo…",
        "Analyzing the video…", "Video wird analysiert…", "正在分析视频…", "Анализ видео…"),
    "unindo": ("Unindo: {pct}", "Uniendo: {pct}", "Fusion : {pct}", "Merging: {pct}",
               "Zusammenfügen: {pct}", "正在合并：{pct}", "Объединение: {pct}"),
    "unindo_cpu": (
        "Unindo no processador: {pct}", "Uniendo con el procesador: {pct}",
        "Fusion avec le processeur : {pct}", "Merging on the processor: {pct}",
        "Zusammenfügen mit dem Prozessor: {pct}", "正在使用处理器合并：{pct}",
        "Объединение на процессоре: {pct}"),
    "unindo_gpu": (
        "Unindo na placa de vídeo{marca}: {pct}", "Uniendo con la tarjeta gráfica{marca}: {pct}",
        "Fusion avec la carte graphique{marca} : {pct}",
        "Merging on the graphics card{marca}: {pct}",
        "Zusammenfügen mit der Grafikkarte{marca}: {pct}", "正在使用显卡{marca}合并：{pct}",
        "Объединение на видеокарте{marca}: {pct}"),
    "faltam": (
        ", faltam cerca de {tempo}", ", faltan unos {tempo}", ", il reste environ {tempo}",
        ", about {tempo} left", ", noch etwa {tempo}", "，剩余约 {tempo}",
        ", осталось около {tempo}"),
    "seg": ("{s} s", "{s} s", "{s} s", "{s} s", "{s} s", "{s} 秒", "{s} с"),
    "min_seg": ("{m} min {s:02d} s", "{m} min {s:02d} s", "{m} min {s:02d} s",
                "{m} min {s:02d} s", "{m} min {s:02d} s", "{m} 分 {s:02d} 秒",
                "{m} мин {s:02d} с"),
    "hora_min": ("{h} h {m:02d} min", "{h} h {m:02d} min", "{h} h {m:02d} min",
                 "{h} h {m:02d} min", "{h} h {m:02d} min", "{h} 小时 {m:02d} 分",
                 "{h} ч {m:02d} мин"),
    "pronto": ("Pronto ({detalhes}): {nome}", "Listo ({detalhes}): {nome}",
               "Terminé ({detalhes}) : {nome}", "Done ({detalhes}): {nome}",
               "Fertig ({detalhes}): {nome}", "完成（{detalhes}）：{nome}",
               "Готово ({detalhes}): {nome}"),
    "onde_cpu": ("no processador", "con el procesador", "avec le processeur", "on the processor",
                 "mit dem Prozessor", "处理器", "на процессоре"),
    "onde_gpu": (
        "na placa de vídeo{marca}", "con la tarjeta gráfica{marca}",
        "avec la carte graphique{marca}", "on the graphics card{marca}",
        "mit der Grafikkarte{marca}", "显卡{marca}", "на видеокарте{marca}"),
    "hdr_convertido": ("HDR convertido", "HDR convertido", "HDR converti", "HDR converted",
                       "HDR umgewandelt", "HDR 已转换", "HDR преобразован"),
    "cancelando": ("Cancelando…", "Cancelando…", "Annulation…", "Canceling…",
                   "Wird abgebrochen…", "正在取消…", "Отмена…"),
    "cancelado": (
        "Cancelado. Nenhum arquivo foi criado.", "Cancelado. No se creó ningún archivo.",
        "Annulé. Aucun fichier n’a été créé.", "Canceled. No file was created.",
        "Abgebrochen. Es wurde keine Datei erstellt.", "已取消，未创建任何文件。",
        "Отменено. Файл не создан."),
    "nao_deu": (
        "Não deu certo. Os originais não foram alterados.",
        "No funcionó. Los originales no se modificaron.",
        "Échec. Les fichiers d’origine n’ont pas été modifiés.",
        "It didn’t work. The originals were not changed.",
        "Das hat nicht geklappt. Die Originale wurden nicht verändert.",
        "操作失败，原始文件未被更改。", "Не получилось. Исходные файлы не изменены."),
    "sufixo": ("legendado", "subtitulado", "sous-titré", "subtitled", "mit Untertiteln",
               "带字幕", "с субтитрами"),

    # vários vídeos
    "varios_videos": (
        "{n} vídeos escolhidos", "{n} vídeos elegidos", "{n} vidéos choisies", "{n} videos chosen",
        "{n} Videos ausgewählt", "已选择 {n} 个视频", "Выбрано видео: {n}"),
    "varias_legendas": (
        "{n} legendas escolhidas", "{n} subtítulos elegidos", "{n} fichiers de sous-titres choisis",
        "{n} subtitle files chosen", "{n} Untertiteldateien ausgewählt", "已选择 {n} 个字幕",
        "Выбрано файлов субтитров: {n}"),
    "com_legenda": (
        "{n} de {total} vídeos com legenda", "{n} de {total} vídeos con subtítulo",
        "{n} vidéos sur {total} avec sous-titres", "{n} of {total} videos have subtitles",
        "{n} von {total} Videos mit Untertiteln", "{total} 个视频中有 {n} 个已配字幕",
        "Видео с субтитрами: {n} из {total}"),
    "situacao": ("Situação", "Estado", "État", "Status", "Status", "状态", "Состояние"),
    "sem_legenda": ("Sem legenda", "Sin subtítulo", "Sans sous-titres", "No subtitles",
                    "Ohne Untertitel", "无字幕", "Нет субтитров"),
    "na_fila": ("Na fila", "En cola", "En attente", "Queued", "Wartet", "排队中", "В очереди"),
    "item_pronto": ("Pronto", "Listo", "Terminé", "Done", "Fertig", "完成", "Готово"),
    "item_falhou": ("Falhou", "Falló", "Échec", "Failed", "Fehler", "失败", "Ошибка"),
    "dica_lista": (
        "Dois cliques numa linha escolhem ou trocam a legenda.",
        "Haz doble clic en una fila para elegir o cambiar el subtítulo.",
        "Double-cliquez sur une ligne pour choisir ou changer les sous-titres.",
        "Double-click a row to choose or change its subtitles.",
        "Doppelklick auf eine Zeile wählt oder ändert die Untertitel.",
        "双击某一行可选择或更换字幕。",
        "Дважды щёлкните строку, чтобы выбрать или сменить субтитры."),
    "vao_pular": (
        "Sem legenda, serão pulados: {n}.", "Sin subtítulo, se omitirán: {n}.",
        "Sans sous-titres, ignorées : {n}.", "Without subtitles, will be skipped: {n}.",
        "Ohne Untertitel, werden übersprungen: {n}.", "无字幕、将跳过：{n}。",
        "Без субтитров, будут пропущены: {n}."),
    "posicao": ("{i} de {n}. ", "{i} de {n}. ", "{i} sur {n}. ", "{i} of {n}. ", "{i} von {n}. ",
                "第 {i} 个，共 {n} 个。", "{i} из {n}. "),
    "lote_pronto": (
        "Pronto: {ok} de {n} vídeos.", "Listo: {ok} de {n} vídeos.",
        "Terminé : {ok} vidéos sur {n}.", "Done: {ok} of {n} videos.",
        "Fertig: {ok} von {n} Videos.", "完成：{n} 个视频中的 {ok} 个。", "Готово видео: {ok} из {n}."),
    "lote_cancelado": (
        "Cancelado. Ficaram prontos: {ok} de {n}.", "Cancelado. Terminados: {ok} de {n}.",
        "Annulé. Terminées : {ok} sur {n}.", "Canceled. Finished: {ok} of {n}.",
        "Abgebrochen. Fertig: {ok} von {n}.", "已取消。已完成 {ok} 个，共 {n} 个。",
        "Отменено. Готово: {ok} из {n}."),

    # mensagens
    "erro_unir": (
        "Não foi possível unir", "No se pudo unir", "Fusion impossible", "Could not merge",
        "Zusammenfügen nicht möglich", "无法合并", "Не удалось объединить"),
    "erro_salvar": (
        "Não foi possível salvar", "No se pudo guardar", "Enregistrement impossible",
        "Could not save", "Speichern nicht möglich", "无法保存", "Не удалось сохранить"),
    "erro_codigo": (
        "O ffmpeg parou com o código {codigo}.", "ffmpeg se detuvo con el código {codigo}.",
        "ffmpeg s’est arrêté avec le code {codigo}.", "ffmpeg stopped with code {codigo}.",
        "ffmpeg wurde mit Code {codigo} beendet.", "ffmpeg 已停止，代码 {codigo}。",
        "ffmpeg остановился с кодом {codigo}."),
    "erro_dolby": (
        "Este vídeo usa um tipo de Dolby Vision (perfil 5) cujas cores não podem ser convertidas "
        "aqui.\n\nUse a Legenda opcional (MKV), que não mexe na imagem.",
        "Este vídeo usa un tipo de Dolby Vision (perfil 5) cuyos colores no se pueden convertir "
        "aquí.\n\nUsa el Subtítulo opcional (MKV), que no modifica la imagen.",
        "Cette vidéo utilise un type de Dolby Vision (profil 5) dont les couleurs ne peuvent pas "
        "être converties ici.\n\nUtilisez les Sous-titres facultatifs (MKV), qui ne modifient "
        "pas l’image.",
        "This video uses a type of Dolby Vision (profile 5) whose colors can’t be converted "
        "here.\n\nUse Optional subtitles (MKV), which leaves the picture untouched.",
        "Dieses Video verwendet eine Art von Dolby Vision (Profil 5), deren Farben hier nicht "
        "umgewandelt werden können.\n\nBitte „Optionale Untertitel (MKV)“ verwenden; dabei "
        "bleibt das Bild unverändert.",
        "此视频使用的杜比视界类型（配置文件 5）无法在此转换颜色。\n\n请使用“可选字幕 (MKV)”，"
        "它不会改动画面。",
        "В этом видео используется вид Dolby Vision (профиль 5), цвета которого здесь нельзя "
        "преобразовать.\n\nВыберите «Отключаемые субтитры (MKV)»: изображение не изменится."),
    "sem_ffmpeg": (
        "ffmpeg não encontrado", "No se encontró ffmpeg", "ffmpeg introuvable",
        "ffmpeg not found", "ffmpeg nicht gefunden", "未找到 ffmpeg", "ffmpeg не найден"),
    "sem_ffmpeg_texto": (
        "O programa precisa do ffmpeg. Para instalar, abra o cmd e rode:\n\n{comando}\n\n"
        "Depois feche e abra este programa.",
        "El programa necesita ffmpeg. Para instalarlo, abre cmd y ejecuta:\n\n{comando}\n\n"
        "Después cierra y vuelve a abrir este programa.",
        "Le programme a besoin de ffmpeg. Pour l’installer, ouvrez cmd et exécutez :\n\n"
        "{comando}\n\nPuis fermez et rouvrez ce programme.",
        "This program needs ffmpeg. To install it, open cmd and run:\n\n{comando}\n\n"
        "Then close and reopen this program.",
        "Das Programm benötigt ffmpeg. Zum Installieren cmd öffnen und ausführen:\n\n"
        "{comando}\n\nDanach dieses Programm schließen und neu öffnen.",
        "本程序需要 ffmpeg。请打开 cmd 并运行：\n\n{comando}\n\n然后关闭并重新打开本程序。",
        "Программе нужен ffmpeg. Чтобы установить его, откройте cmd и выполните:\n\n"
        "{comando}\n\nЗатем закройте и снова откройте программу."),
    "sem_pasta": (
        "Pasta de saída não encontrada", "No se encontró la carpeta de salida",
        "Dossier de sortie introuvable", "Output folder not found",
        "Ausgabeordner nicht gefunden", "未找到输出文件夹", "Папка сохранения не найдена"),
    "sem_pasta_texto": (
        "Esta pasta não existe mais ou está desconectada:\n\n{pasta}\n\n"
        "Escolha outra na engrenagem, no canto da janela.",
        "Esta carpeta ya no existe o está desconectada:\n\n{pasta}\n\n"
        "Elige otra en el engranaje, en la esquina de la ventana.",
        "Ce dossier n’existe plus ou est déconnecté :\n\n{pasta}\n\n"
        "Choisissez-en un autre avec la roue dentée, dans le coin de la fenêtre.",
        "This folder no longer exists or is disconnected:\n\n{pasta}\n\n"
        "Choose another one using the gear in the corner of the window.",
        "Dieser Ordner existiert nicht mehr oder ist nicht verbunden:\n\n{pasta}\n\n"
        "Bitte über das Zahnrad in der Fensterecke einen anderen wählen.",
        "此文件夹已不存在或已断开连接：\n\n{pasta}\n\n请点击窗口角落的齿轮选择其他文件夹。",
        "Эта папка больше не существует или отключена:\n\n{pasta}\n\n"
        "Выберите другую, нажав на шестерёнку в углу окна."),
    "fechar_ocupado": (
        "O vídeo ainda não ficou pronto. Cancelar e fechar?",
        "El vídeo aún no está listo. ¿Cancelar y cerrar?",
        "La vidéo n’est pas encore prête. Annuler et fermer ?",
        "The video isn’t ready yet. Cancel and close?",
        "Das Video ist noch nicht fertig. Abbrechen und schließen?",
        "视频尚未完成。要取消并关闭吗？", "Видео ещё не готово. Отменить и закрыть?"),
    "sim": ("Sim", "Sí", "Oui", "Yes", "Ja", "是", "Да"),
    "nao": ("Não", "No", "Non", "No", "Nein", "否", "Нет"),

    # configurações
    "config": ("Configurações", "Configuración", "Paramètres", "Settings", "Einstellungen",
               "设置", "Настройки"),
    "aba_geral": ("Geral", "General", "Général", "General", "Allgemein", "常规", "Общие"),
    "aba_video": ("Legenda fixa", "Subtítulo fijo", "Sous-titres incrustés",
                  "Permanent subtitles", "Feste Untertitel", "固定字幕", "Вшитые субтитры"),
    "trocar": ("Trocar…", "Cambiar…", "Changer…", "Change…", "Ändern…", "更改…", "Изменить…"),
    "pasta_saida": ("Pasta de saída", "Carpeta de salida", "Dossier de sortie", "Output folder",
                    "Ausgabeordner", "输出文件夹", "Папка сохранения"),
    "pasta_saida_dica": (
        "Onde os vídeos com legenda são salvos.", "Donde se guardan los vídeos con subtítulos.",
        "Où les vidéos sous-titrées sont enregistrées.", "Where the subtitled videos are saved.",
        "Hier werden die Videos mit Untertiteln gespeichert.", "带字幕视频的保存位置。",
        "Куда сохраняются видео с субтитрами."),
    "titulo_pasta": (
        "Escolha a pasta de saída", "Elige la carpeta de salida",
        "Choisissez le dossier de sortie", "Choose the output folder", "Ausgabeordner auswählen",
        "选择输出文件夹", "Выберите папку сохранения"),
    "escolher_pasta": ("Escolher pasta…", "Elegir carpeta…", "Choisir un dossier…",
                       "Choose folder…", "Ordner wählen…", "选择文件夹…", "Выбрать папку…"),
    "usar_downloads": (
        "Usar Downloads (padrão)", "Usar Descargas (predeterminado)",
        "Utiliser Téléchargements (par défaut)", "Use Downloads (default)",
        "Downloads verwenden (Standard)", "使用“下载”（默认）",
        "Использовать «Загрузки» (по умолчанию)"),
    "qualidade": ("Qualidade do vídeo", "Calidad del vídeo", "Qualité de la vidéo",
                  "Video quality", "Videoqualität", "视频质量", "Качество видео"),
    "formato": ("Formato do vídeo", "Formato del vídeo", "Format de la vidéo", "Video format",
                "Videoformat", "视频格式", "Формат видео"),
    "rapido": ("Rápido", "Rápido", "Rapide", "Fast", "Schnell", "快速", "Быстро"),
    "rapido_dica": (
        "Usa a placa de vídeo. O mais rápido, com boa qualidade.",
        "Usa la tarjeta gráfica. El más rápido, con buena calidad.",
        "Utilise la carte graphique. Le plus rapide, avec une bonne qualité.",
        "Uses the graphics card. The fastest, with good quality.",
        "Nutzt die Grafikkarte. Am schnellsten, mit guter Qualität.",
        "使用显卡。速度最快，画质良好。",
        "Использует видеокарту. Самый быстрый режим, хорошее качество."),
    "caprichado": ("Caprichado", "Cuidado", "Soigné", "High quality", "Hochwertig", "精细",
                   "Качественно"),
    "caprichado_dica": (
        "Usa a placa de vídeo com mais cuidado na imagem. Tamanho parecido com o do Rápido.",
        "Usa la tarjeta gráfica con más cuidado en la imagen. Tamaño similar al del Rápido.",
        "Utilise la carte graphique en soignant davantage l’image. Taille proche du mode Rapide.",
        "Uses the graphics card with more care for the picture. Similar size to Fast.",
        "Nutzt die Grafikkarte mit mehr Sorgfalt beim Bild. Ähnliche Größe wie „Schnell“.",
        "使用显卡，更注重画面质量。文件大小与“快速”相近。",
        "Использует видеокарту и тщательнее обрабатывает изображение. "
        "Размер примерно как в режиме «Быстро»."),
    "economia": ("Máxima economia", "Máximo ahorro", "Économie maximale", "Smallest file",
                 "Kleinste Datei", "最小体积", "Минимальный размер"),
    "economia_dica": (
        "Usa só o processador. O mais demorado, com o menor arquivo.",
        "Usa solo el procesador. El más lento, con el archivo más pequeño.",
        "Utilise uniquement le processeur. Le plus long, avec le fichier le plus petit.",
        "Uses only the processor. The slowest, with the smallest file.",
        "Nutzt nur den Prozessor. Am langsamsten, mit der kleinsten Datei.",
        "仅使用处理器。耗时最长，文件最小。",
        "Использует только процессор. Самый долгий режим, самый маленький файл."),
    "h264": ("H.264 (padrão)", "H.264 (predeterminado)", "H.264 (par défaut)", "H.264 (default)",
             "H.264 (Standard)", "H.264（默认）", "H.264 (по умолчанию)"),
    "h264_dica": (
        "Toca em quase tudo.", "Se reproduce en casi todo.", "Lisible presque partout.",
        "Plays on almost everything.", "Läuft fast überall.", "几乎所有设备都能播放。",
        "Воспроизводится почти везде."),
    "h265": ("H.265",) * 7,
    "h265_dica": (
        "Arquivo menor. Pode não tocar em aparelhos e navegadores antigos.",
        "Archivo más pequeño. Puede no reproducirse en dispositivos y navegadores antiguos.",
        "Fichier plus petit. Peut être illisible sur des appareils et navigateurs anciens.",
        "Smaller file. May not play on older devices and browsers.",
        "Kleinere Datei. Läuft auf älteren Geräten und Browsern eventuell nicht.",
        "文件更小。较旧的设备和浏览器可能无法播放。",
        "Файл меньше. Может не воспроизводиться на старых устройствах и в старых браузерах."),
    "sem_placa": (
        "Se não houver placa compatível, todos os modos usam o processador.",
        "Si no hay una tarjeta compatible, todos los modos usan el procesador.",
        "Sans carte compatible, tous les modes utilisent le processeur.",
        "If there is no compatible graphics card, all modes use the processor.",
        "Ohne kompatible Grafikkarte nutzen alle Modi den Prozessor.",
        "如果没有兼容的显卡，所有模式都会使用处理器。",
        "Если совместимой видеокарты нет, все режимы используют процессор."),

    # atualizações
    "nova_versao": ("Versão {v} disponível.", "Versión {v} disponible.",
                    "Version {v} disponible.", "Version {v} is available.",
                    "Version {v} ist verfügbar.", "新版本 {v} 可用。", "Доступна версия {v}."),
    "atualizar": ("Atualizar", "Actualizar", "Mettre à jour", "Update", "Aktualisieren", "更新",
                  "Обновить"),
    "novidades": ("Novidades", "Novedades", "Nouveautés", "What’s new", "Neuerungen", "更新内容",
                  "Что нового"),
    "baixando_versao": (
        "Baixando a atualização: {pct}", "Descargando la actualización: {pct}",
        "Téléchargement de la mise à jour : {pct}", "Downloading the update: {pct}",
        "Update wird heruntergeladen: {pct}", "正在下载更新：{pct}", "Загрузка обновления: {pct}"),
    "reiniciando": ("Reiniciando…", "Reiniciando…", "Redémarrage…", "Restarting…",
                    "Wird neu gestartet…", "正在重新启动…", "Перезапуск…"),
    "erro_atualizar": (
        "Não foi possível atualizar", "No se pudo actualizar", "Mise à jour impossible",
        "Could not update", "Update nicht möglich", "无法更新", "Не удалось обновить"),
    "abrir_pagina": (
        "{erro}\n\nAbrir a página de download para atualizar manualmente?",
        "{erro}\n\n¿Abrir la página de descarga para actualizar manualmente?",
        "{erro}\n\nOuvrir la page de téléchargement pour mettre à jour manuellement ?",
        "{erro}\n\nOpen the download page to update manually?",
        "{erro}\n\nDie Download-Seite öffnen, um manuell zu aktualisieren?",
        "{erro}\n\n要打开下载页面手动更新吗？",
        "{erro}\n\nОткрыть страницу загрузки, чтобы обновить вручную?"),
    "atualizacoes": ("Atualizações", "Actualizaciones", "Mises à jour", "Updates", "Updates",
                     "更新", "Обновления"),
    "versao_app": ("Versão instalada: {v}", "Versión instalada: {v}", "Version installée : {v}",
                   "Installed version: {v}", "Installierte Version: {v}", "已安装版本：{v}",
                   "Установленная версия: {v}"),
    "procurar_ao_abrir": (
        "Procurar atualizações ao abrir", "Buscar actualizaciones al abrir",
        "Rechercher les mises à jour à l’ouverture", "Check for updates on startup",
        "Beim Start nach Updates suchen", "启动时检查更新", "Проверять обновления при запуске"),
    "procurar_agora": ("Procurar agora", "Buscar ahora", "Rechercher", "Check now",
                       "Jetzt suchen", "立即检查", "Проверить сейчас"),
    "procurando": ("Procurando…", "Buscando…", "Recherche…", "Checking…", "Suche läuft…",
                   "正在检查…", "Проверка…"),
    "atualizado": (
        "Você já tem a versão mais nova.", "Ya tienes la versión más reciente.",
        "Vous avez déjà la dernière version.", "You already have the latest version.",
        "Sie haben bereits die neueste Version.", "您已在使用最新版本。",
        "У вас уже последняя версия."),
    "sem_conexao": (
        "Não foi possível verificar. Confira a internet.",
        "No se pudo comprobar. Revisa la conexión.",
        "Vérification impossible. Contrôlez la connexion.",
        "Could not check. Check your connection.",
        "Prüfung nicht möglich. Bitte Verbindung prüfen.", "无法检查，请确认网络连接。",
        "Не удалось проверить. Проверьте подключение."),

    # licença
    "rodape": (
        "Usa o FFmpeg {versao}, software livre sob a licença GPLv3.",
        "Usa FFmpeg {versao}, software libre con licencia GPLv3.",
        "Utilise FFmpeg {versao}, logiciel libre sous licence GPLv3.",
        "Uses FFmpeg {versao}, free software under the GPLv3 license.",
        "Nutzt FFmpeg {versao}, freie Software unter der GPLv3-Lizenz.",
        "使用 FFmpeg {versao}，基于 GPLv3 许可证的自由软件。",
        "Использует FFmpeg {versao} — свободное ПО по лицензии GPLv3."),
    "codigo_fonte": ("Código-fonte", "Código fuente", "Code source", "Source code", "Quellcode",
                     "源代码", "Исходный код"),
    "licenca": ("Licença", "Licencia", "Licence", "License", "Lizenz", "许可证", "Лицензия"),
    "licenca_titulo": (
        "Licença do FFmpeg", "Licencia de FFmpeg", "Licence de FFmpeg", "FFmpeg license",
        "FFmpeg-Lizenz", "FFmpeg 许可证", "Лицензия FFmpeg"),
    "licenca_texto": (
        "Este aplicativo inclui o FFmpeg {versao}, sem modificações, na compilação \"essentials\" "
        "de gyan.dev. O FFmpeg é distribuído sob a GNU General Public License, versão 3 ou "
        "posterior, sem nenhuma garantia. Você pode copiá-lo, modificá-lo e redistribuí-lo nos "
        "termos da licença abaixo.",
        "Esta aplicación incluye FFmpeg {versao}, sin modificaciones, en la compilación "
        "\"essentials\" de gyan.dev. FFmpeg se distribuye bajo la GNU General Public License, "
        "versión 3 o posterior, sin ninguna garantía. Puedes copiarlo, modificarlo y "
        "redistribuirlo según los términos de la licencia siguiente.",
        "Cette application inclut FFmpeg {versao}, sans modification, dans la compilation "
        "« essentials » de gyan.dev. FFmpeg est distribué sous la GNU General Public License, "
        "version 3 ou ultérieure, sans aucune garantie. Vous pouvez le copier, le modifier et le "
        "redistribuer selon les termes de la licence ci-dessous.",
        "This app includes FFmpeg {versao}, unmodified, in the \"essentials\" build from "
        "gyan.dev. FFmpeg is distributed under the GNU General Public License, version 3 or "
        "later, without any warranty. You may copy, modify and redistribute it under the terms "
        "of the license below.",
        "Diese App enthält FFmpeg {versao}, unverändert, im „essentials“-Build von gyan.dev. "
        "FFmpeg wird unter der GNU General Public License, Version 3 oder später, ohne jede "
        "Gewährleistung verbreitet. Sie dürfen es gemäß der untenstehenden Lizenz kopieren, "
        "verändern und weitergeben.",
        "本应用包含未经修改的 FFmpeg {versao}，采用 gyan.dev 的 “essentials” 构建版本。FFmpeg "
        "依据 GNU 通用公共许可证第 3 版或更高版本发布，不提供任何担保。您可以按照以下许可证的条款"
        "复制、修改和再分发。",
        "Приложение включает FFmpeg {versao} без изменений, в сборке «essentials» от gyan.dev. "
        "FFmpeg распространяется по GNU General Public License версии 3 или более поздней, без "
        "каких-либо гарантий. Вы можете копировать, изменять и распространять его на условиях "
        "приведённой ниже лицензии."),
    "licenca_texto_mac": (
        "Este aplicativo inclui o jellyfin-ffmpeg {versao}, a versão do FFmpeg com as alterações "
        "do projeto Jellyfin. Ele é distribuído sob a GNU General Public License, versão 3 ou "
        "posterior, sem nenhuma garantia. Você pode copiá-lo, modificá-lo e redistribuí-lo nos "
        "termos da licença abaixo.",
        "Esta aplicación incluye jellyfin-ffmpeg {versao}, la versión de FFmpeg con los cambios "
        "del proyecto Jellyfin. Se distribuye bajo la GNU General Public License, versión 3 o "
        "posterior, sin ninguna garantía. Puedes copiarlo, modificarlo y redistribuirlo según "
        "los términos de la licencia siguiente.",
        "Cette application inclut jellyfin-ffmpeg {versao}, la version de FFmpeg modifiée par le "
        "projet Jellyfin. Elle est distribuée sous la GNU General Public License, version 3 ou "
        "ultérieure, sans aucune garantie. Vous pouvez la copier, la modifier et la redistribuer "
        "selon les termes de la licence ci-dessous.",
        "This app includes jellyfin-ffmpeg {versao}, the version of FFmpeg with the Jellyfin "
        "project’s changes. It is distributed under the GNU General Public License, version 3 or "
        "later, without any warranty. You may copy, modify and redistribute it under the terms "
        "of the license below.",
        "Diese App enthält jellyfin-ffmpeg {versao}, die FFmpeg-Version mit den Änderungen des "
        "Jellyfin-Projekts. Sie wird unter der GNU General Public License, Version 3 oder "
        "später, ohne jede Gewährleistung verbreitet. Sie dürfen sie gemäß der untenstehenden "
        "Lizenz kopieren, verändern und weitergeben.",
        "本应用包含 jellyfin-ffmpeg {versao}，即包含 Jellyfin 项目改动的 FFmpeg 版本。它依据 GNU "
        "通用公共许可证第 3 版或更高版本发布，不提供任何担保。您可以按照以下许可证的条款复制、"
        "修改和再分发。",
        "Приложение включает jellyfin-ffmpeg {versao} — версию FFmpeg с изменениями проекта "
        "Jellyfin. Она распространяется по GNU General Public License версии 3 или более "
        "поздней, без каких-либо гарантий. Вы можете копировать, изменять и распространять её "
        "на условиях приведённой ниже лицензии."),
    "fonte_ffmpeg": (
        "Código-fonte do FFmpeg", "Código fuente de FFmpeg", "Code source de FFmpeg",
        "FFmpeg source code", "FFmpeg-Quellcode", "FFmpeg 源代码", "Исходный код FFmpeg"),
    "pagina_compilacao": (
        "Página da compilação", "Página de la compilación", "Page de la compilation",
        "Build page", "Build-Seite", "构建版本页面", "Страница сборки"),
    "aba_licenca": ("Licença GPLv3", "Licencia GPLv3", "Licence GPLv3", "GPLv3 license",
                    "GPLv3-Lizenz", "GPLv3 许可证", "Лицензия GPLv3"),
    "aba_bibliotecas": (
        "Bibliotecas incluídas", "Bibliotecas incluidas", "Bibliothèques incluses",
        "Included libraries", "Enthaltene Bibliotheken", "包含的库", "Включённые библиотеки"),
    "biblioteca": ("Biblioteca", "Biblioteca", "Bibliothèque", "Library", "Bibliothek", "库",
                   "Библиотека"),
    "versao": ("Versão", "Versión", "Version", "Version", "Version", "版本", "Версия"),
    "nao_informada": ("não informada", "no indicada", "non indiquée", "not stated",
                      "nicht angegeben", "未注明", "не указана"),

    # idiomas da legenda opcional
    "por": ("Português", "Portugués", "Portugais", "Portuguese", "Portugiesisch", "葡萄牙语",
            "Португальский"),
    "spa": ("Espanhol", "Español", "Espagnol", "Spanish", "Spanisch", "西班牙语", "Испанский"),
    "fre": ("Francês", "Francés", "Français", "French", "Französisch", "法语", "Французский"),
    "eng": ("Inglês", "Inglés", "Anglais", "English", "Englisch", "英语", "Английский"),
    "ger": ("Alemão", "Alemán", "Allemand", "German", "Deutsch", "德语", "Немецкий"),
    "chi": ("Chinês", "Chino", "Chinois", "Chinese", "Chinesisch", "中文", "Китайский"),
    "rus": ("Russo", "Ruso", "Russe", "Russian", "Russisch", "俄语", "Русский"),
    "ita": ("Italiano", "Italiano", "Italien", "Italian", "Italienisch", "意大利语",
            "Итальянский"),
    "jpn": ("Japonês", "Japonés", "Japonais", "Japanese", "Japanisch", "日语", "Японский"),
    "kor": ("Coreano", "Coreano", "Coréen", "Korean", "Koreanisch", "韩语", "Корейский"),
}
TRADICIONAL = {
    "nova_versao": "新版本 {v} 可用。",
    "atualizar": "更新",
    "novidades": "更新內容",
    "baixando_versao": "正在下載更新：{pct}",
    "reiniciando": "正在重新啟動…",
    "erro_atualizar": "無法更新",
    "abrir_pagina": "{erro}\n\n要開啟下載頁面手動更新嗎？",
    "atualizacoes": "更新",
    "versao_app": "已安裝版本：{v}",
    "procurar_ao_abrir": "啟動時檢查更新",
    "procurar_agora": "立即檢查",
    "procurando": "正在檢查…",
    "atualizado": "您已在使用最新版本。",
    "sem_conexao": "無法檢查，請確認網路連線。",
    "varios_videos": "已選擇 {n} 個影片",
    "varias_legendas": "已選擇 {n} 個字幕",
    "com_legenda": "{total} 個影片中有 {n} 個已配字幕",
    "situacao": "狀態",
    "sem_legenda": "無字幕",
    "na_fila": "排隊中",
    "item_pronto": "完成",
    "item_falhou": "失敗",
    "dica_lista": "按兩下某一列可選擇或更換字幕。",
    "vao_pular": "無字幕、將略過：{n}。",
    "posicao": "第 {i} 個，共 {n} 個。",
    "lote_pronto": "完成：{n} 個影片中的 {ok} 個。",
    "lote_cancelado": "已取消。已完成 {ok} 個，共 {n} 個。",
    "lema": "將影片和字幕合併為一個檔案。",
    "passo1": "選擇影片和字幕，可一次選擇多個。",
    "passo2": "決定字幕要固定在畫面上，還是可以關閉。",
    "passo3": "點選「合併」並查看進度。",
    "privacidade": "您的影片不會離開您的電腦，原始檔案也不會變更。",
    "idioma": "語言",
    "comecar": "開始",
    "video": "影片",
    "legenda": "字幕",
    "escolher": "選擇…",
    "nenhum_arquivo": "未選擇檔案",
    "fixa": "固定字幕 (MP4)",
    "fixa_dica": "在任何裝置上都會顯示，耗時較長。",
    "opcional": "可選字幕 (MKV)",
    "opcional_dica": "可在播放器中開啟或關閉，很快完成，畫質無損。\n可能與部分電視和手機不相容。",
    "abrir_pasta": "開啟資料夾",
    "unir": "合併",
    "cancelar": "取消",
    "fechar": "關閉",
    "escolha_ambos": "請選擇影片和字幕。",
    "falta_legenda": "現在請選擇字幕。",
    "falta_video": "現在請選擇影片。",
    "tudo_certo": "準備就緒。將儲存到：{pasta}",
    "titulo_video": "選擇影片",
    "titulo_legenda": "選擇字幕",
    "tipo_videos": "影片",
    "tipo_legendas": "字幕",
    "preparando": "正在準備…",
    "analisando": "正在分析影片…",
    "unindo": "正在合併：{pct}",
    "unindo_cpu": "正在使用處理器合併：{pct}",
    "unindo_gpu": "正在使用顯示卡{marca}合併：{pct}",
    "faltam": "，剩餘約 {tempo}",
    "seg": "{s} 秒",
    "min_seg": "{m} 分 {s:02d} 秒",
    "hora_min": "{h} 小時 {m:02d} 分",
    "pronto": "完成（{detalhes}）：{nome}",
    "onde_cpu": "處理器",
    "onde_gpu": "顯示卡{marca}",
    "hdr_convertido": "HDR 已轉換",
    "cancelando": "正在取消…",
    "cancelado": "已取消，未建立任何檔案。",
    "nao_deu": "操作失敗，原始檔案未變更。",
    "sufixo": "含字幕",
    "erro_unir": "無法合併",
    "erro_salvar": "無法儲存",
    "erro_codigo": "ffmpeg 已停止，代碼 {codigo}。",
    "erro_dolby": "此影片使用的杜比視界類型（設定檔 5）無法在此轉換色彩。\n\n"
                  "請使用「可選字幕 (MKV)」，它不會更動畫面。",
    "sem_ffmpeg": "找不到 ffmpeg",
    "sem_ffmpeg_texto": "本程式需要 ffmpeg。請開啟 cmd 並執行：\n\n{comando}\n\n"
                        "然後關閉並重新開啟本程式。",
    "sem_pasta": "找不到輸出資料夾",
    "sem_pasta_texto": "此資料夾已不存在或已中斷連線：\n\n{pasta}\n\n"
                       "請點選視窗角落的齒輪選擇其他資料夾。",
    "fechar_ocupado": "影片尚未完成。要取消並關閉嗎？",
    "sim": "是",
    "nao": "否",
    "config": "設定",
    "aba_geral": "一般",
    "aba_video": "固定字幕",
    "trocar": "變更…",
    "pasta_saida": "輸出資料夾",
    "pasta_saida_dica": "含字幕影片的儲存位置。",
    "titulo_pasta": "選擇輸出資料夾",
    "escolher_pasta": "選擇資料夾…",
    "usar_downloads": "使用「下載」（預設）",
    "qualidade": "影片品質",
    "formato": "影片格式",
    "rapido": "快速",
    "rapido_dica": "使用顯示卡。速度最快，畫質良好。",
    "caprichado": "精細",
    "caprichado_dica": "使用顯示卡，更注重畫面品質。檔案大小與「快速」相近。",
    "economia": "最小檔案",
    "economia_dica": "僅使用處理器。耗時最長，檔案最小。",
    "h264": "H.264（預設）",
    "h264_dica": "幾乎所有裝置都能播放。",
    "h265": "H.265",
    "h265_dica": "檔案更小。較舊的裝置和瀏覽器可能無法播放。",
    "sem_placa": "如果沒有相容的顯示卡，所有模式都會使用處理器。",
    "rodape": "使用 FFmpeg {versao}，採用 GPLv3 授權的自由軟體。",
    "codigo_fonte": "原始碼",
    "licenca": "授權條款",
    "licenca_titulo": "FFmpeg 授權條款",
    "licenca_texto": "本應用程式包含未經修改的 FFmpeg {versao}，採用 gyan.dev 的「essentials」建置版本。"
                     "FFmpeg 依據 GNU 通用公共授權條款第 3 版或更新版本發布，不提供任何擔保。"
                     "您可以依照以下授權條款複製、修改和再散布。",
    "licenca_texto_mac": "本應用程式包含 jellyfin-ffmpeg {versao}，即包含 Jellyfin 專案變更的 FFmpeg "
                         "版本。它依據 GNU 通用公共授權條款第 3 版或更新版本發布，不提供任何擔保。"
                         "您可以依照以下授權條款複製、修改和再散布。",
    "fonte_ffmpeg": "FFmpeg 原始碼",
    "pagina_compilacao": "建置版本頁面",
    "aba_licenca": "GPLv3 授權條款",
    "aba_bibliotecas": "包含的函式庫",
    "biblioteca": "函式庫",
    "versao": "版本",
    "nao_informada": "未註明",
    "por": "葡萄牙語",
    "spa": "西班牙語",
    "fre": "法語",
    "eng": "英語",
    "ger": "德語",
    "chi": "中文",
    "rus": "俄語",
    "ita": "義大利語",
    "jpn": "日語",
    "kor": "韓語",
}
FAIXAS = ("spa", "fre", "eng", "ger", "chi", "rus", "ita", "jpn", "kor")


def T(chave, **valores):
    """Texto no idioma atual."""
    texto = TRADICIONAL[chave] if atual == "zt" else TEXTOS[chave][ORDEM.index(atual)]
    return texto.format(**valores) if valores else texto


def faixas():
    """Idiomas da legenda opcional: português e depois ordem alfabética no idioma atual."""
    return ["por"] + sorted(FAIXAS, key=T)


def escolher(codigo):
    global atual
    atual = codigo


def idioma_do_mac():
    """Primeiro idioma dos Ajustes do Sistema, se o app o tiver; senão, inglês."""
    try:
        lista = subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleLanguages"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=5).stdout.decode()
    except (OSError, subprocess.TimeoutExpired):
        return "en"
    m = re.search(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*", lista)  # ex.: pt-BR, zh-Hant-TW
    partes = m[0].split("-") if m else ["en"]
    if partes[0] == "zh":
        return "zt" if {"Hant", "TW", "HK", "MO"} & set(partes[1:]) else "zh"
    return partes[0] if partes[0] in IDIOMAS else "en"


def idioma_do_sistema():
    """Idioma do Windows, se o app o tiver; senão, inglês."""
    if sys.platform == "darwin":
        return idioma_do_mac()
    try:
        import ctypes
        codigo = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFFFF
    except (AttributeError, OSError):
        return "pt"
    if codigo in (0x0404, 0x0C04, 0x1404):  # Taiwan, Hong Kong e Macau
        return "zt"
    return {0x16: "pt", 0x0A: "es", 0x0C: "fr", 0x09: "en", 0x07: "de", 0x04: "zh",
            0x19: "ru"}.get(codigo & 0x3FF, "en")

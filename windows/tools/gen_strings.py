#!/usr/bin/env python3
"""Generates windows/Strings.cs from the Linux translations (src/hm_i18n.py, src/locale/*.txt)
plus the Windows-only texts below. Run from the repository root: python3 windows/tools/gen_strings.py"""
import os, sys
sys.path.insert(0, "src")
import hm_i18n as i

L = ["sv", "de", "es", "fr", "pl", "pt_BR", "ru"]
WIN = {
 "Exit": ["Avsluta", "Beenden", "Salir", "Quitter", "Zakończ", "Sair", "Выход"],
 "Hypermouse keeps running in the tray.": ["Hypermouse fortsätter köra i systemfältet.", "Hypermouse läuft im Infobereich weiter.",
   "Hypermouse sigue funcionando en la bandeja.", "Hypermouse continue dans la zone de notification.",
   "Hypermouse działa dalej w zasobniku.", "O Hypermouse continua rodando na bandeja.", "Hypermouse продолжает работать в трее."],
 "Programs (.exe)": ["Program (.exe)", "Programme (.exe)", "Programas (.exe)", "Programmes (.exe)", "Programy (.exe)", "Programas (.exe)", "Программы (.exe)"],
 "Browse…": ["Bläddra…", "Durchsuchen…", "Examinar…", "Parcourir…", "Przeglądaj…", "Procurar…", "Обзор…"],
 "Type the program's file name, e.g. game.exe": ["Skriv programmets filnamn, t.ex. spel.exe", "Dateiname des Programms, z. B. spiel.exe",
   "Escribe el nombre del archivo, p. ej. juego.exe", "Nom du fichier du programme, p. ex. jeu.exe", "Nazwa pliku programu, np. gra.exe",
   "Nome do arquivo do programa, ex. jogo.exe", "Имя файла программы, напр. game.exe"],
 "Side buttons 1–12 (MMO mice) need the free Interception driver on Windows.": [
   "Sidoknapp 1–12 (MMO-möss) kräver den fria drivrutinen Interception på Windows.",
   "Seitentasten 1–12 (MMO-Mäuse) brauchen unter Windows den freien Interception-Treiber.",
   "Los botones laterales 1–12 (ratones MMO) necesitan el driver gratuito Interception en Windows.",
   "Les boutons latéraux 1–12 (souris MMO) nécessitent le pilote gratuit Interception sous Windows.",
   "Przyciski boczne 1–12 (myszy MMO) wymagają w Windows darmowego sterownika Interception.",
   "Os botões laterais 1–12 (mouses MMO) precisam do driver gratuito Interception no Windows.",
   "Боковым кнопкам 1–12 (MMO-мыши) в Windows нужен бесплатный драйвер Interception."],
 "See Settings → Mice.": ["Se Inställningar → Möss.", "Siehe Einstellungen → Mäuse.", "Ver Ajustes → Ratones.", "Voir Paramètres → Souris.",
   "Zobacz Ustawienia → Myszy.", "Veja Configurações → Mouses.", "См. Настройки → Мыши."],
 "Switch on your mouse's side keypad under Settings → Mice.": ["Slå på musens sidoknappar under Inställningar → Möss.",
   "Schalte das Seitentastenfeld deiner Maus unter Einstellungen → Mäuse ein.", "Activa el teclado lateral de tu ratón en Ajustes → Ratones.",
   "Activez le pavé latéral de votre souris dans Paramètres → Souris.", "Włącz boczną klawiaturę myszy w Ustawienia → Myszy.",
   "Ative o teclado lateral do mouse em Configurações → Mouses.", "Включите боковую клавиатуру мыши в Настройки → Мыши."],
 "Normal mouse buttons work on every mouse. For side buttons 1–12, switch on your mouse's side keypad here. Press a side button to make it show up.": [
   "Vanliga musknappar fungerar på alla möss. För sidoknapp 1–12 slår du på musens sidoknappar här. Tryck på en sidoknapp så dyker den upp.",
   "Normale Maustasten funktionieren mit jeder Maus. Für die Seitentasten 1–12 schalte hier das Tastenfeld deiner Maus ein. Drücke eine Seitentaste, damit es erscheint.",
   "Los botones normales funcionan con cualquier ratón. Para los laterales 1–12, activa aquí el teclado lateral. Pulsa un botón lateral para que aparezca.",
   "Les boutons normaux fonctionnent avec toute souris. Pour les boutons 1–12, activez ici le pavé latéral. Appuyez sur un bouton latéral pour le voir apparaître.",
   "Zwykłe przyciski działają z każdą myszą. Dla przycisków 1–12 włącz tu boczną klawiaturę myszy. Naciśnij boczny przycisk, aby się pojawiła.",
   "Os botões normais funcionam em qualquer mouse. Para os laterais 1–12, ative aqui o teclado lateral. Aperte um botão lateral para ele aparecer.",
   "Обычные кнопки работают с любой мышью. Для кнопок 1–12 включите здесь боковую клавиатуру мыши. Нажмите боковую кнопку, чтобы она появилась."],
 "Normal mouse buttons, the wheel and back/forward work on every mouse without anything extra.": [
   "Vanliga musknappar, hjulet och bakåt/framåt fungerar på alla möss utan något extra.",
   "Normale Maustasten, das Rad und Zurück/Vor funktionieren mit jeder Maus ohne Extras.",
   "Los botones normales, la rueda y atrás/adelante funcionan con cualquier ratón sin nada extra.",
   "Les boutons normaux, la molette et précédent/suivant fonctionnent avec toute souris sans rien d'autre.",
   "Zwykłe przyciski, kółko oraz wstecz/dalej działają z każdą myszą bez dodatków.",
   "Os botões normais, a roda e voltar/avançar funcionam em qualquer mouse sem nada extra.",
   "Обычные кнопки, колесо и назад/вперёд работают с любой мышью без дополнительных программ."],
 "Hypermouse can install it for you (needs administrator rights and a restart).": [
   "Hypermouse kan installera den åt dig (kräver administratörsrättigheter och omstart).",
   "Hypermouse kann ihn für dich installieren (Administratorrechte und Neustart nötig).",
   "Hypermouse puede instalarlo por ti (requiere permisos de administrador y reiniciar).",
   "Hypermouse peut l'installer pour vous (droits administrateur et redémarrage nécessaires).",
   "Hypermouse może go zainstalować (wymaga uprawnień administratora i restartu).",
   "O Hypermouse pode instalá-lo para você (requer administrador e reinicialização).",
   "Hypermouse может установить его (нужны права администратора и перезагрузка)."],
 "Install…": ["Installera…", "Installieren…", "Instalar…", "Installer…", "Zainstaluj…", "Instalar…", "Установить…"],
 "Restart Windows to finish the installation": ["Starta om Windows för att slutföra installationen", "Starte Windows neu, um die Installation abzuschließen",
   "Reinicia Windows para terminar la instalación", "Redémarrez Windows pour terminer l'installation", "Uruchom ponownie Windows, aby dokończyć instalację",
   "Reinicie o Windows para concluir a instalação", "Перезагрузите Windows, чтобы завершить установку"],
 "Not installed": ["Inte installerad", "Nicht installiert", "No instalado", "Non installé", "Nie zainstalowano", "Não instalado", "Не установлен"],
 "Hypermouse will download the free Interception driver from its official page (github.com/oblitum/Interception) and install it. Windows asks for administrator rights. Restart Windows afterwards.": [
   "Hypermouse laddar ner den fria drivrutinen Interception från dess officiella sida (github.com/oblitum/Interception) och installerar den. Windows frågar efter administratörsrättigheter. Starta om Windows efteråt.",
   "Hypermouse lädt den freien Interception-Treiber von seiner offiziellen Seite (github.com/oblitum/Interception) herunter und installiert ihn. Windows fragt nach Administratorrechten. Danach Windows neu starten.",
   "Hypermouse descargará el driver gratuito Interception de su página oficial (github.com/oblitum/Interception) y lo instalará. Windows pedirá permisos de administrador. Reinicia Windows después.",
   "Hypermouse va télécharger le pilote gratuit Interception depuis sa page officielle (github.com/oblitum/Interception) et l'installer. Windows demande les droits administrateur. Redémarrez Windows ensuite.",
   "Hypermouse pobierze darmowy sterownik Interception z jego oficjalnej strony (github.com/oblitum/Interception) i go zainstaluje. Windows poprosi o uprawnienia administratora. Potem uruchom Windows ponownie.",
   "O Hypermouse vai baixar o driver gratuito Interception da página oficial (github.com/oblitum/Interception) e instalá-lo. O Windows pedirá permissão de administrador. Reinicie o Windows depois.",
   "Hypermouse скачает бесплатный драйвер Interception с официальной страницы (github.com/oblitum/Interception) и установит его. Windows запросит права администратора. Затем перезагрузите Windows."],
 "Continue?": ["Fortsätta?", "Fortfahren?", "¿Continuar?", "Continuer ?", "Kontynuować?", "Continuar?", "Продолжить?"],
 "Downloading…": ["Laddar ner…", "Lädt herunter…", "Descargando…", "Téléchargement…", "Pobieranie…", "Baixando…", "Загрузка…"],
 "Could not install: {}": ["Kunde inte installera: {}", "Installation fehlgeschlagen: {}", "No se pudo instalar: {}", "Installation impossible : {}",
   "Nie udało się zainstalować: {}", "Não foi possível instalar: {}", "Не удалось установить: {}"],
 "Done. Restart Windows now to switch on the side buttons?": ["Klart. Starta om Windows nu för att slå på sidoknapparna?",
   "Fertig. Windows jetzt neu starten, um die Seitentasten einzuschalten?", "Listo. ¿Reiniciar Windows ahora para activar los botones laterales?",
   "Terminé. Redémarrer Windows maintenant pour activer les boutons latéraux ?", "Gotowe. Uruchomić ponownie Windows teraz, aby włączyć przyciski boczne?",
   "Pronto. Reiniciar o Windows agora para ativar os botões laterais?", "Готово. Перезагрузить Windows сейчас, чтобы включить боковые кнопки?"],
 "Hypershift, tap/hold, macros, turbo, scripts and more": ["Hypershift, kort/långt tryck, makron, turbo, skript med mera",
   "Hypershift, Tippen/Halten, Makros, Turbo, Skripte und mehr", "Hypershift, toque/mantener, macros, turbo, scripts y más",
   "Hypershift, appui court/long, macros, turbo, scripts et plus", "Hypershift, krótkie/długie naciśnięcie, makra, turbo, skrypty i więcej",
   "Hypershift, toque/segurar, macros, turbo, scripts e mais", "Hypershift, короткое/долгое нажатие, макросы, турбо, скрипты и другое"],
 "Keeps the last 10 versions of your profiles. Restore with Import in the ☰ menu.": [
   "Sparar de 10 senaste versionerna av dina profiler. Återställ med Importera i ☰-menyn.",
   "Behält die letzten 10 Versionen deiner Profile. Wiederherstellen über Importieren im ☰-Menü.",
   "Guarda las 10 últimas versiones de tus perfiles. Restaura con Importar en el menú ☰.",
   "Garde les 10 dernières versions de vos profils. Restaurez avec Importer dans le menu ☰.",
   "Przechowuje 10 ostatnich wersji profili. Przywróć przez Importuj w menu ☰.",
   "Guarda as 10 últimas versões dos seus perfis. Restaure com Importar no menu ☰.",
   "Хранит 10 последних версий профилей. Восстановить: Импорт в меню ☰."],
 "Runs a command or a script file when you press the button (with cmd, as you).": [
   "Kör ett kommando eller en skriptfil när du trycker på knappen (med cmd, som du).",
   "Führt beim Drücken einen Befehl oder eine Skriptdatei aus (mit cmd, als du).",
   "Ejecuta un comando o un script al pulsar el botón (con cmd, como tú).",
   "Lance une commande ou un script quand vous appuyez sur le bouton (avec cmd, en votre nom).",
   "Uruchamia polecenie lub skrypt po naciśnięciu przycisku (przez cmd, jako ty).",
   "Executa um comando ou script ao apertar o botão (com cmd, como você).",
   "Запускает команду или скрипт при нажатии кнопки (через cmd, от вашего имени)."],
 "Nothing was changed. The download page opens so you can get the new version by hand.": [
   "Inget ändrades. Nedladdningssidan öppnas så att du kan hämta den nya versionen själv.",
   "Es wurde nichts geändert. Die Download-Seite öffnet sich, damit du die neue Version selbst holen kannst.",
   "No se cambió nada. Se abre la página de descarga para que obtengas la nueva versión a mano.",
   "Rien n'a été modifié. La page de téléchargement s'ouvre pour récupérer la nouvelle version vous-même.",
   "Nic nie zostało zmienione. Otworzy się strona pobierania, aby pobrać nową wersję ręcznie.",
   "Nada foi alterado. A página de download abre para você baixar a nova versão manualmente.",
   "Ничего не изменено. Откроется страница загрузки, чтобы скачать новую версию вручную."],
 "Hypermouse restarts by itself when it is done.": ["Hypermouse startar om av sig själv när den är klar.",
   "Hypermouse startet danach von selbst neu.", "Hypermouse se reinicia solo al terminar.", "Hypermouse redémarre tout seul une fois terminé.",
   "Hypermouse uruchomi się ponownie sam po zakończeniu.", "O Hypermouse reinicia sozinho ao terminar.", "Hypermouse перезапустится сам по окончании."],
 "No profiles yet. Create one for your game or program.": ["Inga profiler än. Skapa en för ditt spel eller program.",
   "Noch keine Profile. Erstelle eins für dein Spiel oder Programm.", "Aún no hay perfiles. Crea uno para tu juego o programa.",
   "Aucun profil pour l'instant. Créez-en un pour votre jeu ou programme.", "Brak profili. Utwórz profil dla swojej gry lub programu.",
   "Nenhum perfil ainda. Crie um para seu jogo ou programa.", "Профилей пока нет. Создайте профиль для игры или программы."],
}

MAC = {
 "Hypermouse needs permission to see your mouse buttons.": ["Hypermouse behöver tillåtelse att se dina musknappar.",
   "Hypermouse braucht die Erlaubnis, deine Maustasten zu sehen.", "Hypermouse necesita permiso para ver los botones del ratón.",
   "Hypermouse a besoin d'une autorisation pour voir les boutons de la souris.", "Hypermouse potrzebuje uprawnień, aby widzieć przyciski myszy.",
   "O Hypermouse precisa de permissão para ver os botões do mouse.", "Hypermouse нужно разрешение, чтобы видеть кнопки мыши."],
 "Open System Settings → Privacy & Security → Accessibility and switch on Hypermouse.": [
   "Öppna Systeminställningar → Integritet och säkerhet → Hjälpmedel och slå på Hypermouse.",
   "Öffne Systemeinstellungen → Datenschutz & Sicherheit → Bedienungshilfen und schalte Hypermouse ein.",
   "Abre Ajustes del Sistema → Privacidad y seguridad → Accesibilidad y activa Hypermouse.",
   "Ouvrez Réglages Système → Confidentialité et sécurité → Accessibilité et activez Hypermouse.",
   "Otwórz Ustawienia systemowe → Prywatność i ochrona → Dostępność i włącz Hypermouse.",
   "Abra Ajustes do Sistema → Privacidade e Segurança → Acessibilidade e ative o Hypermouse.",
   "Откройте Системные настройки → Конфиденциальность и безопасность → Универсальный доступ и включите Hypermouse."],
 "Open System Settings": ["Öppna Systeminställningar", "Systemeinstellungen öffnen", "Abrir Ajustes del Sistema", "Ouvrir Réglages Système",
   "Otwórz Ustawienia systemowe", "Abrir Ajustes do Sistema", "Открыть Системные настройки"],
 "Permissions": ["Behörigheter", "Berechtigungen", "Permisos", "Autorisations", "Uprawnienia", "Permissões", "Разрешения"],
 "Accessibility": ["Hjälpmedel", "Bedienungshilfen", "Accesibilidad", "Accessibilité", "Dostępność", "Acessibilidade", "Универсальный доступ"],
 "Needed for all mouse buttons": ["Krävs för alla musknappar", "Nötig für alle Maustasten", "Necesario para todos los botones",
   "Nécessaire pour tous les boutons", "Wymagane dla wszystkich przycisków", "Necessário para todos os botões", "Нужно для всех кнопок мыши"],
 "Input Monitoring": ["Tangentbordsövervakning", "Eingabeüberwachung", "Monitorización de entrada", "Surveillance de l'entrée",
   "Monitorowanie wprowadzania", "Monitoramento de Entrada", "Мониторинг ввода"],
 "Needed for buttons your mouse sends as keys": ["Krävs för knappar som musen skickar som tangenter", "Nötig für Tasten, die die Maus als Tastatur-Tasten sendet",
   "Necesario para botones que el ratón envía como teclas", "Nécessaire pour les boutons envoyés comme des touches",
   "Wymagane dla przycisków wysyłanych jako klawisze", "Necessário para botões que o mouse envia como teclas", "Нужно для кнопок, которые мышь отправляет как клавиши"],
 "Allowed": ["Tillåten", "Erlaubt", "Permitido", "Autorisé", "Dozwolone", "Permitido", "Разрешено"],
 "Allow…": ["Tillåt…", "Erlauben…", "Permitir…", "Autoriser…", "Zezwól…", "Permitir…", "Разрешить…"],
 "Runs a command or a script file when you press the button (with zsh, as you).": [
   "Kör ett kommando eller en skriptfil när du trycker på knappen (med zsh, som du).",
   "Führt beim Drücken einen Befehl oder eine Skriptdatei aus (mit zsh, als du).",
   "Ejecuta un comando o un script al pulsar el botón (con zsh, como tú).",
   "Lance une commande ou un script quand vous appuyez sur le bouton (avec zsh, en votre nom).",
   "Uruchamia polecenie lub skrypt po naciśnięciu przycisku (przez zsh, jako ty).",
   "Executa um comando ou script ao apertar o botão (com zsh, como você).",
   "Запускает команду или скрипт при нажатии кнопки (через zsh, от вашего имени)."],
 "Type the app's name, e.g. Safari": ["Skriv appens namn, t.ex. Safari", "Name der App, z. B. Safari", "Escribe el nombre de la app, p. ej. Safari",
   "Nom de l'app, p. ex. Safari", "Nazwa aplikacji, np. Safari", "Nome do app, ex. Safari", "Имя приложения, напр. Safari"],
 "Quit Hypermouse": ["Avsluta Hypermouse", "Hypermouse beenden", "Salir de Hypermouse", "Quitter Hypermouse", "Zakończ Hypermouse",
   "Sair do Hypermouse", "Выйти из Hypermouse"],
}

def esc(t): return t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
keys = i.KEYS
langs = {"sv": [i.SV.get(k, "") for k in keys]}
for f in sorted(os.listdir("src/locale")):
    d = i._load(f[:-4]); langs[f[:-4]] = [d.get(k, "") for k in keys]
out = ["// Generated by windows/tools/gen_strings.py from the Linux translations – do not edit by hand.",
       "using System.Collections.Generic;", "static class Strings {", "  public static readonly string[] Keys = {"]
out += ['    "%s",' % esc(k) for k in keys] + ["  };"]
out.append("  public static readonly Dictionary<string, Dictionary<string, string>> Win = new Dictionary<string, Dictionary<string, string>> {")
for k, vals in WIN.items():
    assert len(vals) == len(L), k
    out.append('    {"%s", new Dictionary<string, string> { %s }},' % (esc(k), ", ".join('{"%s", "%s"}' % (c, esc(v)) for c, v in zip(L, vals))))
out.append("  };")
out.append("  public static readonly Dictionary<string, string[]> Langs = new Dictionary<string, string[]> {")
for code, vals in langs.items():
    out.append('    {"%s", new string[] {' % code); out += ['      "%s",' % esc(v) for v in vals]; out.append("    }},")
out.append("  };")
out.append('  public static readonly string[][] Names = { new[]{"en","English"}, new[]{"sv","Svenska"}, ' +
           ", ".join('new[]{"%s","%s"}' % (c, i.NAMES.get(c, c)) for c in langs if c != "sv") + " };")
out.append("}")
open("windows/Strings.cs", "w", encoding="utf-8").write("\n".join(out) + "\n")
# ---- macOS: Strings.swift ----
def sw(t): return t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
plat = dict(WIN); plat.update(MAC)
o = ["// Generated by windows/tools/gen_strings.py from the Linux translations – do not edit by hand.", "enum Strings {", "  static let keys: [String] = ["]
o += ['    "%s",' % sw(k) for k in keys] + ["  ]"]
o.append("  static let platform: [String: [String: String]] = [")
for k, vals in plat.items():
    assert len(vals) == len(L), k
    o.append('    "%s": [%s],' % (sw(k), ", ".join('"%s": "%s"' % (c, sw(v)) for c, v in zip(L, vals))))
o.append("  ]")
o.append("  static let langs: [String: [String]] = [")
for code, vals in langs.items():
    o.append('    "%s": [' % code); o += ['      "%s",' % sw(v) for v in vals]; o.append("    ],")
o.append("  ]")
o.append('  static let names: [(String, String)] = [("en", "English"), ("sv", "Svenska"), ' +
         ", ".join('("%s", "%s")' % (c, i.NAMES.get(c, c)) for c in langs if c != "sv") + "]")
o.append("}")
os.makedirs("mac", exist_ok=True)
open("mac/Strings.swift", "w", encoding="utf-8").write("\n".join(o) + "\n")
print("ok", len(keys), "keys,", len(WIN), "windows texts,", list(langs))

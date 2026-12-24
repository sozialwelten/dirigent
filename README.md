# Dirigent

Lässt auf einem Rechner mit Grafikkarten die langen Arbeiten nacheinander laufen, während niemand davor sitzt: zuerst den Tagesbetrieb des [Lesesaals](https://github.com/sozialwelten/lesesaal), danach im Wechsel die großen Bestände aus [Zettelkasten](https://github.com/sozialwelten/zettelkasten), Lesesaal und Kursaufnahmen. Die Zeit vor dem Rechner bleibt so für das Planen und Bauen frei, und niemand muss auf die Grafikkarte warten.

Der Code ist mit Hilfe eines KI-Assistenten entstanden und wird von Hand getestet.

## Grundsätze

- **Start nur von Hand.** Der Dirigent startet nichts von selbst und fährt den Rechner nie hoch. Herunter fährt er ihn nur nach `dirigent stopp --herunterfahren`.
- **Eine Arbeit nach der anderen.** Die Aufgaben teilen sich die Grafikkarten und laufen nie gleichzeitig. Jede nutzt ihre eigene Sperre, Stoppdatei und Temperaturpause.
- **Anhalten an sicheren Stellen.** Ein Stoppsignal lässt den laufenden Schritt fertig werden, danach beginnt nichts Neues.
- **Dauerbetrieb bis zum Stoppsignal.** Ohne `--bis` läuft der Dirigent, bis `dirigent stopp` kommt. Wer die Grafikkarten braucht, stoppt ihn von Hand. Mit `--bis` endet ein Lauf zu dieser Uhrzeit.
- **Hängende Schritte beenden.** Überzieht ein Schritt seine Grenze (das Blockende, beim Lesesaal-Tagesbetrieb das Ende des Laufs, im Dauerbetrieb `[dauerbetrieb] tagesbetrieb_hoechstens_minuten`) um mehr als `[zeit] nachlauf_minuten`, beendet der Dirigent ihn samt Unterprozessen: erst SIGINT, nach je einer Minute SIGTERM und SIGKILL. Die Programme machen beim nächsten Block dort weiter, wo ihr Stand steht. Kursaufnahmen haben keine solche Grenze.

## Ablauf

1. Neue Beiträge der Zettelkasten-Konten holen (`zettelkasten/holen.py`) und alle Quellen neu einlesen (`zettelkasten/einlesen.py`), damit Abschrift und Anreicherung sie im selben Lauf bearbeiten. Scheitert das Holen, wird trotzdem eingelesen. Fehler stehen als Vorfall im Bericht und halten den Lauf nicht auf. Abschalten mit `[zettelkasten] holen = false`.
2. Neue Kursaufnahmen mit [noScribe](https://github.com/kaixxx/noScribe) transkribieren, ohne Fenster und mit denselben Einstellungen wie von Hand. Das kommt zuerst, damit die Abschrift am Tag nach dem Kurs vorliegt.
3. Lesesaal-Tagesbetrieb ohne Aufarbeitung: neue Folgen, Szene, Termine, Seite, Threads, Direktnachricht.
4. Danach die Bestände im Wechsel, je höchstens `[zeit] block_minuten`:

| Aufgabe | Was | Aufruf |
|---|---|---|
| abschrift | Bilder aus den Mastodon-Archiven abschreiben | `zettelkasten/abschreiben.py --minuten N` |
| anreicherung | Titel, Bereich, Hashtags und Lesefassung je Einheit | `zettelkasten/anreichern.py --minuten N` |
| aufarbeitung | ältere Folgen ins Archiv des Lesesaals | `lesesaal/tagesbetrieb.py --nur-archiv --archiv-bis DATUMTHH:MM` |
| sichtung | Vorträge von media.ccc.de gegen das Interessenprofil bewerten, Funde in die Fundliste im Vault | `lesesaal/vortraege.py sichten --minuten N` |
| kursaufnahmen | je Aufnahme: transkribieren, falls noch nötig; verkleinern (HEVC über die Grafikkarte, 15 Bilder je Sekunde); Original auf die Archivplatte | noScribe, `ffmpeg` mit `hevc_nvenc` |

Aufnahme und Transkript liegen zusammen in einem Ordner. Steht das Aufnahmedatum im Kursplan (`kursplan.csv` mit Datum, Fach, Dozent und Namensteil), benennt der Dirigent Aufnahme und Transkript vor dem Transkribieren um, etwa von `2026-11-17_18-07.mkv` in `2026-11-17_Finanzmanagement_Hey.mkv`. Eine zweite Aufnahme desselben Abends bekommt `_2`. `dirigent.py umbenennen` zeigt, wie schon archivierte Aufnahmen heißen würden, mit `--ausfuehren` benennt es sie im Archiv und in `video/` gemeinsam um. Das Original einer Kursaufnahme wird auf der Datenplatte erst gelöscht, wenn die Kopie auf der Archivplatte dieselbe SHA-256-Prüfsumme hat. Die Prüfsumme liegt als `.sha256` daneben, ebenso eine Kopie des Transkripts. Danach rückt die verkleinerte Fassung unter dem Namen des Originals an dessen Stelle, neben das Transkript. Ist die Archivplatte nicht eingehängt oder zu voll, bleibt das Original liegen. Halbfertige Ergebnisse tragen `.teil` im Namen und erhalten ihren endgültigen Namen erst, wenn sie vollständig sind.

Am Ende jedes Laufs und im Dauerbetrieb zum Termin `bericht` schreibt der Dirigent die fertigen Einheiten der Zettelkasten-Konten in den Zettelkasten-Vault (`zettelkasten/schreiben.py --nur-zettelkasten`). Das Programm legt nur neue Notizen an und rührt vorhandene nicht an. Einheiten aus Twitter, Karten und anderen Mastodon-Konten schreibt der Dirigent nie, das bleibt Handarbeit. Abschalten mit `[zettelkasten] schreiben = false`. Wie viele Beiträge geholt und Notizen geschrieben wurden, steht im Bericht.

Vor der Finanzpresse frischt `lesesaal/vortraege.py pflegen` das Verzeichnis von media.ccc.de auf, wenn es älter als einen Tag ist, und übernimmt die Auswahl aus der Fundliste im Vault. Das braucht keine Grafikkarte und läuft nur, wenn `sichtung` in `[aufgaben] reihe` steht. Wie die Fundliste funktioniert, steht in der README des Lesesaals.

Eine Aufgabe ohne offene Arbeit wird übersprungen. Sind alle leer, endet ein Lauf mit `--bis`. Kommt zwei Runden lang keine Aufgabe voran, etwa weil etwas anderes die Grafikkarten belegt, endet er ebenfalls. Im Dauerbetrieb führt beides in den Leerlauf, siehe unten.

## Dauerbetrieb

`dirigent start` ohne `--bis` läuft, bis `dirigent stopp` kommt. Ist nichts offen, kommt zwei Runden lang keine Aufgabe voran oder ist die Sperre des Lesesaals zwei Blöcke lang belegt, wartet der Dirigent `[dauerbetrieb] leerlauf_minuten` (Vorgabe 120) und schaut dann nach neuer Arbeit: Zettel holen und einlesen, Kursaufnahmen einsortieren und benennen, Vorträge pflegen, Finanzpresse, neue Transkripte. Die beiden letzten Fälle stehen als Vorfall im Bericht. Während des Leerlaufs wirkt ein Stoppsignal nach wenigen Sekunden.

**Netzausfall:** Ob das Internet erreichbar ist, fragt der Dirigent über `netz.py` des Lesesaals. Die Aufarbeitung arbeitet ohne Netz von ihrem Vorrat geladener Folgen weiter (`[betrieb] vorrat` im Lesesaal, Vorgabe 30). Fehlt das Netz dem Lesesaal-Tagesbetrieb, endet er mit Exit-Code 4. Der Dirigent holt ihn nach, sobald das Netz wieder da ist, spätestens nach dem laufenden Block. Ebenso sendet er einen Bericht nach, der nicht verschickt werden konnte. Nach einem Neustart des Dirigenten ist diese Vormerkung weg, der Tagesbetrieb läuft dann ohnehin. Die Finanzpresse wartet auf das Netz. Im Leerlauf ohne Netz fragt der Dirigent alle fünf Minuten nach und macht weiter, sobald es zurück ist. Der Bericht nennt den Vorrat.

Dazu kommen zwei feste Termine am Tag:

| Termin | Vorgabe | Was |
|---|---|---|
| `tagesbeginn` | 05:00 | Bestandsbericht, Zettel holen, Kursaufnahmen, Finanzpresse, Lesesaal-Tagesbetrieb, danach neue Transkripte |
| `bericht` | 22:00 | Zettel schreiben, Bericht und Profil; danach zählt der Bericht neu |

Zum Tagesbeginn kommt der Tagesbetrieb vor den Transkripten, damit die Lesezeit am Morgen nicht hinter einer langen Transkription wartet. Beim Start von Hand bleibt es bei der Reihenfolge unter „Ablauf“. Ein Block endet spätestens am nächsten Termin, so dass der Tagesbetrieb pünktlich beginnt. Die Aufarbeitung beginnt deshalb ab 40 Minuten vor einem Termin nicht mehr (`[zeit.mindestens_minuten]`), der Dirigent wartet dann auf den Termin. Der Tagesbetrieb darf im Dauerbetrieb höchstens `[dauerbetrieb] tagesbetrieb_hoechstens_minuten` laufen (Vorgabe 120, bisher brauchte er höchstens 52 Minuten). `--ohne-lesesaal` gilt nur für den Start, zum Tagesbeginn läuft der Tagesbetrieb immer.

Grenzen gibt der Dirigent als Datum mit Uhrzeit weiter, etwa `tagesbetrieb.py --archiv-bis 2026-12-14T01:30`, damit ein Block über Mitternacht nicht an einer Uhrzeit von heute scheitert. `--bis 06:00` beim Start meint das nächste Mal, dass es 6 Uhr ist, notfalls also morgen früh.

`dirigent stopp --herunterfahren` hält wie `stopp` nach dem laufenden Schritt an. Nach Bericht und Profil fährt der Dirigent den Rechner herunter, mit `[dauerbetrieb] herunterfahren` (Vorgabe `systemctl poweroff`). Läuft er nicht, fährt `stopp --herunterfahren` den Rechner sofort herunter. Ein späteres `dirigent stopp` ohne den Schalter nimmt das Herunterfahren zurück.

## Aufrufe

```
dirigent.py start                im Hintergrund starten, Dauerbetrieb bis zum Stoppsignal
dirigent.py start --bis 15:00    nur bis 15 Uhr, nach 15 Uhr bis morgen 15 Uhr
dirigent.py start --ohne-lesesaal
                                 den Tagesbetrieb des Lesesaals beim Start auslassen
dirigent.py stand                läuft er, was ist dran, was ist offen (auch ohne Befehl)
dirigent.py stopp                nach dem laufenden Schritt anhalten
dirigent.py stopp --herunterfahren
                                 anhalten und danach den Rechner herunterfahren
dirigent.py log                  das Log fortlaufend anzeigen
dirigent.py umbenennen           archivierte Kursaufnahmen nach dem Kursplan benennen (--ausfuehren)
dirigent.py profil               den Fortschritt jetzt in die Profilfelder schreiben (--probe: nur zeigen)
```

Der Lauf geht weiter, wenn das Terminal geschlossen wird. Ausführlich: `man dirigent` (Quelle in `man/dirigent.1`). Die Zeilen des Dirigenten stehen in `DATEN/dirigent.log`, die Ausgaben der Aufgaben je Tag und Aufgabe in `DATEN/logs/`.

## Belegte Sperre

Tagesbetrieb und Aufarbeitung des Lesesaals, Finanzpresse, Sichtung der Vorträge, Abschrift und Anreicherung teilen sich die Sperre `tagesbetrieb.lock` im Datenordner des Lesesaals, damit nicht zwei Programme gleichzeitig ein Modell auf die Grafikkarten laden. Bekommt eine Aufgabe die Sperre nicht, endet sie mit Exit-Code 5. Der Dirigent wertet das nicht als Fehler. Er schreibt ins Protokoll, welcher Prozess die Sperre hält, wartet `[zeit] sperre_warten_minuten` (Vorgabe 2) und versucht es erneut, bis zur Blockgrenze. Ein Block, der ganz an der Sperre gescheitert ist, zählt nicht als Runde ohne Fortschritt. Erst wenn die Sperre zwei Blöcke hintereinander durchgehend belegt war, endet der Lauf mit der Begründung „Sperre belegt“. Den Lesesaal-Tagesbetrieb am Anfang versucht der Dirigent höchstens einen Block lang, danach steht er als ausgelassen im Bericht.

Anlass: Am 06.12.2026 hielt ein Versand der Finanzpresse von Hand die Sperre. Die Aufarbeitung endete zweimal mit Exit-Code 1, und der Dirigent beendete den Lauf nach zwei Runden ohne Fortschritt um 12:09 statt um 21:00 Uhr.

## Restzeit am Ende eines Laufs

Unter `[zeit.mindestens_minuten]` steht je Aufgabe, wie viele Minuten bis zum Ende des Laufs oder bis zum nächsten Termin des Dauerbetriebs mindestens bleiben müssen, damit sie noch beginnt. Für die Aufarbeitung sind es 40, weil `tagesbetrieb.py` neue Folgen nur bis 30 Minuten vor der Grenze beginnt (`archiv_reserve_minuten` im Lesesaal). Reicht die Zeit für keine offene Aufgabe mehr, endet ein Lauf mit `--bis` mit der Begründung „Restzeit zu kurz“. Im Dauerbetrieb wartet der Dirigent auf den Termin. Aufgaben ohne Eintrag beginnen bis zur letzten Minute.

Anlass: Am 08.12.2026 startete der Dirigent um 16:34 Uhr bei Ende 17:00 die Aufarbeitung zweimal. Sie endete jedes Mal sofort ohne Arbeit, und der Lauf endete mit der irreführenden Meldung „Zwei Runden ohne Fortschritt: Läuft etwas anderes auf den Grafikkarten?“.

## Bericht am Ende eines Laufs

Am Ende jedes Laufs und im Dauerbetrieb täglich zum Termin `bericht` schickt der Dirigent einen kurzen Bericht als Direktnachricht, über `nachricht.py` des Lesesaals und dessen Konto. Darin stehen die Blöcke mit ihrer Dauer, was je Aufgabe vorher und nachher offen war, Vorfälle wie beendete Schritte, Exit-Codes ungleich 0 oder eine fehlende Archivplatte, der freie Platz auf Daten- und Archivplatte und die letzte Sicherung. Aufgaben, bei denen vorher und nachher nichts offen war, fehlen. Hinter der Aufarbeitung steht in Klammern, was davon offen ist, getrennt nach Vorträgen mit Relevanz 5, Vorträgen mit Relevanz 4, übrigen Quellen und Eingang, aus der Zeile „Aufarbeitung nach Art“ von `tagesbetrieb.py --stand`. Die Sicherung liest der Dirigent aus dem Protokoll von `daten-sichern` (Repo werkzeuge, Pfad in `[sicherung] protokoll`). Steht nach der letzten erfolgreichen Sicherung ein Fehler, ist sie älter als `[sicherung] hoechstens_stunden` (Vorgabe 26) oder fehlt das Protokoll, beginnt die Zeile mit „Achtung“. Abschalten mit `[sicherung] aktiv = false`. Der Tagesbericht im Dauerbetrieb nennt in der ersten Zeile „läuft weiter“, der Bericht beim Stoppsignal umfasst die Zeit seit dem letzten Bericht. So lässt sich ein Lauf verfolgen, ohne vor dem Rechner zu sitzen. Damit der Bericht in eine Nachricht passt, stehen die Vorfälle am Ende. Reicht der Platz nicht, folgt nach den ersten „und N weitere, siehe Protokoll“. Ein Schritt, den der Dirigent beendet hat, erscheint nur einmal, ohne seinen Exit-Code. Abschalten mit `[nachricht] aktiv = false`.

## Fortschritt im Profil

Zusammen mit dem Bericht schreibt der Dirigent über `profil.py` des Lesesaals den Stand der großen Arbeiten in die Profilfelder des Lesesaal-Kontos, je Eintrag aus `[profil] felder` ein Balken wie `█████▒▒▒▒▒ 51 % · 6.581 offen`, dazu im vierten Feld den letzten Lauf. Seit 22.12.2026 sind das die Teile der Aufarbeitung: `vortraege5` (Vorträge 5), `vortraege4` (Vorträge 4) und `uebrige` (Podcasts und Videos). Möglich sind außerdem `eingang` und die Aufgaben aus `[aufgaben] reihe`. Der Anteil ist erledigt durch gesamt, beides aus der `--stand`-Ausgabe des Programms, etwa „13457 Bilder, 6869 abgeschrieben, 6581 offen“. Fehlt dort eine Zahl, gilt `[profil] gesamt` oder der höchste je gesehene Stand. Seine eigenen Felder nimmt der Dirigent jedes Mal heraus und schreibt die jetzigen in der Reihenfolge von `[profil] felder` neu, „Letzter Lauf“ am Ende (`profil.py --entfernen`). So bleiben Felder aus früheren Fassungen nicht stehen, etwa „Abschrift“ aus der Zeit vor dem 22.12.2026. Andere Felder im Profil bleiben stehen, solange es insgesamt nicht mehr als vier werden. Das Token des Kontos braucht dafür `write:accounts`. `dirigent.py profil --probe` zeigt die Felder, ohne etwas zu ändern. Abschalten mit `[profil] aktiv = false`.

## Voraussetzungen

Python 3.11 oder neuer, nur die Standardbibliothek. Lesesaal und Zettelkasten mit ihren eigenen `.venv`, noScribe ab Version 0.7 (Kommandozeile mit `--no-gui`), ffmpeg mit `hevc_nvenc`. Pfade, Termine, Blocklänge und Reihenfolge stehen in `config.toml`.

## Ohne Archivplatte

Die Kursaufnahmen brauchen die eingehängte Archivplatte. Nur dort liegen die Prüfsummen, an denen der Dirigent erkennt, dass eine Datei in `video/` schon die verkleinerte Fassung ist. Fehlt die Platte, lässt er die Kursaufnahmen ganz aus und warnt bei `dirigent start` und im Protokoll. `dirigent stand` und der Bericht zeigen die offenen Kursaufnahmen dann als „?“, weil ohne die Prüfsummen jede verkleinerte Fassung wie ein Original aussähe. Das Transkribieren neuer Aufnahmen zu Beginn des Laufs läuft trotzdem.

## Lokale Einstellungen und Bestandsbericht

Einstellungen, die nicht ins Repo gehören, etwa Pfade zu persönlichen Ordnern, stehen in `config.lokal.toml` neben der `config.toml`. Die Datei steht in der `.gitignore`. Ihre Abschnitte ergänzen die `config.toml`, gleiche Schlüssel überschreiben sie.

Unter `[bericht]` steht dort `befehl`, eine Liste wie bei `subprocess`. Der Dirigent führt den Befehl zu Beginn jedes Laufs und im Dauerbetrieb zum Tagesbeginn aus, etwa `ablage_bericht` aus dem Repo werkzeuge, das den Bestand der Ablageordner als Notiz in einen Obsidian-Vault schreibt. Die Ausgabe kommt ins Protokoll, ein Fehler hält den Lauf nicht auf.

## Lizenz

GPL-3.0, siehe `LICENSE`.

# Dirigent

Lässt auf einem Rechner mit Grafikkarten die langen Arbeiten nacheinander laufen, während niemand davor sitzt: zuerst den Tagesbetrieb des [Lesesaals](https://github.com/sozialwelten/lesesaal), danach im Wechsel die großen Bestände aus [Zettelkasten](https://github.com/sozialwelten/zettelkasten), Lesesaal und Kursaufnahmen. Die Zeit vor dem Rechner bleibt so für das Planen und Bauen frei, und niemand muss auf die Grafikkarte warten.

Der Code ist mit Hilfe eines KI-Assistenten entstanden und wird von Hand getestet.

## Grundsätze

- **Start nur von Hand.** Der Dirigent startet nichts von selbst und fährt den Rechner nie herunter oder hoch.
- **Eine Arbeit nach der anderen.** Die Aufgaben teilen sich die Grafikkarten und laufen nie gleichzeitig. Jede nutzt ihre eigene Sperre, Stoppdatei und Temperaturpause.
- **Anhalten an sicheren Stellen.** Ein Stoppsignal lässt den laufenden Schritt fertig werden, danach beginnt nichts Neues.
- **Feste Uhrzeit als Sicherung.** Ab `[zeit] bis` beginnt keine neue Aufgabe mehr, damit abends die Grafikkarten frei sind und nachts nichts läuft.
- **Hängende Schritte beenden.** Überzieht ein Schritt seine Grenze (das Blockende, beim Lesesaal-Tagesbetrieb `[zeit] bis`) um mehr als `[zeit] nachlauf_minuten`, beendet der Dirigent ihn samt Unterprozessen: erst SIGINT, nach je einer Minute SIGTERM und SIGKILL. Die Programme machen beim nächsten Block dort weiter, wo ihr Stand steht. Kursaufnahmen haben keine solche Grenze.

## Ablauf

1. Neue Beiträge der Zettelkasten-Konten holen (`zettelkasten/holen.py`) und alle Quellen neu einlesen (`zettelkasten/einlesen.py`), damit Abschrift und Anreicherung sie im selben Lauf bearbeiten. Scheitert das Holen, wird trotzdem eingelesen. Fehler stehen als Vorfall im Bericht und halten den Lauf nicht auf. Abschalten mit `[zettelkasten] holen = false`.
2. Neue Kursaufnahmen mit [noScribe](https://github.com/kaixxx/noScribe) transkribieren, ohne Fenster und mit denselben Einstellungen wie von Hand. Das kommt zuerst, damit die Abschrift am Tag nach dem Kurs vorliegt.
3. Lesesaal-Tagesbetrieb ohne Aufarbeitung: neue Folgen, Szene, Termine, Seite, Threads, Direktnachricht.
4. Danach die Bestände im Wechsel, je höchstens `[zeit] block_minuten`:

| Aufgabe | Was | Aufruf |
|---|---|---|
| abschrift | Bilder aus den Mastodon-Archiven abschreiben | `zettelkasten/abschreiben.py --minuten N` |
| anreicherung | Titel, Bereich, Hashtags und Lesefassung je Einheit | `zettelkasten/anreichern.py --minuten N` |
| aufarbeitung | ältere Folgen ins Archiv des Lesesaals | `lesesaal/tagesbetrieb.py --nur-archiv --archiv-bis HH:MM` |
| kursaufnahmen | je Aufnahme: transkribieren, falls noch nötig; verkleinern (HEVC über die Grafikkarte, 15 Bilder je Sekunde); Original auf die Archivplatte | noScribe, `ffmpeg` mit `hevc_nvenc` |

Aufnahme und Transkript liegen zusammen in einem Ordner. Steht das Aufnahmedatum im Kursplan (`kursplan.csv` mit Datum, Fach, Dozent und Namensteil), benennt der Dirigent Aufnahme und Transkript vor dem Transkribieren um, etwa von `2026-11-17_18-07.mkv` in `2026-11-17_Finanzmanagement_Hey.mkv`. Eine zweite Aufnahme desselben Abends bekommt `_2`. `dirigent.py umbenennen` zeigt, wie schon archivierte Aufnahmen heißen würden, mit `--ausfuehren` benennt es sie im Archiv und in `video/` gemeinsam um. Das Original einer Kursaufnahme wird auf der Datenplatte erst gelöscht, wenn die Kopie auf der Archivplatte dieselbe SHA-256-Prüfsumme hat. Die Prüfsumme liegt als `.sha256` daneben, ebenso eine Kopie des Transkripts. Danach rückt die verkleinerte Fassung unter dem Namen des Originals an dessen Stelle, neben das Transkript. Ist die Archivplatte nicht eingehängt oder zu voll, bleibt das Original liegen. Halbfertige Ergebnisse tragen `.teil` im Namen und erhalten ihren endgültigen Namen erst, wenn sie vollständig sind.

Am Ende jedes Laufs schreibt der Dirigent die fertigen Einheiten der Zettelkasten-Konten in den Zettelkasten-Vault (`zettelkasten/schreiben.py --nur-zettelkasten`). Das Programm legt nur neue Notizen an und rührt vorhandene nicht an. Einheiten aus Twitter, Karten und anderen Mastodon-Konten schreibt der Dirigent nie, das bleibt Handarbeit. Abschalten mit `[zettelkasten] schreiben = false`. Wie viele Beiträge geholt und Notizen geschrieben wurden, steht im Bericht.

Eine Aufgabe ohne offene Arbeit wird übersprungen. Sind alle leer, endet der Lauf. Kommt zwei Runden lang keine Aufgabe voran, etwa weil etwas anderes die Grafikkarten belegt, endet er ebenfalls.

## Aufrufe

```
dirigent.py start                im Hintergrund starten, bis zur Uhrzeit aus config.toml
dirigent.py start --bis 15:00    heute nur bis 15 Uhr
dirigent.py start --ohne-lesesaal
                                 den Tagesbetrieb des Lesesaals auslassen
dirigent.py stand                läuft er, was ist dran, was ist offen (auch ohne Befehl)
dirigent.py stopp                nach dem laufenden Schritt anhalten
dirigent.py log                  das Log fortlaufend anzeigen
dirigent.py umbenennen           archivierte Kursaufnahmen nach dem Kursplan benennen (--ausfuehren)
dirigent.py profil               den Fortschritt jetzt in die Profilfelder schreiben (--probe: nur zeigen)
```

Der Lauf geht weiter, wenn das Terminal geschlossen wird. Die Zeilen des Dirigenten stehen in `DATEN/dirigent.log`, die Ausgaben der Aufgaben je Tag und Aufgabe in `DATEN/logs/`.

## Belegte Sperre

Tagesbetrieb und Aufarbeitung des Lesesaals, Finanzpresse, Abschrift und Anreicherung teilen sich die Sperre `tagesbetrieb.lock` im Datenordner des Lesesaals, damit nicht zwei Programme gleichzeitig ein Modell auf die Grafikkarten laden. Bekommt eine Aufgabe die Sperre nicht, endet sie mit Exit-Code 5. Der Dirigent wertet das nicht als Fehler. Er schreibt ins Protokoll, welcher Prozess die Sperre hält, wartet `[zeit] sperre_warten_minuten` (Vorgabe 2) und versucht es erneut, bis zur Blockgrenze. Ein Block, der ganz an der Sperre gescheitert ist, zählt nicht als Runde ohne Fortschritt. Erst wenn die Sperre zwei Blöcke hintereinander durchgehend belegt war, endet der Lauf mit der Begründung „Sperre belegt“. Den Lesesaal-Tagesbetrieb am Anfang versucht der Dirigent höchstens einen Block lang, danach steht er als ausgelassen im Bericht.

Anlass: Am 06.12.2026 hielt ein Versand der Finanzpresse von Hand die Sperre. Die Aufarbeitung endete zweimal mit Exit-Code 1, und der Dirigent beendete den Lauf nach zwei Runden ohne Fortschritt um 12:09 statt um 21:00 Uhr.

## Restzeit am Ende eines Laufs

Unter `[zeit.mindestens_minuten]` steht je Aufgabe, wie viele Minuten bis `[zeit] bis` mindestens bleiben müssen, damit sie noch beginnt. Für die Aufarbeitung sind es 40, weil `tagesbetrieb.py` neue Folgen nur bis 30 Minuten vor der Grenze beginnt (`archiv_reserve_minuten` im Lesesaal). Reicht die Zeit für keine offene Aufgabe mehr, endet der Lauf mit der Begründung „Restzeit zu kurz“. Aufgaben ohne Eintrag beginnen bis zur letzten Minute.

Anlass: Am 08.12.2026 startete der Dirigent um 16:34 Uhr bei Ende 17:00 die Aufarbeitung zweimal. Sie endete jedes Mal sofort ohne Arbeit, und der Lauf endete mit der irreführenden Meldung „Zwei Runden ohne Fortschritt: Läuft etwas anderes auf den Grafikkarten?“.

## Bericht am Ende eines Laufs

Am Ende jedes Laufs schickt der Dirigent einen kurzen Bericht als Direktnachricht, über `nachricht.py` des Lesesaals und dessen Konto. Darin stehen die Blöcke mit ihrer Dauer, was je Aufgabe vorher und nachher offen war, Vorfälle wie beendete Schritte, Exit-Codes ungleich 0 oder eine fehlende Archivplatte, und der freie Platz auf Daten- und Archivplatte. So lässt sich ein Lauf verfolgen, ohne vor dem Rechner zu sitzen. Damit der Bericht in eine Nachricht passt, stehen die Vorfälle am Ende. Reicht der Platz nicht, folgt nach den ersten „und N weitere, siehe Protokoll“. Ein Schritt, den der Dirigent beendet hat, erscheint nur einmal, ohne seinen Exit-Code. Abschalten mit `[nachricht] aktiv = false`.

## Fortschritt im Profil

Am Ende jedes Laufs schreibt der Dirigent über `profil.py` des Lesesaals den Stand der großen Arbeiten in die Profilfelder des Lesesaal-Kontos, je Aufgabe aus `[profil] felder` ein Balken wie `█████▒▒▒▒▒ 51 % · 6.581 offen`, dazu im vierten Feld den letzten Lauf. Der Anteil ist erledigt durch gesamt, beides aus der `--stand`-Ausgabe des Programms, etwa „13457 Bilder, 6869 abgeschrieben, 6581 offen“. Fehlt dort eine Zahl, gilt `[profil] gesamt` oder der höchste je gesehene Stand. Andere Felder im Profil bleiben stehen, solange es insgesamt nicht mehr als vier werden. Das Token des Kontos braucht dafür `write:accounts`. `dirigent.py profil --probe` zeigt die Felder, ohne etwas zu ändern. Abschalten mit `[profil] aktiv = false`.

## Voraussetzungen

Python 3.11 oder neuer, nur die Standardbibliothek. Lesesaal und Zettelkasten mit ihren eigenen `.venv`, noScribe ab Version 0.7 (Kommandozeile mit `--no-gui`), ffmpeg mit `hevc_nvenc`. Pfade, Uhrzeit, Blocklänge und Reihenfolge stehen in `config.toml`.

## Ohne Archivplatte

Die Kursaufnahmen brauchen die eingehängte Archivplatte. Nur dort liegen die Prüfsummen, an denen der Dirigent erkennt, dass eine Datei in `video/` schon die verkleinerte Fassung ist. Fehlt die Platte, lässt er die Kursaufnahmen ganz aus und warnt bei `dirigent start` und im Protokoll. `dirigent stand` und der Bericht zeigen die offenen Kursaufnahmen dann als „?“, weil ohne die Prüfsummen jede verkleinerte Fassung wie ein Original aussähe. Das Transkribieren neuer Aufnahmen zu Beginn des Laufs läuft trotzdem.

## Lokale Einstellungen und Bestandsbericht

Einstellungen, die nicht ins Repo gehören, etwa Pfade zu persönlichen Ordnern, stehen in `config.lokal.toml` neben der `config.toml`. Die Datei steht in der `.gitignore`. Ihre Abschnitte ergänzen die `config.toml`, gleiche Schlüssel überschreiben sie.

Unter `[bericht]` steht dort `befehl`, eine Liste wie bei `subprocess`. Der Dirigent führt den Befehl zu Beginn jedes Laufs aus, etwa `ablage_bericht` aus dem Repo werkzeuge, das den Bestand der Ablageordner als Notiz in einen Obsidian-Vault schreibt. Die Ausgabe kommt ins Protokoll, ein Fehler hält den Lauf nicht auf.

## Lizenz

GPL-3.0, siehe `LICENSE`.

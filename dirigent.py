#!/usr/bin/env python3
"""Dirigent: lässt auf medienlabor die langen Arbeiten für die Grafikkarten nacheinander laufen.

Aufruf:
  dirigent.py start [--bis HH:MM] [--ohne-lesesaal]
                        im Hintergrund starten; zuerst der Lesesaal-Tagesbetrieb, danach die
                        Bestände im Wechsel. Ohne --bis im Dauerbetrieb bis zum Stoppsignal,
                        mit --bis bis zum nächsten Mal, dass es diese Uhrzeit ist (auch über Mitternacht)
  dirigent.py stand     zeigen, ob er läuft, was gerade dran ist und wie viel noch offen ist
  dirigent.py stopp [--herunterfahren]
                        nach dem laufenden Schritt anhalten; keine neue Aufgabe mehr. Mit
                        --herunterfahren danach den Rechner ausschalten
  dirigent.py log       das Log fortlaufend anzeigen (Strg+C beendet nur die Anzeige)
  dirigent.py umbenennen [--ausfuehren]
                        archivierte Kursaufnahmen nach dem Kursplan benennen (ohne Schalter nur anzeigen)
  dirigent.py profil [--probe]
                        den Fortschritt jetzt in die Profilfelder von @lesesaal schreiben (--probe: nur zeigen)

Ablauf eines Laufs:
  0. Finanzpresse: Liegt eine neue Zeitungsausgabe im Eingang (etwa das Handelsblatt in ~/Downloads) oder
     ist eine Ausgabe nicht fertig, kommt sie vor allem anderen dran (lesesaal/finanzpresse.py), damit die
     Notiz für den Arbeitsweg bereitsteht. Dasselbe prüft der Dirigent vor jedem weiteren Block, so dass
     eine tagsüber geladene Ausgabe nicht bis zum nächsten Lauf wartet. Abschalten mit [finanzpresse] aktiv = false.
  0b. Zettelkasten: neue Beiträge der Zettelkasten-Konten holen (holen.py) und alle Quellen neu einlesen
     (einlesen.py), damit Abschrift und Anreicherung sie im selben Lauf bearbeiten. Abschalten mit
     [zettelkasten] holen = false.
  1. Neue Kursaufnahmen nach dem Kursplan benennen (Datum_Fach_Dozent) und mit noScribe transkribieren (ohne Fenster, Einstellungen aus
     [kursaufnahmen]). Das kommt zuerst, weil die Abschrift am Tag nach dem Kurs gebraucht wird.
  2. Lesesaal-Tagesbetrieb ohne Aufarbeitung: neue Folgen, Szene, Termine, Seite, Threads,
     Direktnachricht. Das soll täglich fertig sein.
  3. Danach die Bestände aus [aufgaben] reihe im Wechsel, je höchstens [zeit] block_minuten:
       abschrift      Zettelkasten: Bilder abschreiben (abschreiben.py)
       anreicherung   Zettelkasten: Titel, Bereich, Hashtags, Lesefassung (anreichern.py)
       aufarbeitung   Lesesaal: ältere Folgen ins Archiv (tagesbetrieb.py --nur-archiv)
       sichtung       Lesesaal: Vorträge von media.ccc.de gegen das Interessenprofil bewerten,
                      Funde in die Fundliste im Vault (vortraege.py sichten)
       kursaufnahmen  je Aufnahme: transkribieren, falls noch nötig; verkleinern (ffmpeg, HEVC
                      über die Grafikkarte); Original mit Prüfsumme auf die Archivplatte kopieren
                      und erst nach bestandener Prüfung auf der Datenplatte löschen. Danach liegt
                      die verkleinerte Fassung unter dem Namen des Originals neben dem Transkript
     Eine Aufgabe ohne offene Arbeit wird übersprungen. Sind alle leer, endet ein Lauf mit --bis.
  4. Mit --bis beginnt ab dieser Uhrzeit nichts Neues mehr. Der laufende Schritt wird noch fertig.

Dauerbetrieb (start ohne --bis): Der Dirigent endet nur mit dem Stoppsignal. Ist nichts offen, kommt
keine Aufgabe voran oder ist die Sperre des Lesesaals zwei Blöcke lang belegt, wartet er
[dauerbetrieb] leerlauf_minuten (Vorgabe 120) und schaut dann nach neuer Arbeit: Zettel holen,
Kursaufnahmen, Finanzpresse, neue Transkripte. Zwei feste Termine am Tag:
  [dauerbetrieb] tagesbeginn (Vorgabe 05:00): Bestandsbericht, Zettel holen, Kursaufnahmen,
     Finanzpresse, Lesesaal-Tagesbetrieb und danach neue Transkripte, damit die Lesezeit am Morgen
     bereitsteht.
  [dauerbetrieb] bericht (Vorgabe 22:00): Zettel schreiben, Bericht und Profil; danach zählt der
     Bericht neu. Beim Stoppsignal kommt der Bericht über die Zeit seit dem letzten.
Ein Block endet spätestens am nächsten Termin. Der Lesesaal-Tagesbetrieb darf im Dauerbetrieb
höchstens [dauerbetrieb] tagesbetrieb_hoechstens_minuten laufen (Vorgabe 120), danach greift wie
sonst [zeit] nachlauf_minuten.

Überzogene Blöcke: Abschrift, Anreicherung und Aufarbeitung enden normalerweise selbst an der
Blockgrenze, der Lesesaal-Tagesbetrieb vor dem Ende des Laufs, im Dauerbetrieb nach
[dauerbetrieb] tagesbetrieb_hoechstens_minuten. Hängt ein Schritt und überzieht seine
Grenze um mehr als [zeit] nachlauf_minuten, beendet ihn der Dirigent samt aller Unterprozesse:
erst SIGINT, nach je einer Minute SIGTERM und SIGKILL. Die Programme setzen beim nächsten
Block dort fort, wo ihr Stand steht. Kursaufnahmen haben keine solche Grenze.

Fehler einer Aufgabe: Endet Abschrift, Anreicherung oder Aufarbeitung mit einem Exit-Code
ungleich 0 und bleiben vom Block noch mindestens [zeit] neustart_mindestens_minuten (Vorgabe 10,
0 schaltet ab), startet der Dirigent sie einmal neu, bis zur selben Blockgrenze. Nicht nach
einem Abbruch durch den Dirigenten und nicht nach dem Stoppsignal. Der erste Fehler steht als
Vorfall im Bericht. Anlass: Am 01.12.2026 endete die Anreicherung nach 72 Minuten mit
Exit-Code 1, der Rest des Blocks blieb ungenutzt.

Belegte Sperre: Tagesbetrieb und Aufarbeitung des Lesesaals, Finanzpresse, Abschrift und Anreicherung
teilen sich die Sperre DATEN/tagesbetrieb.lock des Lesesaals. Bekommt eine Aufgabe sie nicht, endet sie
mit Exit-Code 5. Das ist kein Fehler: Der Dirigent nennt im Log den Prozess, der die Sperre hält, wartet
[zeit] sperre_warten_minuten (Vorgabe 2) und versucht es erneut, bis zur Blockgrenze. Erst wenn die Sperre
zwei Blöcke hintereinander durchgehend belegt war, endet der Lauf mit dieser Begründung. Anlass: Am
06.12.2026 hielt ein Versand der Finanzpresse von Hand die Sperre, die Aufarbeitung endete zweimal mit
Exit-Code 1, und der Dirigent beendete den Lauf um 12:09 statt um 21:00 Uhr.

Restzeit: [zeit.mindestens_minuten] nennt je Aufgabe, wie viele Minuten bis zum Ende des Laufs oder zum
nächsten Termin mindestens bleiben müssen, damit sie noch beginnt. Reicht die Zeit für keine offene
Aufgabe mehr, endet ein Lauf mit --bis mit „Restzeit zu kurz“, im Dauerbetrieb wartet der Dirigent
auf den Termin. Anlass: Am 08.12.2026 startete der Dirigent um 16:34 Uhr bei Ende 17:00 die
Aufarbeitung zweimal. Sie endete sofort, weil tagesbetrieb.py neue Folgen nur bis 30 Minuten vor der
Grenze beginnt, und der Lauf endete mit der falschen Meldung „Zwei Runden ohne Fortschritt“.

Am Ende jedes Laufs und im Dauerbetrieb täglich zum Termin bericht: fertige Einheiten der Zettelkasten-Konten in den Zettelkasten-Vault schreiben
(schreiben.py --nur-zettelkasten, abschalten mit [zettelkasten] schreiben = false). Einheiten aus Twitter,
Karten und anderen Mastodon-Konten schreibt der Dirigent nie, das bleibt Handarbeit. Danach Bericht als Direktnachricht ([nachricht]) und der Fortschritt als Balken
in den Profilfeldern des Lesesaal-Kontos ([profil]), beides über Skripte des Lesesaals.

Netzausfall: Ob das Internet erreichbar ist, fragt der Dirigent über netz.py des Lesesaals. Endet der
Tagesbetrieb ohne Netz mit Exit-Code 4 oder lässt sich ein Bericht nicht senden, holt der Dirigent beides
nach, sobald das Netz wieder da ist, spätestens nach dem laufenden Block. Die Aufarbeitung arbeitet ohne
Netz von ihrem Vorrat geladener Folgen weiter. Ein Leerlauf ohne Netz endet, wenn es zurückkommt.
Anlass: In der Nacht zum 24.12.2026 fehlte das Netz mehrere Stunden, und der Tagesbetrieb fiel aus.

Vor jeder Aufgabe entlädt der Dirigent alle Modelle aus Ollama, damit das Modell der nächsten Aufgabe ganz
auf die Grafikkarten passt (siehe modelle_entladen). Abschalten mit [ollama] entladen = false.

Der Dirigent startet nichts von selbst und fährt den Rechner nur herunter, wenn das Stoppsignal mit
stopp --herunterfahren kam ([dauerbetrieb] herunterfahren, Vorgabe systemctl poweroff). Jede Aufgabe
nutzt ihre eigene Sperre, Stoppdatei und Temperaturpause. Die Ausgaben der Aufgaben landen
je Tag und Aufgabe unter DATEN/logs/, die Zeilen des Dirigenten in DATEN/dirigent.log.
"""

import argparse
import csv
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent
NEUSTART_AUFGABEN = ("abschrift", "anreicherung", "aufarbeitung", "sichtung")
SPERRE_BELEGT = 5      # Exit-Code der Aufgaben, wenn die Sperre des Lesesaals belegt ist
KEIN_NETZ = 4          # Exit-Code von netz.py, Tagesbetrieb und nachricht.py ohne Netz
NETZ_PRUEFEN = timedelta(minutes=5)  # so oft wird im Leerlauf ohne Netz neu gefragt
BERICHT_ZEICHEN = 470  # nachricht.py setzt „@konto “ davor und schneidet nach 490 Zeichen ab
# Teile der Aufarbeitung aus der Zeile „Aufarbeitung nach Art“ von tagesbetrieb.py --stand
ARTEN = {"vortraege5": "Vorträge 5", "vortraege4": "Vorträge 4", "uebrige": "übrige", "eingang": "Eingang"}
FELDNAMEN = {"vortraege5": "Vorträge 5", "vortraege4": "Vorträge 4", "uebrige": "Podcasts und Videos"}
ENDLOS = datetime(9999, 1, 1)  # Ende im Dauerbetrieb; weit genug, dass auch ENDLOS + nachlauf gültig bleibt


def naechste(uhrzeit_text, nach=None):
    """Der nächste Zeitpunkt nach nach (Vorgabe jetzt) mit dieser Uhrzeit HH:MM, heute oder morgen."""
    nach = nach or datetime.now()
    stunde, _, minute = uhrzeit_text.partition(":")
    ziel = nach.replace(hour=int(stunde), minute=int(minute or 0), second=0, microsecond=0)
    return ziel if ziel > nach else ziel + timedelta(days=1)


def zeitraum(beginn, ende):
    """„13.12. 22:00 bis 23:10“, über Mitternacht „13.12. 22:00 bis 14.12. 22:00“."""
    return f"{beginn:%d.%m. %H:%M} bis " + (f"{ende:%H:%M}" if ende.date() == beginn.date() else f"{ende:%d.%m. %H:%M}")


def lade_konfiguration():
    """config.toml aus dem Repo, darüber die optionale config.lokal.toml für Einstellungen, die nicht ins Repo gehören.

    Abschnitte der lokalen Datei ergänzen die der config.toml, gleiche Schlüssel überschreiben sie."""
    with open(PROJEKT / "config.toml", "rb") as datei:
        konf = tomllib.load(datei)
    lokal = PROJEKT / "config.lokal.toml"
    if lokal.exists():
        with open(lokal, "rb") as datei:
            for abschnitt, werte in tomllib.load(datei).items():
                if isinstance(werte, dict):
                    konf.setdefault(abschnitt, {}).update(werte)
                else:
                    konf[abschnitt] = werte
    return konf


class Dirigent:
    def __init__(self, konf):
        self.konf = konf
        self.daten = Path(konf["pfade"]["daten"])
        self.daten.mkdir(parents=True, exist_ok=True)
        (self.daten / "logs").mkdir(exist_ok=True)
        self.log_pfad = self.daten / "dirigent.log"
        self.stoppdatei = self.daten / "stopp"
        self.zustand_pfad = self.daten / "zustand.json"
        self.lesesaal = Path(konf["lesesaal"]["ordner"])
        self.zettelkasten = Path(konf["zettelkasten"]["ordner"])
        kurs = konf["kursaufnahmen"]
        self.video_quelle = Path(kurs["quelle"])
        self.video_ziel = Path(kurs["klein"])
        self.video_archiv = Path(kurs["archiv"])
        self.archiv_platte = Path(kurs["archiv_platte"])
        self.transkribieren_ab = kurs.get("transkribieren_ab", "")
        self.noscribe = Path(kurs["noscribe"])
        self.noscribe_optionen = list(kurs.get("noscribe_optionen", []))
        self.kursplan_pfad = Path(kurs["kursplan"]) if kurs.get("kursplan") else None
        self.nachlauf = timedelta(minutes=int(konf["zeit"].get("nachlauf_minuten", 15)))
        self.neustart_mindestens = float(konf["zeit"].get("neustart_mindestens_minuten", 10))
        self.sperre_warten = timedelta(minutes=float(konf["zeit"].get("sperre_warten_minuten", 2)))
        self.lesesaal_sperre = Path(konf["lesesaal"].get("daten", "/mnt/daten/lesesaal")) / "tagesbetrieb.lock"
        self.block_gesperrt = False   # hat die belegte Sperre den letzten Block ganz verhindert?
        dauer = konf.get("dauerbetrieb", {})
        self.leerlauf_dauer = timedelta(minutes=float(dauer.get("leerlauf_minuten", 120)))
        self.tagesbeginn_um = str(dauer.get("tagesbeginn", "05:00"))
        self.bericht_um = str(dauer.get("bericht", "22:00"))
        self.tagesbetrieb_hoechstens = timedelta(minutes=float(dauer.get("tagesbetrieb_hoechstens_minuten", 120)))
        self.herunterfahren_befehl = list(dauer.get("herunterfahren", ["systemctl", "poweroff"]))
        self.termine = {}      # im Dauerbetrieb: nächster Tagesbeginn und nächster Bericht
        # für den Bericht am Ende eines Laufs
        self.bloecke = []      # (Aufgabe, Sekunden)
        self.vorfaelle = []    # beendete Schritte, Exit-Codes ungleich 0, Warnungen
        self.beendet = False   # wurde der letzte Schritt vom Dirigenten beendet?
        self.zettel = {}       # geholt und geschrieben, für den Bericht
        self.tagesbetrieb_offen = False  # Tagesbetrieb ohne Netz ausgefallen, wird nachgeholt
        self.berichte_offen = []         # (Text, Kennung) nicht gesendeter Berichte

    # Hilfen

    def log(self, text):
        zeile = f"{datetime.now():%d.%m. %H:%M:%S} {text}"
        print(zeile, flush=True)

    def gestoppt(self):
        return self.stoppdatei.exists()

    def herunterfahren_gewuenscht(self):
        """Das Stoppsignal kam mit stopp --herunterfahren."""
        try:
            return self.stoppdatei.read_text(encoding="utf-8").strip() == "herunterfahren"
        except OSError:
            return False

    def grenze(self, ende):
        """ende, im Dauerbetrieb aber nicht über den nächsten Termin hinaus."""
        return min([ende, *self.termine.values()])

    def termin_faellig(self):
        return any(datetime.now() >= t for t in self.termine.values())

    def sperre_halter(self):
        """Wer die Sperre des Lesesaals hält, aus /proc/locks: „PID Befehl“, sonst „unbekannt“."""
        try:
            stat = self.lesesaal_sperre.stat()
            for zeile in Path("/proc/locks").read_text().splitlines():
                felder = zeile.split()
                if len(felder) < 6 or not felder[5].endswith(f":{stat.st_ino}"):
                    continue
                pid = felder[4]
                befehl = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
                teile = befehl.split()
                kurz = " ".join([Path(teile[1]).name] + teile[2:4]) if len(teile) > 1 else befehl
                return f"{pid} {kurz}".strip()
        except OSError:
            pass
        return "unbekannt"

    def mit_sperre_warten(self, name, befehl, ordner, ende, frist=None):
        """Führt eine Aufgabe aus. Endet sie mit SPERRE_BELEGT, wird gewartet und neu versucht, solange bis ende
        Zeit bleibt. frist ist die Grenze für den Lauf selbst, Vorgabe ende. Gibt (Exit-Code, Sekunden) zurück;
        die Wartezeit zählt nicht als Laufzeit."""
        frist = frist or ende
        code, sek = self.aufgabe_ausfuehren(name, befehl, ordner, frist=frist)
        versuche = 0
        while code == SPERRE_BELEGT and not self.beendet and not self.gestoppt() \
                and datetime.now() + self.sperre_warten < ende:
            versuche += 1
            if versuche == 1:
                self.log(f"  {name}: Sperre des Lesesaals belegt von {self.sperre_halter()}, "
                         f"neuer Versuch alle {self.sperre_warten.total_seconds() / 60:.0f} min bis {ende:%H:%M}")
            weiter = datetime.now() + self.sperre_warten
            while datetime.now() < weiter and not self.gestoppt():
                time.sleep(10)
            if self.gestoppt():
                break
            code, sek_neu = self.aufgabe_ausfuehren(name, befehl, ordner, frist=frist)
            sek += sek_neu
        if versuche and code != SPERRE_BELEGT:
            self.log(f"  {name}: Sperre nach {versuche} Wartezeit(en) frei")
        if code == SPERRE_BELEGT:
            self.log(f"  {name}: Sperre bis zur Blockgrenze belegt von {self.sperre_halter()}")
        return code, sek

    def zustand(self, **werte):
        alt = json.loads(self.zustand_pfad.read_text(encoding="utf-8")) if self.zustand_pfad.exists() else {}
        alt.update(werte)
        self.zustand_pfad.write_text(json.dumps(alt, ensure_ascii=False, indent=1), encoding="utf-8")

    def python(self, ordner):
        venv = ordner / ".venv" / "bin" / "python"
        return str(venv if venv.exists() else sys.executable)

    def ausgabe(self, befehl, ordner):
        """Kurzer Aufruf, dessen Ausgabe gebraucht wird (Bestand zählen)."""
        try:
            erg = subprocess.run(befehl, cwd=ordner, capture_output=True, text=True, timeout=900)
            return erg.stdout + erg.stderr
        except (OSError, subprocess.SubprocessError) as fehler:
            return f"FEHLER {fehler}"

    def aufgabe_ausfuehren(self, name, befehl, ordner, frist=None):
        """Langer Aufruf; Ausgabe ins Tageslog der Aufgabe. Gibt (Exit-Code, Sekunden) zurück.

        Mit frist wird der Aufruf beendet, wenn er frist plus nachlauf überschreitet. Er läuft dafür
        in einer eigenen Prozessgruppe, damit auch Unterprozesse wie lftp oder ffmpeg mit enden."""
        log = self.daten / "logs" / f"{datetime.now():%Y-%m-%d}_{name}.log"
        beginn = time.monotonic()
        self.beendet = False
        with open(log, "a", encoding="utf-8") as datei:
            datei.write(f"\n===== {datetime.now():%d.%m.%Y %H:%M} {' '.join(befehl)}\n")
            datei.flush()
            prozess = subprocess.Popen(befehl, cwd=ordner, stdout=datei, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, env=dict(os.environ, PYTHONUNBUFFERED="1"),
                                       start_new_session=frist is not None)
            code = self.abwarten(name, prozess, frist + self.nachlauf if frist else None, datei)
        return code, time.monotonic() - beginn

    def abwarten(self, name, prozess, grenze, datei):
        """Wartet auf den Prozess. Ist die Grenze überschritten, wird seine Prozessgruppe beendet."""
        if grenze is None:
            return prozess.wait()
        while True:
            try:
                return prozess.wait(timeout=30)
            except subprocess.TimeoutExpired:
                if datetime.now() >= grenze:
                    break
        minuten = self.nachlauf.total_seconds() / 60
        self.log(f"  {name} überzieht die Grenze um mehr als {minuten:.0f} min und wird beendet")
        self.vorfaelle.append(f"{name} über Grenze {grenze - self.nachlauf:%H:%M}, um {datetime.now():%H:%M} beendet")
        self.beendet = True
        datei.write(f"\n===== {datetime.now():%d.%m.%Y %H:%M} vom Dirigenten beendet, "
                    f"Grenze {grenze:%H:%M} überschritten\n")
        datei.flush()
        code = None
        for zeichen in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(prozess.pid, zeichen)
            except ProcessLookupError:
                break
            try:
                code = prozess.wait(timeout=60)
                break
            except subprocess.TimeoutExpired:
                self.log(f"  {name} reagiert nicht auf {zeichen.name}")
        if code is None:
            code = prozess.wait()
        try:
            os.killpg(prozess.pid, signal.SIGKILL)  # übrig gebliebene Unterprozesse
        except ProcessLookupError:
            pass
        self.log(f"  {name} beendet mit Exit-Code {code}")
        return code

    # Bestände

    def offen(self, name):
        """Wie viel bei einer Aufgabe noch offen ist, oder None, wenn es sich nicht feststellen lässt."""
        return self.zaehlen(name)[0]

    def zaehlen(self, name):
        """(offen, erledigt, gesamt) einer Aufgabe; was sich nicht feststellen lässt, ist None.

        offen ist, was die Aufgabe jetzt bearbeiten kann. erledigt und gesamt kommen aus der
        --stand-Ausgabe, etwa „13457 Bilder, 6869 abgeschrieben, 6581 offen“ oder
        „26022 Einheiten: 2390 angereichert, 20078 bereit, …“."""
        if name == "abschrift":
            text = self.ausgabe([self.python(self.zettelkasten), "abschreiben.py", "--stand"], self.zettelkasten)
            treffer = re.search(r"(\d+) offen", text)
        elif name == "anreicherung":
            text = self.ausgabe([self.python(self.zettelkasten), "anreichern.py", "--stand"], self.zettelkasten)
            treffer = re.search(r"(\d+) bereit", text)
        elif name == "aufarbeitung":
            text = self.lesesaal_stand()
            treffer = re.search(r"Aufarbeitung \(A\): \d+ erledigt, (\d+) offen", text)
        elif name in ARTEN:
            teil = re.search(rf"{re.escape(ARTEN[name])}: (\d+) erledigt, (\d+) offen", self.lesesaal_stand())
            if not teil:
                return None, None, None
            erledigt, offen = int(teil.group(1)), int(teil.group(2))
            return offen, erledigt, erledigt + offen
        elif name == "sichtung":
            text = self.ausgabe([self.python(self.lesesaal), "vortraege.py", "--stand"], self.lesesaal)
            treffer = re.search(r"(\d+) offen", text)
        elif name == "kursaufnahmen":
            # Ohne Archivplatte fehlen die Prüfsummen, und verkleinerte Fassungen sähen wie Originale aus.
            if not os.path.ismount(self.archiv_platte):
                return None, None, None
            return len(self.aufnahmen()), None, None
        else:
            return None, None, None
        offen = int(treffer.group(1)) if treffer else None
        if name == "aufarbeitung":
            fertig = re.search(r"Aufarbeitung \(A\): (\d+) erledigt", text)
            return offen, (int(fertig.group(1)) if fertig else None), \
                (int(fertig.group(1)) + offen if fertig and offen is not None else None)
        fertig = re.search(r"(\d+) (?:abgeschrieben|angereichert|bewertet)", text)
        gesamt = re.search(r"(\d+) (?:Bilder|Einheiten|Vorträge)\b", text)
        return offen, (int(fertig.group(1)) if fertig else None), (int(gesamt.group(1)) if gesamt else None)

    def lesesaal_stand(self):
        """Ausgabe von tagesbetrieb.py --stand. Bericht und Profil brauchen sie mehrfach hintereinander,
        deshalb gilt eine Ausgabe eine Minute lang."""
        jetzt = time.monotonic()
        if getattr(self, "_stand_text", None) is None or jetzt - self._stand_zeit > 60:
            self._stand_text = self.ausgabe([self.python(self.lesesaal), "tagesbetrieb.py", "--stand"], self.lesesaal)
            self._stand_zeit = jetzt
        return self._stand_text

    def archiviert(self, aufnahme):
        return (self.video_archiv / f"{aufnahme.name}.sha256").exists()

    def aufnahmen(self):
        """Originale auf der Datenplatte; jede ist offen, bis sie im Archiv liegt.

        Nach dem Archivieren liegt unter demselben Namen die verkleinerte Fassung in video/, neben dem
        Transkript. Daran, dass im Archiv eine Prüfsumme zu diesem Namen liegt, ist sie zu erkennen."""
        if not self.video_quelle.exists():
            return []
        return sorted(p for p in self.video_quelle.iterdir()
                      if p.suffix.lower() in (".mkv", ".mp4") and ".teil" not in p.name and not self.archiviert(p))

    def einsortieren(self):
        """Verkleinerte Fassungen archivierter Aufnahmen neben ihr Transkript in video/ legen."""
        if not self.video_archiv.exists() or not self.video_ziel.exists():
            return
        for summe in sorted(self.video_archiv.glob("*.sha256")):
            original = self.video_quelle / summe.name.removesuffix(".sha256")
            klein = self.video_ziel / f"{original.stem}.mkv"
            ziel = original.with_suffix(".mkv")
            if klein.exists() and not ziel.exists() and not original.exists():
                shutil.move(klein, ziel)
                self.log(f"  verkleinerte Fassung nach {ziel}")

    def transkript(self, aufnahme):
        return aufnahme.with_suffix(".html")

    def braucht_transkript(self, aufnahme):
        """Ab dem Datum in [kursaufnahmen] transkribieren_ab; ältere Aufnahmen sind schon von Hand erledigt."""
        if self.transkript(aufnahme).exists():
            return False
        return aufnahme.name[:10] >= self.transkribieren_ab if self.transkribieren_ab else True

    def klein(self, aufnahme):
        return self.video_ziel / f"{aufnahme.stem}.mkv"

    def modelle_entladen(self):
        """Vor jeder Aufgabe alle Modelle aus Ollama entladen. Bleibt das Modell der vorigen Aufgabe geladen,
        während die nächste ein anderes lädt, teilt Ollama den Grafikspeicher auf und legt einen Teil auf den
        Prozessor. Diese Aufteilung bleibt, bis das Modell entladen wird, und macht jede Anfrage drei- bis
        fünfmal langsamer (am 05.12.2026: qwen3:32b zu 11 % auf dem Prozessor, 538 statt 110 Sekunden je
        Abschnitt). Neu laden kostet dagegen nur Sekunden. Abschalten mit [ollama] entladen = false."""
        einst = self.konf.get("ollama", {})
        if not einst.get("entladen", True):
            return
        adresse = einst.get("adresse", "http://localhost:11434").rstrip("/")
        try:
            with urllib.request.urlopen(f"{adresse}/api/ps", timeout=30) as antwort:
                modelle = json.load(antwort).get("models", [])
            for m in modelle:
                anfrage = urllib.request.Request(f"{adresse}/api/generate", method="POST",
                                                 data=json.dumps({"model": m["name"], "keep_alive": 0}).encode(),
                                                 headers={"Content-Type": "application/json"})
                urllib.request.urlopen(anfrage, timeout=120).close()
                anteil = round(100 * m.get("size_vram", 0) / max(m.get("size", 1), 1))
                self.log(f"  Modell {m['name']} entladen" + (f" (lag nur zu {anteil} % auf den Grafikkarten)"
                                                             if anteil < 100 else ""))
        except (OSError, ValueError) as fehler:
            self.log(f"  Ollama nicht erreichbar beim Entladen: {fehler}")

    # Aufgaben

    def netz_da(self):
        """Ist das Internet erreichbar? Im Zweifel ja, damit ein Fehler hier nichts aufhält."""
        if not (self.lesesaal / "netz.py").exists():
            return True
        try:
            return subprocess.run([self.python(self.lesesaal), "netz.py"], cwd=self.lesesaal,
                                  capture_output=True, timeout=60).returncode != KEIN_NETZ
        except (OSError, subprocess.TimeoutExpired):
            return True

    def nachholen(self, ende):
        """Ist das Netz wieder da, ausgefallenen Tagesbetrieb und nicht gesendete Berichte nachholen."""
        if not (self.tagesbetrieb_offen or self.berichte_offen) or not self.netz_da():
            return
        offen, self.berichte_offen = self.berichte_offen, []
        for text, kennung in offen:
            self.log("Bericht nachsenden")
            self.bericht_senden(text, kennung)
        if self.tagesbetrieb_offen:
            self.log("Netz wieder da, Tagesbetrieb nachholen")
            self.neues_holen(bestandsbericht=False)
            self.neues_einlaufen(ende, lesesaal=True, lesesaal_zuerst=True)

    def finanzpresse_offen(self):
        """Wie viele Zeitungsausgaben offen sind, laut finanzpresse.py --stand; 0, wenn abgeschaltet."""
        if not self.konf.get("finanzpresse", {}).get("aktiv", True):
            return 0
        text = self.ausgabe([self.python(self.lesesaal), "finanzpresse.py", "--stand"], self.lesesaal)
        treffer = re.search(r"Finanzpresse: (\d+) offen", text)
        return int(treffer.group(1)) if treffer else 0

    def finanzpresse(self, bis):
        """Neue oder unfertige Zeitungsausgaben auswerten. Exit-Code 3 (Stopp, Frist) und 5 (Sperre belegt)
        sind keine Vorfälle: Der Stand bleibt, der nächste Aufruf macht weiter."""
        if self.gestoppt() or datetime.now() >= bis or not self.finanzpresse_offen():
            return
        if not self.netz_da():
            self.log("Finanzpresse: kein Netz für Wikipedia und Hochladen, wartet")
            return
        self.zustand(aufgabe="finanzpresse", seit=datetime.now().isoformat(timespec="seconds"), block_bis="")
        self.log("Finanzpresse")
        self.modelle_entladen()
        code, sek = self.aufgabe_ausfuehren(
            "finanzpresse", [self.python(self.lesesaal), "finanzpresse.py", "--bis", f"{bis:%Y-%m-%dT%H:%M}"],
            self.lesesaal, frist=bis)
        self.log(f"  Finanzpresse fertig nach {sek / 60:.0f} min, Exit-Code {code}")
        self.bloecke.append(("finanzpresse", sek))
        if code not in (0, 3, 5) and not self.beendet:
            self.vorfaelle.append(f"finanzpresse Exit-Code {code} ({datetime.now():%H:%M})")

    def lesesaal_tagesbetrieb(self, bis):
        """Tagesbetrieb ohne Aufarbeitung. Laufen darf er bis bis, im Dauerbetrieb höchstens
        [dauerbetrieb] tagesbetrieb_hoechstens_minuten; auf die Sperre warten höchstens einen Block lang."""
        if self.termine:
            bis = min(bis, datetime.now() + self.tagesbetrieb_hoechstens)
        self.zustand(aufgabe="lesesaal", seit=datetime.now().isoformat(timespec="seconds"), block_bis="")
        self.log("Lesesaal-Tagesbetrieb")
        self.tagesbetrieb_offen = False
        self.modelle_entladen()
        code, sek = self.mit_sperre_warten(
            "lesesaal", [self.python(self.lesesaal), "tagesbetrieb.py", "--ohne-archiv"], self.lesesaal,
            min(bis, datetime.now() + timedelta(minutes=int(self.konf["zeit"].get("block_minuten", 90)))), frist=bis)
        self.log(f"  Lesesaal fertig nach {sek / 60:.0f} min, Exit-Code {code}")
        self.bloecke.append(("lesesaal", sek))
        if code == SPERRE_BELEGT:
            self.vorfaelle.append(f"Lesesaal-Tagesbetrieb ausgelassen, Sperre belegt ({datetime.now():%H:%M})")
        elif code == KEIN_NETZ and not self.beendet:
            self.tagesbetrieb_offen = True
            self.vorfaelle.append(f"Lesesaal ohne Netz ({datetime.now():%H:%M}), wird nachgeholt")
        elif code and not self.beendet:
            self.vorfaelle.append(f"lesesaal Exit-Code {code} ({datetime.now():%H:%M})")

    def aufruf(self, name, ende):
        """Befehl und Arbeitsordner einer Aufgabe mit Blockgrenze; die Minuten zählen ab jetzt."""
        minuten = max(1, int((ende - datetime.now()).total_seconds() // 60))
        if name == "abschrift":
            return [self.python(self.zettelkasten), "abschreiben.py", "--minuten", str(minuten)], self.zettelkasten
        if name == "anreicherung":
            return [self.python(self.zettelkasten), "anreichern.py", "--minuten", str(minuten)], self.zettelkasten
        if name == "sichtung":
            return [self.python(self.lesesaal), "vortraege.py", "sichten", "--minuten", str(minuten)], self.lesesaal
        return ([self.python(self.lesesaal), "tagesbetrieb.py", "--nur-archiv", "--archiv-bis",
                 f"{ende:%Y-%m-%dT%H:%M}"], self.lesesaal)

    def fuehre(self, name, ende):
        self.zustand(aufgabe=name, seit=datetime.now().isoformat(timespec="seconds"),
                     block_bis=ende.isoformat(timespec="minutes"))
        self.log(f"{name} bis {ende:%H:%M}")
        self.modelle_entladen()
        self.block_gesperrt = False
        if name in NEUSTART_AUFGABEN:
            code, sek = self.mit_sperre_warten(name, *self.aufruf(name, ende), ende)
            rest = (ende - datetime.now()).total_seconds() / 60
            if code == SPERRE_BELEGT:
                self.block_gesperrt = True
            elif (code and not self.beendet and not self.gestoppt()
                    and self.neustart_mindestens > 0 and rest >= self.neustart_mindestens):
                self.log(f"  {name} endete nach {sek / 60:.0f} min mit Exit-Code {code}, "
                         f"einmaliger Neustart bis {ende:%H:%M}")
                self.vorfaelle.append(f"{name} Exit-Code {code} ({datetime.now():%H:%M}), neu gestartet")
                code, sek_neu = self.mit_sperre_warten(name, *self.aufruf(name, ende), ende)
                sek += sek_neu
        elif name == "kursaufnahmen":
            code, sek = self.kursaufnahmen(ende)
        else:
            self.log(f"  unbekannte Aufgabe {name}, übersprungen")
            return 0.0
        self.log(f"  {name} fertig nach {sek / 60:.0f} min, Exit-Code {code}")
        self.bloecke.append((name, sek))
        if code == SPERRE_BELEGT:
            self.vorfaelle.append(f"{name} ausgelassen, Sperre belegt ({datetime.now():%H:%M})")
        elif code and not self.beendet:
            self.vorfaelle.append(f"{name} Exit-Code {code} ({datetime.now():%H:%M})")
        return sek

    # Namen nach dem Kursplan

    def kursplan(self):
        """Datum -> Namensteil, etwa "2026-11-17" -> "Finanzmanagement_Hey"."""
        if not self.kursplan_pfad or not self.kursplan_pfad.exists():
            return {}
        zeilen = [z for z in self.kursplan_pfad.read_text(encoding="utf-8").splitlines() if z and not z.startswith("#")]
        return {z["datum"]: z["kurz"] for z in csv.DictReader(zeilen, delimiter=";") if z.get("kurz")}

    def namensplan(self, dateien):
        """Gewünschter Name je Datei: Datum, Fach und Dozent; eine zweite Aufnahme desselben Abends bekommt _2."""
        plan = self.kursplan()
        je_tag = {}
        for datei in sorted(dateien, key=lambda p: p.name):
            if re.match(r"\d{4}-\d{2}-\d{2}_", datei.name) and datei.name[:10] in plan:
                je_tag.setdefault(datei.name[:10], []).append(datei)
        neu = {}
        for tag, liste in je_tag.items():
            for nr, datei in enumerate(liste, 1):
                neu[datei] = f"{tag}_{plan[tag]}" + (f"_{nr}" if nr > 1 else "")
        return neu

    def benennen(self):
        """Neue Originale und ihr Transkript in video/ nach dem Kursplan benennen, solange sie nicht archiviert sind."""
        for datei, stamm in self.namensplan(self.aufnahmen()).items():
            if datei.stem == stamm:
                continue
            ziel = datei.with_name(stamm + datei.suffix)
            if ziel.exists() or ziel.with_suffix(".html").exists():
                self.log(f"  {ziel.name} gibt es schon, {datei.name} bleibt, wie es ist")
                continue
            if self.transkript(datei).exists():
                self.transkript(datei).rename(ziel.with_suffix(".html"))
            datei.rename(ziel)
            self.log(f"  umbenannt: {datei.name} -> {ziel.name}")

    def umbenennen_bestand(self, ausfuehren):
        """Schon archivierte Aufnahmen nach dem Kursplan umbenennen: im Archiv (Original, Prüfsumme,
        Transkript) und in video/ (kleine Fassung, Transkript). Ohne ausfuehren nur anzeigen."""
        summen = sorted(self.video_archiv.glob("*.sha256")) if self.video_archiv.exists() else []
        originale = [self.video_archiv / s.name.removesuffix(".sha256") for s in summen]
        plan = self.namensplan(originale)
        aenderungen = [(o, stamm) for o, stamm in plan.items() if o.stem != stamm]
        for original, stamm in aenderungen:
            print(f"{original.name:32} -> {stamm}{original.suffix}")
            if not ausfuehren:
                continue
            paare = [
                (original, original.with_name(stamm + original.suffix)),
                (original.with_suffix(".html"), original.with_name(stamm + ".html")),
                (self.video_quelle / (original.stem + ".mkv"), self.video_quelle / (stamm + ".mkv")),
                (self.video_quelle / (original.stem + ".html"), self.video_quelle / (stamm + ".html")),
                (self.video_ziel / (original.stem + ".mkv"), self.video_ziel / (stamm + ".mkv")),
            ]
            if any(neu.exists() for alt, neu in paare if alt.exists()):
                print("  Ziel gibt es schon, übersprungen")
                continue
            for alt, neu in paare:
                if alt.exists():
                    alt.rename(neu)
            summe_alt = self.video_archiv / f"{original.name}.sha256"
            summe_neu = self.video_archiv / f"{stamm}{original.suffix}.sha256"
            wert = summe_alt.read_text().split()[0]
            summe_neu.write_text(f"{wert}  {stamm}{original.suffix}\n")
            summe_alt.unlink()
        if not aenderungen:
            print("Alles schon nach dem Kursplan benannt.")
        elif not ausfuehren:
            print(f"\n{len(aenderungen)} Aufnahmen. Mit --ausfuehren umbenennen.")

    def transkribieren(self, aufnahme):
        """noScribe ohne Fenster; das Ergebnis erhält seinen Namen erst, wenn es vollständig ist."""
        teil = aufnahme.with_name(f"{aufnahme.stem}.teil.html")
        self.log(f"  transkribiere {aufnahme.name}")
        code, sek = self.aufgabe_ausfuehren("kursaufnahmen", [
            str(self.noscribe / "venv" / "bin" / "python"), "-m", "noScribe", str(aufnahme), str(teil), "--no-gui",
            *self.noscribe_optionen], self.noscribe)
        if code != 0 or not teil.exists() or teil.stat().st_size < 2000:
            self.log(f"  Transkription fehlgeschlagen: {aufnahme.name}, Exit-Code {code}")
            return False
        teil.rename(self.transkript(aufnahme))
        self.log(f"  Transkript fertig nach {sek / 60:.0f} min: {self.transkript(aufnahme).name}")
        return True

    def neue_transkripte(self, bis):
        """Schritt 1 des Laufs: alle Aufnahmen ohne Transkript, ohne Blockgrenze, aber nicht nach bis beginnen."""
        for aufnahme in self.aufnahmen():
            if self.gestoppt() or datetime.now() >= bis:
                return
            if self.braucht_transkript(aufnahme):
                self.zustand(aufgabe="transkription", seit=datetime.now().isoformat(timespec="seconds"),
                             block_bis="")
                self.transkribieren(aufnahme)

    def verkleinern(self, aufnahme):
        ziel = self.klein(aufnahme)
        teil = self.video_ziel / f"{aufnahme.stem}.teil.mkv"
        self.video_ziel.mkdir(parents=True, exist_ok=True)
        self.log(f"  verkleinere {aufnahme.name}")
        code, _ = self.aufgabe_ausfuehren("kursaufnahmen", [
            "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-i", str(aufnahme),
            "-map", "0:v:0", "-map", "0:a:0", "-c:v", "hevc_nvenc", "-preset", "p5", "-rc", "vbr",
            "-cq", "30", "-b:v", "0", "-r", "15", "-c:a", "aac", "-b:a", "96k", str(teil)], self.video_ziel)
        if code != 0:
            self.log(f"  Fehler beim Verkleinern von {aufnahme.name}, Exit-Code {code}")
            return False
        dq, dz = self.laenge(aufnahme), self.laenge(teil)
        if dz is None:
            self.log(f"  Ergebnis ohne lesbare Länge: {aufnahme.name}")
            return False
        if dq is not None and abs(dq - dz) > 5:
            self.log(f"  Länge weicht ab ({dq:.0f} s / {dz:.0f} s): {aufnahme.name}")
            return False
        teil.rename(ziel)
        self.log(f"  verkleinert: {ziel.name}, {ziel.stat().st_size / 1e6:.0f} MB, {dz / 60:.0f} min"
                 + ("" if dq is not None else ", Original ohne Längenangabe"))
        return True

    @staticmethod
    def pruefsumme(pfad):
        h = hashlib.sha256()
        with open(pfad, "rb") as datei:
            while block := datei.read(16 * 1024 * 1024):
                h.update(block)
        return h.hexdigest()

    def archivieren(self, aufnahme):
        """Original auf die Archivplatte; gelöscht wird es erst, wenn die Kopie dieselbe Prüfsumme hat."""
        if not os.path.ismount(self.archiv_platte):
            self.log(f"  Archivplatte {self.archiv_platte} nicht eingehängt, {aufnahme.name} bleibt liegen")
            return False
        self.video_archiv.mkdir(parents=True, exist_ok=True)
        groesse = aufnahme.stat().st_size
        if shutil.disk_usage(self.video_archiv).free < groesse + 5e9:
            self.log(f"  Archivplatte voll, {aufnahme.name} bleibt liegen")
            return False
        ziel = self.video_archiv / aufnahme.name
        teil = self.video_archiv / f"{aufnahme.stem}.teil{aufnahme.suffix}"
        self.log(f"  archiviere {aufnahme.name} ({groesse / 1e9:.1f} GB)")
        beginn = time.monotonic()
        try:
            shutil.copyfile(aufnahme, teil)
            os.sync()
            quelle_summe, kopie_summe = self.pruefsumme(aufnahme), self.pruefsumme(teil)
        except OSError as fehler:
            self.log(f"  Kopieren fehlgeschlagen: {fehler}")
            teil.unlink(missing_ok=True)
            return False
        if quelle_summe != kopie_summe:
            self.log(f"  Prüfsumme weicht ab, Kopie verworfen, Original bleibt: {aufnahme.name}")
            teil.unlink(missing_ok=True)
            return False
        teil.rename(ziel)
        (self.video_archiv / f"{aufnahme.name}.sha256").write_text(f"{kopie_summe}  {aufnahme.name}\n")
        if self.transkript(aufnahme).exists():
            shutil.copyfile(self.transkript(aufnahme), self.video_archiv / self.transkript(aufnahme).name)
        aufnahme.unlink()
        self.log(f"  archiviert und geprüft nach {(time.monotonic() - beginn) / 60:.0f} min, Original gelöscht")
        self.einsortieren()
        return True

    def kursaufnahmen(self, ende):
        """Je Aufnahme der Reihe nach: transkribieren, verkleinern, archivieren. Ein begonnener Schritt wird fertig."""
        beginn = time.monotonic()
        if not os.path.ismount(self.archiv_platte):
            # Ohne Archivplatte fehlen die Prüfsummen, an denen die kleinen Fassungen in video/ zu erkennen sind.
            # Sie sähen dann wie Originale aus und würden ein zweites Mal verkleinert (so geschehen am 24.11.2026).
            self.log(f"  Archivplatte {self.archiv_platte} nicht eingehängt, Kursaufnahmen ausgelassen")
            return 0, time.monotonic() - beginn
        self.benennen()
        for aufnahme in self.aufnahmen():
            for schritt in ("transkript", "klein", "archiv"):
                if self.gestoppt() or datetime.now() >= ende:
                    return 0, time.monotonic() - beginn
                if schritt == "transkript" and self.braucht_transkript(aufnahme):
                    if not self.transkribieren(aufnahme):
                        break
                elif schritt == "klein" and not self.klein(aufnahme).exists():
                    if not self.verkleinern(aufnahme):
                        break
                elif schritt == "archiv":
                    self.archivieren(aufnahme)
        return 0, time.monotonic() - beginn

    def laenge(self, pfad):
        text = self.ausgabe(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                             str(pfad)], pfad.parent).strip()
        try:
            return float(text)
        except ValueError:
            return None

    # Lauf

    def kurz_ausfuehren(self, name, befehl, ordner, minuten):
        """Kurzer Aufruf mit Zeitgrenze; Ausgabe ins Tageslog der Aufgabe. Gibt (Exit-Code oder None, Text) zurück."""
        log = self.daten / "logs" / f"{datetime.now():%Y-%m-%d}_{name}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        try:
            erg = subprocess.run(befehl, cwd=ordner, capture_output=True, text=True, timeout=minuten * 60,
                                 stdin=subprocess.DEVNULL, env=dict(os.environ, PYTHONUNBUFFERED="1"))
            code, text = erg.returncode, erg.stdout + erg.stderr
        except subprocess.TimeoutExpired as fehler:
            code, text = "abgebrochen", f"{fehler.stdout or ''}\nnach {minuten} min abgebrochen"
        except OSError as fehler:
            code, text = None, f"nicht gestartet: {fehler}"
        if isinstance(text, bytes):
            text = text.decode(errors="replace")
        with open(log, "a", encoding="utf-8") as datei:
            datei.write(f"\n===== {datetime.now():%d.%m.%Y %H:%M} {' '.join(befehl)}\n{text}\n")
        return code, text

    @staticmethod
    def letzte_zeile(text):
        zeilen = [z.strip() for z in str(text).strip().splitlines() if z.strip()]
        return zeilen[-1][:120] if zeilen else ""

    def zettel_holen(self):
        """Zu Beginn eines Laufs: neue Beiträge der Zettelkasten-Konten holen und alle Quellen neu einlesen.

        Scheitert das Holen, etwa weil das Konto des Lesezugangs einem anderen nicht mehr folgt, wird trotzdem
        eingelesen, damit ein von Hand abgelegter Export ankommt. Fehler stehen als Vorfall im Bericht und
        halten den Lauf nicht auf. Abschalten mit [zettelkasten] holen = false."""
        if not self.konf["zettelkasten"].get("holen", False) or self.gestoppt():
            return
        self.zustand(aufgabe="zettel holen", seit=datetime.now().isoformat(timespec="seconds"), block_bis="")
        py = self.python(self.zettelkasten)
        code, text = self.kurz_ausfuehren("zettelkasten", [py, "holen.py"], self.zettelkasten, 15)
        neu = re.search(r"Neue Beiträge zusammen: (\d+)", text)
        if code == 0 and neu:
            self.zettel["geholt"] = self.zettel.get("geholt", 0) + int(neu.group(1))  # im Dauerbetrieb mehrmals je Bericht
            self.log(f"Zettel holen: {neu.group(1)} neue Beiträge")
        else:
            grund = self.letzte_zeile(text)
            self.log(f"Zettel holen: Exit-Code {code}, {grund}")
            self.vorfaelle.append(f"Zettel holen Exit-Code {code}: {grund[:80].rstrip()}")
        beginn = time.monotonic()
        code, text = self.kurz_ausfuehren("zettelkasten", [py, "einlesen.py"], self.zettelkasten, 30)
        if code == 0:
            self.log(f"Zettel einlesen: {self.letzte_zeile(re.sub(r'(?m)^Nach Bereich.*$', '', text))}, "
                     f"{time.monotonic() - beginn:.0f} s")
        else:
            grund = self.letzte_zeile(text)
            self.log(f"Zettel einlesen: Exit-Code {code}, {grund}")
            self.vorfaelle.append(f"Zettel einlesen Exit-Code {code}: {grund[:80].rstrip()}")

    def zettel_schreiben(self):
        """Am Ende eines Laufs: fertige Einheiten der Zettelkasten-Konten in den Vault schreiben.

        schreiben.py legt nur neue Notizen an und rührt vorhandene nicht an. Mit --nur-zettelkasten bleiben
        Twitter, Karten und andere Mastodon-Konten außen vor. Abschalten mit [zettelkasten] schreiben = false."""
        if not self.konf["zettelkasten"].get("schreiben", False):
            return
        self.zustand(aufgabe="zettel schreiben", seit=datetime.now().isoformat(timespec="seconds"), block_bis="")
        code, text = self.kurz_ausfuehren("zettelkasten", [self.python(self.zettelkasten), "schreiben.py",
                                                            "--nur-zettelkasten"], self.zettelkasten, 30)
        geschrieben = re.search(r"(\d+) Notizen nach", text)
        if code == 0:
            self.zettel["geschrieben"] = int(geschrieben.group(1)) if geschrieben else 0
            self.log(f"Zettel schreiben: {self.zettel['geschrieben']} neue Notizen im Vault")
        else:
            grund = self.letzte_zeile(text)
            self.log(f"Zettel schreiben: Exit-Code {code}, {grund}")
            self.vorfaelle.append(f"Zettel schreiben Exit-Code {code}: {grund[:80].rstrip()}")

    def bestandsbericht(self):
        """Zu Beginn eines Laufs den Befehl aus [bericht] befehl ausführen, etwa ablage_bericht (Repo werkzeuge).

        Der Befehl steht in der Regel in config.lokal.toml, weil er Pfade enthält, die nicht ins Repo gehören.
        Ein Fehler hier hält den Lauf nicht auf."""
        befehl = self.konf.get("bericht", {}).get("befehl")
        if not befehl:
            return
        try:
            ergebnis = subprocess.run(befehl, capture_output=True, text=True, timeout=1800)
        except (OSError, subprocess.TimeoutExpired) as fehler:
            self.log(f"  Bestandsbericht fehlgeschlagen: {fehler}")
            return
        zeilen = (ergebnis.stdout + ergebnis.stderr).strip().splitlines() or [f"Exit-Code {ergebnis.returncode}"]
        for zeile in zeilen:
            self.log(f"  Bestandsbericht: {zeile}")

    def platz(self):
        """Freier Platz auf Daten- und Archivplatte, als kurze Zeile."""
        teile = []
        for name, pfad in (("Daten", self.daten), ("Archiv", self.archiv_platte)):
            if name == "Archiv" and not os.path.ismount(pfad):
                teile.append("Archiv nicht eingehängt")
                continue
            try:
                frei = shutil.disk_usage(pfad).free / 1e9
            except OSError:
                continue
            teile.append(f"{name} {frei:,.0f} GB frei".replace(",", "."))
        return ", ".join(teile)

    def tagesbericht(self, beginn, grund, vorher, nachher):
        """Kurzer Bericht über den Lauf als Direktnachricht, über nachricht.py des Lesesaals.

        Die Vorfälle stehen am Ende und werden gekürzt, damit der Bericht in eine Nachricht passt
        (nachricht.py schneidet nach 490 Zeichen ab). Abschalten mit [nachricht] aktiv = false.
        Ein Fehler beim Senden hält nichts auf."""
        if not self.konf.get("nachricht", {}).get("aktiv", True):
            return
        zeilen = [f"Dirigent {zeitraum(beginn, datetime.now())}, {grund}"]
        je = {}
        for name, sek in self.bloecke:
            anzahl, summe = je.get(name, (0, 0))
            je[name] = (anzahl + 1, summe + sek)
        if je:
            zeilen.append("Blöcke: " + ", ".join(
                f"{name} {summe / 60:.0f} min in {anzahl} Blöcken" if anzahl > 1 else f"{name} {summe / 60:.0f} min"
                for name, (anzahl, summe) in je.items()))
        if self.zettel:
            zeilen.append("Zettel: " + ", ".join(f"{self.zettel[k]} {k}" for k in ("geholt", "geschrieben")
                                                 if k in self.zettel))
        zeilen.append("Offen:")
        for name in vorher:
            a, b = vorher[name], nachher.get(name)
            if a == 0 and b == 0:
                continue
            zeile = f"- {name} {'?' if a is None else a} → {'?' if b is None else b}"
            if name == "aufarbeitung":
                teile = [(ARTEN[k], self.zaehlen(k)[0]) for k in ARTEN]
                teile = [f"{art}: {offen:,}".replace(",", ".") for art, offen in teile if offen]
                if teile:
                    zeile += " (" + ", ".join(teile) + ")"
            zeilen.append(zeile)
        if zeilen[-1] == "Offen:":
            zeilen[-1] = "Offen: nichts"
        vorrat = re.search(r"Vorrat: (\d+) Folgen", self.lesesaal_stand())
        if vorrat:
            zeilen.append(f"Vorrat ohne Netz: {vorrat.group(1)} Folgen")
        zeilen.append(self.platz())
        sicherung = self.sicherung()
        if sicherung:
            zeilen.append(sicherung)
        zeilen += self.vorfall_zeilen(BERICHT_ZEICHEN - len("\n".join(zeilen)) - 1)
        self.bericht_senden("\n".join(zeilen), f"dirigent-{beginn:%Y%m%d%H%M}")

    def bericht_senden(self, text, kennung):
        """Direktnachricht über nachricht.py. Ist Mastodon nicht erreichbar, bleibt der Bericht für nachholen vorgemerkt.

        nachricht.py wiederholt selbst mit Pausen von zusammen knapp 4 min, dazu kommen die Zeitgrenzen der Anfragen."""
        try:
            erg = subprocess.run([self.python(self.lesesaal), "nachricht.py", "--kennung", kennung],
                                 cwd=self.lesesaal, input=text, capture_output=True, text=True, timeout=600)
            meldung = (erg.stdout + erg.stderr).strip().splitlines()
            self.log(f"  Bericht: {meldung[-1] if meldung else f'Exit-Code {erg.returncode}'}")
            if erg.returncode == KEIN_NETZ:
                self.berichte_offen.append((text, kennung))
        except subprocess.TimeoutExpired:
            self.log("  Bericht nicht gesendet, wird nachgeholt")
            self.berichte_offen.append((text, kennung))
        except OSError as fehler:
            self.log(f"  Bericht fehlgeschlagen: {fehler}")

    def vorfall_zeilen(self, platz):
        """Vorfälle als Zeilen, so viele, wie in platz Zeichen passen; der Rest als „und N weitere“."""
        if not self.vorfaelle:
            return ["Keine Vorfälle."]
        zeilen = ["Vorfälle:"]
        for nr, vorfall in enumerate(self.vorfaelle):
            rest = len(self.vorfaelle) - nr - 1
            reserve = len(f"\n- und {rest} weitere, siehe Protokoll") if rest else 0
            zeile = f"- {vorfall}"
            if len("\n".join(zeilen + [zeile])) + reserve > platz:
                zeilen.append(f"- und {len(self.vorfaelle) - nr} weitere, siehe Protokoll")
                break
            zeilen.append(zeile)
        return zeilen

    def profil_felder(self, zaehlung, beginn, ende):
        """Zeilen „Name|Wert“ für profil.py: je Aufgabe aus [profil] felder ein Balken, dazu der letzte Lauf.

        Der Anteil ist erledigt durch gesamt, „offen“ der Rest. Fehlt eine der beiden Zahlen, gilt
        [profil] gesamt oder der höchste je gesehene offene Stand."""
        einst = self.konf.get("profil", {})
        gesamt_vorgabe = einst.get("gesamt", {})
        hoechst = self.zustand_lesen().get("hoechst", {})
        zeilen = []
        for name in einst.get("felder", list(FELDNAMEN))[:3]:
            offen, erledigt, gesamt = zaehlung[name] if name in zaehlung else self.zaehlen(name)
            if offen is None:
                continue
            hoechst[name] = max(hoechst.get(name, 0), offen)
            if erledigt is not None and gesamt:
                offen = gesamt - erledigt
            else:
                gesamt = gesamt_vorgabe.get(name) or hoechst[name]
            anteil = min(1.0, max(0.0, (gesamt - offen) / gesamt)) if gesamt else 1.0
            voll = round(anteil * 10)
            zeilen.append(f"{FELDNAMEN.get(name, name.capitalize())}|{'█' * voll}{'▒' * (10 - voll)} {anteil * 100:.0f} % · "
                          f"{offen:,} offen".replace(",", "."))
        self.zustand(hoechst=hoechst)
        zeilen.append(f"Letzter Lauf|{zeitraum(beginn, ende)}")
        return zeilen

    def profil_aktualisieren(self, zaehlung, beginn, ende, probe=False):
        """Fortschritt in die Profilfelder von @lesesaal, über profil.py des Lesesaals.

        Abschalten mit [profil] aktiv = false. Ein Fehler hält nichts auf."""
        if not self.konf.get("profil", {}).get("aktiv", True):
            return
        zeilen = self.profil_felder(zaehlung, beginn, ende)
        # Alle Felder, die der Dirigent schreiben kann oder früher geschrieben hat, nimmt profil.py erst heraus
        # und hängt die jetzigen dann in der Reihenfolge von [profil] felder an. So bleiben keine alten
        # stehen, und „Letzter Lauf“ steht immer am Ende. Eigene Felder mit anderen Namen bleiben vorn.
        moeglich = {FELDNAMEN.get(n, n.capitalize()) for n in [*self.konf["aufgaben"]["reihe"], *ARTEN, *FELDNAMEN]}
        moeglich.add("Letzter Lauf")
        entfernen = [a for name in sorted(moeglich) for a in ("--entfernen", name)]
        text = "\n".join(zeilen)
        try:
            erg = subprocess.run([self.python(self.lesesaal), "profil.py", *(["--probe"] if probe else []), *entfernen],
                                 cwd=self.lesesaal, input=text, capture_output=True, text=True, timeout=120)
            meldung = (erg.stdout + erg.stderr).strip().splitlines()
            if probe:
                print("\n".join(meldung))
            self.log(f"  Profil: {meldung[-1] if meldung else f'Exit-Code {erg.returncode}'}")
        except (OSError, subprocess.TimeoutExpired) as fehler:
            self.log(f"  Profil fehlgeschlagen: {fehler}")

    def sicherung(self):
        """Letzte Sicherung laut Protokoll von daten-sichern ([sicherung] protokoll) als kurze Zeile.

        Erfolg ist eine Zeile „… restic: … snapshot … saved“, Fehler eine Zeile mit FEHLER. Steht nach der
        letzten erfolgreichen Sicherung ein Fehler oder ist sie älter als [sicherung] hoechstens_stunden
        (Vorgabe 26), beginnt die Zeile mit „Achtung“. Abschalten mit [sicherung] aktiv = false."""
        einst = self.konf.get("sicherung", {})
        if not einst.get("aktiv", True):
            return None
        pfad = Path(os.path.expanduser(einst.get("protokoll", "~/.local/state/daten-sichern/protokoll.log")))
        try:
            zeilen = pfad.read_text(encoding="utf-8").splitlines()
        except OSError:
            return "Achtung: kein Protokoll der Sicherung"
        erfolg, fehler = None, None
        for zeile in zeilen:
            zeit = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) (.*)", zeile)
            if not zeit:
                continue
            if re.search(r"restic: .*snapshot \w+ saved", zeit.group(2)):
                erfolg, fehler = datetime.fromisoformat(zeit.group(1)), None
            elif "FEHLER" in zeit.group(2):
                fehler = (datetime.fromisoformat(zeit.group(1)), zeit.group(2).replace("FEHLER:", "").strip())
        if fehler:
            return f"Achtung: Sicherung {fehler[0]:%d.%m. %H:%M} fehlgeschlagen ({fehler[1][:40]})"
        if not erfolg:
            return "Achtung: noch keine Sicherung im Protokoll"
        if datetime.now() - erfolg > timedelta(hours=float(einst.get("hoechstens_stunden", 26))):
            return f"Achtung: letzte Sicherung {erfolg:%d.%m. %H:%M}"
        return f"Sicherung {erfolg:%d.%m. %H:%M}"

    def zustand_lesen(self):
        return json.loads(self.zustand_pfad.read_text(encoding="utf-8")) if self.zustand_pfad.exists() else {}

    def abschnitt_beginnen(self):
        """Ab hier zählen Blöcke, Vorfälle und Zettel für den nächsten Bericht neu."""
        self.bloecke, self.vorfaelle, self.zettel = [], [], {}
        if not os.path.ismount(self.archiv_platte):
            self.log(f"  Achtung: Archivplatte {self.archiv_platte} nicht eingehängt, Kursaufnahmen werden ausgelassen")
            self.vorfaelle.append("Archivplatte nicht eingehängt")
        return datetime.now()

    def neues_holen(self, bestandsbericht):
        """Bestandsbericht (nur zu Beginn und zum Tagesbeginn) und neue Zettel."""
        if bestandsbericht:
            self.bestandsbericht()
        self.zettel_holen()

    def neues_einlaufen(self, ende, lesesaal, lesesaal_zuerst=False):
        """Kursaufnahmen einsortieren und benennen, Finanzpresse, neue Transkripte, Lesesaal-Tagesbetrieb.

        Beim Start von Hand kommen die Transkripte vor dem Tagesbetrieb, damit die Abschrift am Tag nach
        dem Kurs vorliegt. Zum Tagesbeginn kommt der Tagesbetrieb zuerst, damit die Lesezeit am Morgen
        nicht hinter einer langen Transkription wartet (noScribe braucht etwa 16 min je Stunde Aufnahme)."""
        self.einsortieren()
        self.benennen()
        self.vortraege_pflegen()
        self.finanzpresse(self.grenze(ende))
        mit_lesesaal = lesesaal and not self.gestoppt() and datetime.now() < ende
        if mit_lesesaal and lesesaal_zuerst:
            self.lesesaal_tagesbetrieb(ende)
        self.neue_transkripte(self.grenze(ende))
        if mit_lesesaal and not lesesaal_zuerst and not self.gestoppt() and datetime.now() < ende:
            self.lesesaal_tagesbetrieb(ende)

    def vortraege_pflegen(self):
        """Verzeichnis von media.ccc.de auffrischen und Michaels Auswahl aus der Fundliste übernehmen.
        Braucht keine Grafikkarte; ein Fehler hält den Lauf nicht auf."""
        if "sichtung" not in self.konf["aufgaben"]["reihe"] or not (self.lesesaal / "vortraege.py").exists():
            return
        text = self.ausgabe([self.python(self.lesesaal), "vortraege.py", "pflegen"], self.lesesaal)
        zeilen = [z for z in text.splitlines() if "Fundliste:" in z or "nicht abrufbar" in z or "neue Vorträge" in z]
        for z in zeilen:
            self.log(f"  Vorträge: {z[9:].strip() if z[:2].isdigit() else z.strip()}")

    def runde(self, reihe, ende, block, mindestens):
        """Einmal durch die Reihe. Gibt (gearbeitet, lange, gesperrt, zu_knapp) zurück."""
        gearbeitet, lange, gesperrt, zu_knapp = False, False, False, False
        for name in reihe:
            grenze = self.grenze(ende)
            if self.gestoppt() or datetime.now() >= grenze:
                break
            self.finanzpresse(grenze)
            if self.gestoppt() or datetime.now() >= grenze:
                break
            if name == "kursaufnahmen" and not os.path.ismount(self.archiv_platte):
                # sonst zählte die sofort endende Aufgabe als Arbeit, und statt „Alle Bestände erledigt“
                # käme „Zwei Runden ohne Fortschritt“
                self.log(f"{name}: Archivplatte nicht eingehängt, ausgelassen")
                continue
            offen = self.offen(name)
            if offen == 0:
                self.log(f"{name}: nichts offen")
                continue
            rest = (grenze - datetime.now()).total_seconds() / 60
            if rest < float(mindestens.get(name, 0)):
                self.log(f"{name}: {offen} offen, aber bis {grenze:%H:%M} nur noch {rest:.0f} min, "
                         f"zu knapp (mindestens {mindestens[name]} min)")
                zu_knapp = True
                continue
            gearbeitet = True
            if self.fuehre(name, min(datetime.now() + block, grenze)) > 120:
                lange = True
            gesperrt = gesperrt or self.block_gesperrt
        return gearbeitet, lange, gesperrt, zu_knapp

    def leerlauf(self, ende):
        """Warten bis zum nächsten Blick nach neuer Arbeit, zum nächsten Termin oder bis zum Stoppsignal."""
        bis = min([datetime.now() + self.leerlauf_dauer, ende, *self.termine.values()])
        self.zustand(aufgabe="leerlauf", seit=datetime.now().isoformat(timespec="seconds"),
                     block_bis=bis.isoformat(timespec="minutes"))
        ohne_netz = not self.netz_da()
        self.log(f"Leerlauf bis {bis:%H:%M}" + (", kein Netz" if ohne_netz else ""))
        pruefen = datetime.now() + NETZ_PRUEFEN
        while datetime.now() < bis and not self.gestoppt():
            time.sleep(10)
            if ohne_netz and datetime.now() >= pruefen:
                if self.netz_da():
                    self.log("Netz wieder da, Leerlauf beendet")
                    return
                pruefen = datetime.now() + NETZ_PRUEFEN

    def berichten(self, abschnitt, vorher, reihe, grund):
        """Zettel schreiben, Bericht und Profil über die Zeit seit abschnitt."""
        self.zettel_schreiben()
        zaehlung = {name: self.zaehlen(name) for name in reihe}
        self.tagesbericht(abschnitt, grund, vorher, {name: z[0] for name, z in zaehlung.items()})
        self.profil_aktualisieren(zaehlung, abschnitt, datetime.now())

    def lauf(self, bis, ohne_lesesaal):
        """Ein Lauf bis bis, ohne bis im Dauerbetrieb bis zum Stoppsignal.

        Im Dauerbetrieb führt ein Leerlauf statt zum Ende, wenn nichts offen ist, keine Aufgabe vorankommt
        oder die Sperre belegt ist. Danach wird neu nach Arbeit geschaut."""
        beginn = datetime.now()
        dauer = bis is None
        ende = ENDLOS if dauer else bis
        self.stoppdatei.unlink(missing_ok=True)
        self.zustand(pid=os.getpid(), beginn=beginn.isoformat(timespec="seconds"),
                     bis="" if dauer else bis.isoformat(timespec="minutes"), aufgabe="", seit="", block_bis="")
        if dauer:
            self.termine = {"tagesbeginn": naechste(self.tagesbeginn_um), "bericht": naechste(self.bericht_um)}
            self.log(f"===== Dirigent im Dauerbetrieb bis zum Stoppsignal, Tagesbeginn {self.tagesbeginn_um}, "
                     f"Bericht {self.bericht_um}, Leerlauf {self.leerlauf_dauer.total_seconds() / 60:.0f} min")
        else:
            self.termine = {}
            self.log(f"===== Dirigent, bis {bis:%d.%m. %H:%M}")
        reihe = self.konf["aufgaben"]["reihe"]
        abschnitt = self.abschnitt_beginnen()
        self.neues_holen(bestandsbericht=True)
        vorher = {name: self.offen(name) for name in reihe}
        self.neues_einlaufen(ende, lesesaal=not ohne_lesesaal)
        block = timedelta(minutes=int(self.konf["zeit"].get("block_minuten", 90)))
        mindestens = self.konf["zeit"].get("mindestens_minuten", {})
        ohne_fortschritt, gesperrt, abbruch, nach_leerlauf = 0, 0, "", False
        while not self.gestoppt() and datetime.now() < ende:
            if self.termine and datetime.now() >= self.termine["bericht"]:
                self.termine["bericht"] = naechste(self.bericht_um)
                self.log("Bericht des Tages")
                self.berichten(abschnitt, vorher, reihe, "läuft weiter")
                abschnitt = self.abschnitt_beginnen()
                vorher = {name: self.offen(name) for name in reihe}
                continue
            if self.termine and datetime.now() >= self.termine["tagesbeginn"]:
                self.termine["tagesbeginn"] = naechste(self.tagesbeginn_um)
                self.log("Tagesbeginn")
                self.neues_holen(bestandsbericht=True)
                self.neues_einlaufen(ende, lesesaal=True, lesesaal_zuerst=True)
                ohne_fortschritt, gesperrt, nach_leerlauf = 0, 0, False
                continue
            self.nachholen(ende)
            if nach_leerlauf:
                nach_leerlauf = False
                self.log("Nach neuer Arbeit schauen")
                self.neues_holen(bestandsbericht=False)
                self.neues_einlaufen(ende, lesesaal=False)
                continue
            gearbeitet, lange, runde_gesperrt, zu_knapp = self.runde(reihe, ende, block, mindestens)
            if self.gestoppt() or datetime.now() >= ende or self.termin_faellig():
                continue
            if not gearbeitet:
                if zu_knapp and not dauer:
                    self.log(f"Restzeit bis {bis:%H:%M} zu kurz für einen weiteren Block. Ende.")
                    abbruch = "Restzeit zu kurz"
                    break
                if zu_knapp:
                    self.log("Restzeit bis zum nächsten Termin zu kurz für einen weiteren Block.")
                else:
                    self.log("Alle Bestände erledigt.")
                    if not dauer:
                        break
            elif runde_gesperrt and not lange:
                # Die Sperre hat gearbeitet verhindert, das ist kein fehlender Fortschritt der Aufgaben
                gesperrt += 1
                if gesperrt < 2:
                    continue
                self.log(f"Sperre des Lesesaals zwei Blöcke lang belegt von {self.sperre_halter()}."
                         + ("" if dauer else " Ende."))
                if not dauer:
                    self.vorfaelle.append("Lauf beendet: Sperre des Lesesaals zwei Blöcke lang belegt")
                    abbruch = "Sperre belegt"
                    break
                self.vorfaelle.append(f"Sperre des Lesesaals zwei Blöcke lang belegt, Leerlauf ({datetime.now():%H:%M})")
            else:
                gesperrt = 0
                ohne_fortschritt = 0 if lange else ohne_fortschritt + 1
                if ohne_fortschritt < 2:
                    continue
                self.log("Zwei Runden ohne Fortschritt: Läuft etwas anderes auf den Grafikkarten?"
                         + ("" if dauer else " Ende."))
                if not dauer:
                    break
                self.vorfaelle.append(f"zwei Runden ohne Fortschritt, Leerlauf ({datetime.now():%H:%M})")
            self.leerlauf(ende)
            ohne_fortschritt, gesperrt, nach_leerlauf = 0, 0, True
        grund = "Stoppsignal" if self.gestoppt() else (
            "Uhrzeit erreicht" if datetime.now() >= ende else (abbruch or "fertig"))
        herunterfahren = self.herunterfahren_gewuenscht()
        self.log(f"===== Ende ({grund})")
        self.berichten(abschnitt, vorher, reihe, grund)
        self.zustand(aufgabe="", seit="", block_bis="", ende=datetime.now().isoformat(timespec="seconds"))
        self.stoppdatei.unlink(missing_ok=True)
        if herunterfahren:
            self.log(f"Herunterfahren: {' '.join(self.herunterfahren_befehl)}")
            try:
                erg = subprocess.run(self.herunterfahren_befehl, capture_output=True, text=True, timeout=120)
                meldung = (erg.stdout + erg.stderr).strip()
                if erg.returncode or meldung:
                    self.log(f"  Herunterfahren: Exit-Code {erg.returncode} {meldung[:200]}")
            except (OSError, subprocess.TimeoutExpired) as fehler:
                self.log(f"  Herunterfahren fehlgeschlagen: {fehler}")


def sperre_halten(dirigent):
    sperre = open(dirigent.daten / "dirigent.lock", "w")  # noqa: SIM115
    try:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return None
    return sperre


def laeuft(dirigent):
    sperre = sperre_halten(dirigent)
    if sperre is None:
        return True
    sperre.close()
    return False


def uhrzeit(text):
    """Ende eines Laufs: Datum mit Uhrzeit (2026-12-14T06:00) oder HH:MM, dann das nächste Mal, dass es so spät ist."""
    return datetime.fromisoformat(text) if "T" in text else naechste(text)


def kurz(iso):
    """Zeitpunkt aus zustand.json kurz: heute nur die Uhrzeit, sonst mit Datum."""
    try:
        zeit = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return "?"
    return f"{zeit:%H:%M}" if zeit.date() == datetime.now().date() else f"{zeit:%d.%m. %H:%M}"


def befehl_start(dirigent, args):
    if laeuft(dirigent):
        print("Der Dirigent läuft schon. Stand: dirigent stand")
        return
    befehl = [sys.executable, str(Path(__file__).resolve()), "lauf"]
    if args.bis:
        bis = uhrzeit(args.bis)
        if bis <= datetime.now():
            print(f"{bis:%d.%m. %H:%M} ist schon vorbei.")
            return
        befehl += ["--bis", bis.isoformat(timespec="minutes")]
        dauer = f"bis {kurz(bis.isoformat())}"
    else:
        dauer = "im Dauerbetrieb bis zum Stoppsignal"
    if args.ohne_lesesaal:
        befehl.append("--ohne-lesesaal")
    with open(dirigent.log_pfad, "a", encoding="utf-8") as log:
        subprocess.Popen(befehl, cwd=PROJEKT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         start_new_session=True, env=dict(os.environ, PYTHONUNBUFFERED="1"))
    print(f"Dirigent gestartet, {dauer}. Stand: dirigent stand, Log: dirigent log, Anhalten: dirigent stopp")
    if not os.path.ismount(dirigent.archiv_platte):
        print(f"Achtung: Archivplatte {dirigent.archiv_platte} nicht eingehängt, Kursaufnahmen werden ausgelassen.\n"
              f"Gehäuse aus- und wieder einschalten, dann: sudo mount {dirigent.archiv_platte}")


def befehl_lauf(dirigent, args):
    sperre = sperre_halten(dirigent)
    if sperre is None:
        raise SystemExit("Der Dirigent läuft schon.")
    dirigent.lauf(uhrzeit(args.bis) if args.bis else None, args.ohne_lesesaal)


def befehl_stand(dirigent, _args):
    z = json.loads(dirigent.zustand_pfad.read_text(encoding="utf-8")) if dirigent.zustand_pfad.exists() else {}
    if laeuft(dirigent):
        jetzt = z.get("aufgabe") or "zwischen zwei Aufgaben"
        seit = f" seit {kurz(z['seit'])}" if z.get("seit") else ""
        block = f", Block bis {kurz(z['block_bis'])}" if z.get("block_bis") else ""
        if jetzt == "leerlauf":
            jetzt, seit, block = f"Leerlauf bis {kurz(z.get('block_bis'))}", "", ""
        dauer = f"bis {kurz(z['bis'])}" if z.get("bis") else "im Dauerbetrieb"
        stopp = ""
        if dirigent.gestoppt():
            stopp = ", Stoppsignal gesetzt" + (", danach herunterfahren" if dirigent.herunterfahren_gewuenscht() else "")
        print(f"Läuft seit {kurz(z.get('beginn'))}, {dauer}. Gerade: {jetzt}{seit}{block}{stopp}")
    else:
        print("Läuft nicht." + (f" Letztes Ende: {z['ende'][:16].replace('T', ' ')}" if z.get("ende") else ""))
    print("\nOffen:")
    for name in dirigent.konf["aufgaben"]["reihe"]:
        offen = dirigent.offen(name)
        print(f"  {name:<14} {'?' if offen is None else offen}")
        if name == "kursaufnahmen":
            auf = dirigent.aufnahmen()
            if os.path.ismount(dirigent.archiv_platte):
                print(f"    davon ohne Transkript {sum(dirigent.braucht_transkript(x) for x in auf)}, "
                      f"noch nicht verkleinert {sum(not dirigent.klein(x).exists() for x in auf)}, Archivplatte bereit")
            else:
                print("    Archivplatte nicht eingehängt: ohne sie ist nicht zu erkennen, was schon archiviert ist")
    if dirigent.log_pfad.exists():
        print("\nLetzte Zeilen:")
        for zeile in dirigent.log_pfad.read_text(encoding="utf-8").splitlines()[-6:]:
            print(f"  {zeile}")


def befehl_stopp(dirigent, args):
    """Stoppsignal setzen. Mit --herunterfahren schaltet der Dirigent den Rechner nach seinem Ende aus,
    läuft er nicht, sofort. Ein späteres stopp ohne --herunterfahren nimmt das zurück."""
    if not laeuft(dirigent):
        if args.herunterfahren:
            print(f"Der Dirigent läuft nicht. Herunterfahren: {' '.join(dirigent.herunterfahren_befehl)}")
            subprocess.run(dirigent.herunterfahren_befehl)
        else:
            print("Der Dirigent läuft nicht.")
        return
    dirigent.stoppdatei.write_text("herunterfahren\n" if args.herunterfahren else "", encoding="utf-8")
    z = json.loads(dirigent.zustand_pfad.read_text(encoding="utf-8")) if dirigent.zustand_pfad.exists() else {}
    aufgabe = z.get("aufgabe", "")
    if aufgabe in ("transkription", "kursaufnahmen"):
        print("Eine laufende Transkription oder Kopie lässt sich nicht unterbrechen, sie wird fertig.")
    if aufgabe in ("lesesaal", "aufarbeitung", "finanzpresse", "sichtung"):
        (Path(dirigent.konf["lesesaal"]["daten"]) / "stopp").touch()
    elif aufgabe in ("abschrift", "anreicherung"):
        (Path(dirigent.konf["zettelkasten"]["daten"]) / "stopp").touch()
    if aufgabe == "leerlauf":
        print("Stoppsignal gesetzt. Der Dirigent ist im Leerlauf und endet in wenigen Sekunden"
              + (", danach fährt er den Rechner herunter." if args.herunterfahren else "."))
    else:
        print(f"Stoppsignal gesetzt. {aufgabe or 'Der laufende Schritt'} wird noch fertig, dann endet der Dirigent"
              + (" und fährt den Rechner herunter." if args.herunterfahren else "."))


def befehl_umbenennen(dirigent, args):
    if laeuft(dirigent):
        raise SystemExit("Der Dirigent läuft gerade. Erst nach seinem Ende umbenennen.")
    dirigent.umbenennen_bestand(args.ausfuehren)


def befehl_profil(dirigent, args):
    """Profilfelder jetzt schreiben, mit dem letzten Lauf aus zustand.json. Läuft der Dirigent gerade,
    ist das Ende in zustand.json noch das des vorigen Laufs; dann gilt als Ende jetzt."""
    z = dirigent.zustand_lesen()
    try:
        beginn, ende = datetime.fromisoformat(z["beginn"]), datetime.fromisoformat(z["ende"])
    except (KeyError, ValueError):
        beginn = ende = datetime.now()
    if ende < beginn or laeuft(dirigent):
        ende = datetime.now()
    zaehlung = {name: dirigent.zaehlen(name) for name in dirigent.konf["aufgaben"]["reihe"]}
    dirigent.profil_aktualisieren(zaehlung, beginn, ende, probe=args.probe)


def befehl_log(dirigent, _args):
    dirigent.log_pfad.touch()
    os.execvp("tail", ["tail", "-n", "30", "-f", str(dirigent.log_pfad)])


def main():
    parser = argparse.ArgumentParser(description="Lange Arbeiten auf medienlabor nacheinander laufen lassen")
    unter = parser.add_subparsers(dest="befehl")
    start = unter.add_parser("start", help="im Hintergrund starten")
    lauf = unter.add_parser("lauf", help="im Vordergrund laufen (so startet ihn start)")
    for p in (start, lauf):
        p.add_argument("--bis", metavar="HH:MM", help="ab dieser Uhrzeit nichts Neues mehr beginnen; "
                       "ohne --bis Dauerbetrieb bis zum Stoppsignal")
        p.add_argument("--ohne-lesesaal", action="store_true", help="den Lesesaal-Tagesbetrieb auslassen")
    unter.add_parser("stand", help="zeigen, was läuft und was offen ist")
    stopp = unter.add_parser("stopp", help="nach dem laufenden Schritt anhalten")
    stopp.add_argument("--herunterfahren", action="store_true", help="danach den Rechner ausschalten")
    unter.add_parser("log", help="das Log fortlaufend anzeigen")
    umb = unter.add_parser("umbenennen", help="archivierte Kursaufnahmen nach dem Kursplan benennen")
    umb.add_argument("--ausfuehren", action="store_true", help="wirklich umbenennen, sonst nur anzeigen")
    prof = unter.add_parser("profil", help="Fortschritt jetzt in die Profilfelder von @lesesaal schreiben")
    prof.add_argument("--probe", action="store_true", help="nur zeigen, nichts ändern")
    args = parser.parse_args()
    dirigent = Dirigent(lade_konfiguration())
    {"start": befehl_start, "lauf": befehl_lauf, "stand": befehl_stand, "stopp": befehl_stopp,
     "log": befehl_log, "umbenennen": befehl_umbenennen, "profil": befehl_profil, None: befehl_stand}[args.befehl](dirigent, args)


if __name__ == "__main__":
    main()

# YourLoops (DBLG1) für Home Assistant

Holt die Daten eines **DBLG1-Systems (Diabeloop)** aus **YourLoops** nach Home Assistant – über ein eigenes
**Hilfsperson-Konto** und dieselbe Schnittstelle, die auch die Web-App `app.your-loops.com` nutzt. Alle 5 Minuten
kommen Glukose, Insulin, Kohlenhydrate, Basal, Alarme, Wechsel und Modi, dazu Statistik und die Tageswerte seit
Datenbeginn als Langzeitstatistik. Optional trägt die Integration Insulin, KH und Wechsel als Behandlungen in
**Nightscout** ein.

> **Nur zur Anzeige und Auswertung.** Das ist keine Medizinprodukt-Software, nicht von Diabeloop und ohne
> Gewähr. Therapieentscheidungen trifft weiter das DBLG1; YourLoops ist laut Diabeloop nicht für sofortige
> Entscheidungen gedacht. Die Schnittstelle ist inoffiziell und kann sich jederzeit ändern.

*English: Brings the data of a DBLG1 system (Diabeloop) from YourLoops into Home Assistant via a caregiver account
and the same (unofficial) interface the YourLoops web app uses: glucose, insulin, carbs, basal, alarms, changes and
modes every 5 minutes, statistics for today/7/14 days and daily long-term statistics. Optionally uploads treatments
to Nightscout. For display and analysis only – not a medical device. German user interface.*

## Funktionen

- **Gerät „YourLoops (DBLG1)“** mit rund 100 Entitäten (Präfix `sensor.yourloops_`, `binary_sensor.yourloops_`,
  `number.yourloops_`):
  - **Aktuell:** Glukose (mit Trend, Pfeil und Änderung; nach 30 Minuten ohne neue Werte „nicht verfügbar“),
    Insulin aktiv (DBLG1, beim letzten Bolus), Basalrate, Loop aktiv, letzter Bolus, letzte KH, letzte Mahlzeit,
    letzte Extra-KH, letzter Alarm, letzte Daten.
  - **Heute** (ab 0 Uhr): Insulin, Bolus (automatisch/Mahlzeit/von Hand), Basal, KH, Extra-KH, Alarme.
  - **Statistik heute, 7 und 14 Tage:** Zeit im Zielbereich (mit fünf Bereichen als Attribute), unter 70, über 180,
    Ø Glukose, Variationskoeffizient, Sensornutzung, Loop- und Basal-Anteil; für 7/14 Tage auch GMI, Insulin,
    KH und Alarme pro Tag (vollständige Tage bis gestern).
  - **Wechsel und Ereignisse:** Reservoir, Katheter, Sensorstart (mit Aufwärmen), Sport, BZ-Messung, Spülung;
    Zen-, Nacht-, Energiespar- und vertraulicher Modus, „gleich essen“.
  - **Geräte und Einstellungen:** Pumpe, CGM (mit Sensor- und Transmitter-Ende), DBLG1-Software, Sicherheitsbasal,
    alle Therapie-Parameter (`sensor.yourloops_einstellung_…`, entstehen automatisch) mit vorherigem Wert,
    Änderungsverlauf, HbA1c-Eintrag, Grenzen der Fernüberwachung.
  - **Status** (`sensor.yourloops_status`): Anmeldung, letzter Abruf, Nightscout, Tageswerte.
- **Geschätzter Reservoir-Füllstand:** YourLoops überträgt weder Füllstand noch Batterie der Pumpe. Die Integration
  rechnet ab dem Reservoirwechsel: eingetragener Wert von der Pumpe bzw. Füllmenge minus alles, was seitdem
  abgegeben wurde (Basal, Boli, Befüllen) – dazu „reicht bis“ als Prognose. Zwei Eingabefelder:
  `number.yourloops_reservoir_korrigieren` (zeigt die Schätzung; eintippen = Wert, den die Pumpe gerade zeigt) und
  `number.yourloops_reservoir_fuellmenge` (Füllmenge beim Wechsel, gilt auch für die nächsten Reservoirs).
- **Langzeitstatistik** `yourloops:<name>` mit einem Wert je Tag seit Datenbeginn (Zeit in Bereichen, Ø Glukose,
  SD, CV, Sensornutzung, Loop-Anteil, Insulin, Basal, Bolus, KH, Alarme …) – im Statistik-Diagramm mit Zeitraum
  Tag/Woche/Monat nutzbar.
- **Karte „peBs YourLoops Meldungen“** (`custom:pebs-yourloops-meldungen-karte`, wird mit der Integration geladen):
  alle Alarme und Warnungen im Klartext, Reservoir-, Katheter-, Sensor- und Transmitterwechsel, Notfall-KH, Modi und
  Einstellungsänderungen seit Datenbeginn als Liste mit Suche, Filter und Sortierung – dazu letzte Wechsel,
  Durchschnitte, Zusammenfassung und Diagramme für 30/90 Tage, Quartal oder alles. Am besten in einer Ansicht vom Typ
  „Panel“. YourLoops überträgt keine Hinweise wie „Mahlzeiten-Bolus empfohlen“, keinen Batteriestand und keine
  ignorierten KH-Empfehlungen.
- **Karte „peBs YourLoops Daten“** (`custom:pebs-yourloops-daten-karte`, wird mit der Integration geladen): die Werte
  der Integration als Bilder, Balken und Kacheln statt Tabellen. `bereich: jetzt` (Glukose, Loop, Reservoir, letzte
  Ereignisse), `heute`, `statistik` (heute/7/14 Tage) oder `technik` (Laufzeiten, Modi, Mahlzeitgrößen,
  Sicherheitsbasal, Änderungen). Antippen öffnet den Verlauf; `hilfe: false` blendet die Erklärung aus.
- **Nightscout (optional):** Boli („Correction Bolus“), Mahlzeiten („Meal Bolus“ mit KH), Extra-KH („Carb
  Correction“), Basal („Temp Basal“), Alarme („Note“), Sport, BZ-Messung, Reservoir-, Katheter- und Sensorwechsel.
  Doppelte werden vermieden. CGM-Werte werden nicht übertragen.

## Voraussetzungen

- Home Assistant 2025.10 oder neuer.
- Ein **Hilfsperson-Konto** in YourLoops, das der Patient aus seinem Konto eingeladen hat (Einladung annehmen).
  Pro Home Assistant genau ein Patient.
- Für Push-Nachrichten (E-Mail-Code bei der Anmeldung, Fehler) die Companion-App; sonst erscheinen die Meldungen
  unter Benachrichtigungen in Home Assistant.
- Optional Nightscout mit einem Zugangstoken der Rolle `careportal`.

## Installation

1. **Einstellungen → Marketplace → ⋮ → Benutzerdefinierte Repositories** und
   `https://github.com/bryce2071/peBs-yourloops-getter` als **Integration** hinzufügen.
2. „YourLoops (DBLG1)“ installieren und Home Assistant neu starten.
3. **Einstellungen → Geräte & Dienste → Integration hinzufügen → YourLoops (DBLG1)**:
   E-Mail und Passwort des Hilfsperson-Kontos eingeben. YourLoops schickt dann einen **Code per E-Mail** – auf der
   nächsten Seite eintragen. („Gerät merken“ wird angehakt; danach reicht der Zugangstoken.)
4. Unter **Konfigurieren** die Push-Ziele (z. B. `mobile_app_mein_handy`), die Seite, die beim Antippen aufgeht,
   und Nightscout (Adresse und Token) eintragen.

Der erste Abruf kommt 30 Sekunden nach dem Start; die Tageswerte seit Datenbeginn werden danach im Hintergrund
nachgeladen (je Woche ein Abruf, rund eine Minute für drei Monate).

## Anmeldung, E-Mail-Code und Sperrschutz

- Der Zugangstoken gilt 24 Stunden und wird per Refresh-Token erneuert. Eine eigene Anmeldung im Browser mit dem
  Hilfsperson-Konto stört die Integration nicht.
- Muss sich die Integration neu anmelden, verlangt YourLoops einen Code per E-Mail. Home Assistant schickt dann eine
  Push-Nachricht mit dem Feld **„Code eingeben“** – einfach den Code hineintippen. Ersatzweise unter
  **Werkzeuge → Aktionen** den Dienst `yourloops.code` mit `code: 123456` aufrufen. Der Code gilt etwa 10 Minuten,
  höchstens 3 Versuche; danach gibt es „Neuen Code anfordern“.
- Automatische Neuanmeldungen nur zwischen 7 und 22 Uhr (damit nachts keine Code-Mail kommt).
- **Sperrschutz:** YourLoops sperrt ein Konto nach 5 falschen Passwörtern. Lehnt YourLoops das Passwort ab, versucht
  es die Integration mit denselben Zugangsdaten **nicht noch einmal** – erst nach einem neuen Passwort in den
  Optionen oder dem Dienst `yourloops.anmelden`.

## Dienste

| Dienst | Wozu |
|---|---|
| `yourloops.abrufen` | Jetzt abrufen. `probelauf: true` zeigt nur, was ankäme; `rueckblick_neu: true` berechnet alle Tageswerte neu; `token_erneuern: true` testet die Erneuerung des Zugangs. |
| `yourloops.reservoir` | `fuellstand` (Wert von der Pumpe, IE) oder `fuellmenge` (beim Wechsel, IE) eintragen, optional `zeit` wie `2026-11-25 06:59`. |
| `yourloops.anmelden` | Neu anmelden (hebt eine Sperre auf, schickt ggf. eine Code-Mail). |
| `yourloops.code` | Code aus der E-Mail eingeben. |
| `yourloops.daten` | Gibt die gespeicherten Einträge (Glukose, Boli, Mahlzeiten, Extra-KH, Basal, Alarme, Wechsel …) als Antwort zurück, ohne neuen Abruf. `stunden` (Standard 30, Glukose reicht 50 Stunden zurück), `arten` z. B. `[cbg, bolus, mahlzeit]`. Nutzt z. B. [peBs Diabetes-Live-Auswertung](https://github.com/bryce2071/peBs-diabetes-live-auswertung). |
| `yourloops.meldungen` | Gibt alle gesammelten Meldungen und Wechsel seit Datenbeginn zurück (`tage: 90` begrenzt den Zeitraum); Grundlage der Karte. |

Alle Dienste liefern auf Wunsch eine Antwort mit dem Ergebnis.

## Reservoir abgleichen

Nach dem Befüllen einmal den Wert, den die Pumpe zeigt, in **„Reservoir-Füllstand korrigieren“** tippen (oder
`yourloops.reservoir` mit `fuellstand`). Daraus rechnet die Integration auch die Füllmenge beim Wechsel aus; sie gilt
als Vorgabe für die nächsten Reservoirs. Ohne Eingabe bleibt der Füllstand „unbekannt“, bis eine Füllmenge bekannt
ist.

## Daten und Datenschutz

- Alles bleibt in Home Assistant: Zugangsdaten in der Integration, Tokens und Zwischenstände in
  `<config>/yourloops/` (nur für Home Assistant lesbar). Kontakt nur zu YourLoops/Diabeloop und – wenn eingetragen –
  zu deinem Nightscout.
- Seriennummern und IMEI aus den Geräteinfos werden nicht übernommen (die Transmitter-ID schon, für die Anzeige).

## Umstieg von der Pyscript-Fassung

Wer die frühere Pyscript-Fassung (`pyscript/yourloops.py` mit MQTT-Gerät) nutzt:

1. Im Marketplace **Version 3.1.0** installieren (beim Herunterladen die Version wählen), neu starten und die
   Integration hinzufügen – im ersten Schritt **„Bisherige Einrichtung übernehmen“** wählen. Übernommen werden die
   Zugangsdaten aus `secrets.yaml`, die Anmeldung (Token) und die Vorgaben aus `pyscript/yourloops.py`
   (Push-Ziele, Dashboard, Nightscout). Dabei wird nichts an YourLoops geschickt.
2. `pyscript/yourloops.py` löschen. Solange sie läuft, wartet die Integration.
3. Die Integration entfernt dann das MQTT-Gerät „YourLoops (DBLG1)“ samt seinen gespeicherten MQTT-Nachrichten und
   legt dieselben Entitäten neu an – **gleiche Entitäts-IDs**, Verlauf und Statistik bleiben. Die Dateien in
   `<config>/yourloops/` werden weiter genutzt (keine doppelten Einträge in Nightscout).
4. Danach auf die aktuelle Version aktualisieren. Ab 3.1.1 ist die Ablösung des MQTT-Geräts nicht mehr eingebaut,
   weil sie nur einmal gebraucht wird.
5. Dashboards und Automationen, die `pyscript.yourloops_…` aufrufen, auf `yourloops.…` umstellen.

## Fehlerbehebung

- **Status `code_noetig`:** Code aus der E-Mail eingeben (Push oder `yourloops.code`).
- **Status `anmeldung_fehlgeschlagen`:** Passwort prüfen, in den Optionen neu eintragen oder `yourloops.anmelden`.
- **Status `kein_patient` / `kein_zugriff`:** Die Einladung des Patienten fehlt oder wurde zurückgezogen.
- **Nightscout „Token ohne Schreibrecht“:** Token mit der Rolle `careportal` anlegen.
- Ändert Diabeloop die Web-App (Anmeldung, Pfade), kann der Abruf scheitern – dann bitte ein Issue anlegen.

## Entfernen

Integration unter **Einstellungen → Geräte & Dienste** löschen. Die Langzeitstatistik `yourloops:…` bleibt, bis du
sie unter **Werkzeuge → Statistik** löschst; den Ordner `<config>/yourloops/` kannst du danach von Hand löschen.

## Lizenz

MIT – siehe [LICENSE](LICENSE).

## Haftungsausschluss

Privates Hobbyprojekt – kostenlos und ohne Gewähr. Die Nutzung erfolgt auf eigene Gefahr; prüfe Ergebnisse und
Einstellungen selbst, bevor du dich darauf verlässt.

*Private hobby project, provided free of charge and without any warranty – use at your own risk.*

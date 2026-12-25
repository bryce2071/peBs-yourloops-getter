"""Konstanten der Integration YourLoops (DBLG1)."""

from __future__ import annotations

DOMAIN = "yourloops"
NAME = "YourLoops (DBLG1)"
VERSION = "3.4.0"
REPO = "https://github.com/bryce2071/peBs-yourloops-getter"

# Werte aus der öffentlichen Konfiguration der Web-App (app.your-loops.com/config.*.js)
KONF = {
    "AUTH": "https://auth.diabeloop.com",
    "CLIENT_ID": "Z9WBuuWwNtlARfZDCGFbZLo5yiTJsIxB",
    "AUDIENCE": "https://api-ext.your-loops.com",
    "REDIRECT": "https://app.your-loops.com",
    "API": "https://api.your-loops.com",
    "UA": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
}

# Daten: <config>/yourloops/ – dieselben Dateien wie in der früheren Pyscript-Fassung
ORDNER = "yourloops"

# Gerät (wie das frühere MQTT-Gerät „YourLoops (DBLG1)“)
GERAET_ID = "yourloops_dblg1"
HERSTELLER = "Diabeloop"
MODELL = "DBLG1 (über YourLoops)"

# Anmeldung und Abruf (wie in der Pyscript-Fassung)
CODE_GUELTIG_MIN = 10
MAX_CODE_VERSUCHE = 3
ANMELDEN_AB_STUNDE = 7  # automatische neue Anmeldungen (E-Mail-Code) nur 7–22 Uhr
ANMELDEN_BIS_STUNDE = 22
FENSTER_STUNDEN = 3
ERSTER_ABRUF_STUNDEN = 48
MAX_RUECKBLICK_TAGE = 7
TAGE_FORMAT = 3  # hochzählen, wenn sich die Tagesrechnung ändert → alle Tageswerte werden neu berechnet
RUECKBLICK_TAGE = 400  # so weit zurück werden Tageswerte nachgeladen (höchstens bis Datenbeginn)
BLOCK_TAGE = 7  # Tage je Abruf beim Nachladen
MAX_BLOECKE = 20  # Abrufe je Lauf beim Nachladen (mit 2 s Pause)
START_VERZOEGERUNG_S = 30  # erster Abruf nach dem Start
GLUKOSE_GUELTIG_S = 1800  # Glukose ohne neue Werte nach 30 min „nicht verfügbar“
DATEN_MAX_STUNDEN = 168  # Dienst yourloops.daten: so weit zurück (der Speicher hält Glukose 50 h, Insulin bis 7 Tage)

# Einrichtung (data) und Optionen
CONF_EMAIL = "email"
CONF_PASSWORT = "passwort"
OPT_MELDEN = "benachrichtigen"  # Benachrichtigungsdienste (notify.<name>), z. B. die Companion-App
OPT_DASHBOARD = "dashboard"  # Seite, die beim Antippen einer Push-Nachricht aufgeht
OPT_NS_URL = "nightscout_url"
OPT_NS_TOKEN = "nightscout_token"
OPT_NS_AKTIV = "nightscout_aktiv"

STANDARD = {
    OPT_MELDEN: [],
    OPT_DASHBOARD: "",
    OPT_NS_URL: "",
    OPT_NS_TOKEN: "",
    OPT_NS_AKTIV: True,
}

# Signale an die Entitäten
SIGNAL_WERTE = f"{DOMAIN}_werte"
SIGNAL_PARAMETER = f"{DOMAIN}_parameter"

# Dienste (yourloops.<name>)
DIENSTE = ("abrufen", "reservoir", "anmelden", "code", "daten", "meldungen")

# Karte „peBs YourLoops Meldungen“ (custom:pebs-yourloops-meldungen-karte)
KARTE_URL = "/pebs_yourloops_dateien"
KARTE_DATEI = "meldungen-karte.js"
DATEN_KARTE_DATEI = "daten-karte.js"
KARTEN = (KARTE_DATEI, DATEN_KARTE_DATEI)

# Push-Aktionen (Companion-App)
AKTION_CODE = "YOURLOOPS_CODE"
AKTION_NEU = "YOURLOOPS_NEU"

# Frühere Pyscript-Fassung (pyscript/yourloops.py): solange sie läuft, wartet die Integration
PYSCRIPT_DIENST = ("pyscript", "yourloops_abrufen")
# Frühere MQTT-Entitäten der Pyscript-Fassung (unique_id yourloops_<schlüssel>, Gerät yourloops_dblg1)
MQTT_PRAEFIX = "yourloops_"

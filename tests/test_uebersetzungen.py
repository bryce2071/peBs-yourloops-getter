"""Passen Texte, Dienste, Dialoge, Versionen und Entitäten zusammen?"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

import yaml

from custom_components.yourloops import const
from custom_components.yourloops.beschreibung import PARAMETER, SENSOREN

WURZEL = Path(__file__).resolve().parents[1]
ORDNER = WURZEL / "custom_components" / "yourloops"
DE = json.loads((ORDNER / "translations" / "de.json").read_text(encoding="utf-8"))
EN = json.loads((ORDNER / "translations" / "en.json").read_text(encoding="utf-8"))
DIENSTE = yaml.safe_load((ORDNER / "services.yaml").read_text(encoding="utf-8"))
MANIFEST = json.loads((ORDNER / "manifest.json").read_text(encoding="utf-8"))
HACS = json.loads((WURZEL / "hacs.json").read_text(encoding="utf-8"))
QUELLTEXT = "\n".join(p.read_text(encoding="utf-8") for p in ORDNER.glob("*.py"))


def schluessel(baum: Any, pfad: str = "") -> set[str]:
    if not isinstance(baum, dict):
        return {pfad}
    ergebnis: set[str] = set()
    for name, wert in baum.items():
        ergebnis |= schluessel(wert, f"{pfad}/{name}")
    return ergebnis


def platzhalter(text: str) -> set[str]:
    return set(re.findall(r"\{(\w+)\}", text))


def test_deutsch_und_englisch_gleich_aufgebaut() -> None:
    assert schluessel(DE) == schluessel(EN)
    for pfad in schluessel(DE):
        teile = [t for t in pfad.split("/") if t]
        de, en = DE, EN
        for t in teile:
            de, en = de[t], en[t]
        assert platzhalter(de) == platzhalter(en), pfad
        assert "<" not in de and "<" not in en, pfad  # hassfest: keine spitzen Klammern


def test_dienste_vollstaendig_beschrieben() -> None:
    assert set(DIENSTE) == set(const.DIENSTE)
    for sprache in (DE, EN):
        assert set(sprache["services"]) == set(const.DIENSTE)
        for name, eintrag in DIENSTE.items():
            felder = set((eintrag or {}).get("fields", {}))
            text = sprache["services"][name]
            assert text["name"] and text["description"]
            assert set(text.get("fields", {})) == felder, name
            for feld in felder:
                assert text["fields"][feld]["name"] and text["fields"][feld]["description"], (name, feld)


def test_dialoge_fehler_und_abbrueche_uebersetzt() -> None:
    schritte = set(re.findall(r'step_id="(\w+)"', QUELLTEXT)) | {"uebernehmen", "anmelden"}
    assert schritte - {"init"} == set(DE["config"]["step"])
    assert set(DE["options"]["step"]) == {"init"}
    fehler = set(re.findall(r'errors\["(?:base|code)"\] = "(\w+)"', QUELLTEXT))
    fehler |= {"abgelehnt", "captcha", "gesperrt", "netz", "unerwartet"}
    assert fehler == set(DE["config"]["error"])
    abbrueche = set(re.findall(r'reason="(\w+)"', QUELLTEXT)) | {"single_instance_allowed", "already_configured"}
    assert abbrueche == set(DE["config"]["abort"])
    assert set(DE["config"]["step"]["user"]["menu_options"]) == {"uebernehmen", "anmelden"}
    optionen = DE["options"]["step"]["init"]["data"]
    assert set(optionen) == {*const.STANDARD, const.CONF_EMAIL, "neues_passwort"}


def test_versionen_gleich() -> None:
    assert MANIFEST["version"] == const.VERSION
    assert MANIFEST["domain"] == const.DOMAIN
    # Anzeigename mit „peBs“ davor; das Gerät heißt weiter wie das frühere MQTT-Gerät (const.NAME).
    assert HACS["name"] == MANIFEST["name"] == f"peBs {const.NAME}"
    assert MANIFEST["single_config_entry"] is True and MANIFEST["config_flow"] is True


def test_entitaeten_wie_frueher() -> None:
    """Gleiche Entitäts-IDs wie das frühere MQTT-Gerät (Dashboards und Statistik hängen daran)."""
    assert len(SENSOREN) == 78 and len(PARAMETER) == 21
    for key, (plattform, entity_id, beschreibung) in SENSOREN.items():
        assert plattform in ("sensor", "binary_sensor", "number"), key
        assert entity_id.startswith(plattform + ".yourloops_"), key
        assert beschreibung["name"] and beschreibung["icon"].startswith("mdi:"), key
    ids = [eid for _p, eid, _b in SENSOREN.values()]
    assert len(ids) == len(set(ids))
    assert SENSOREN["reservoir_korrektur"][1] == "number.yourloops_reservoir_korrigieren"
    assert SENSOREN["basal"][1] == "sensor.yourloops_basalrate"

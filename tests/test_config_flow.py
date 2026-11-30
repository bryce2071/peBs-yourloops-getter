"""Einrichtung: neu anmelden mit E-Mail-Code, Pyscript-Fassung übernehmen, Optionen."""

from __future__ import annotations

import os
import time

from conftest import DATA, OPTIONEN, datei_lesen, datei_schreiben, token
import ha_attrappe

from custom_components.yourloops.config_flow import YourLoopsConfigFlow, YourLoopsOptionen

PYSCRIPT = '''"""Pyscript-Fassung (Ausschnitt)."""
import datetime
MELDEN = ["mobile_app_handy", "mobile_app_tablet"]  # Handy und Tablet
DASHBOARD = "/lovelace/diabetes"
NS_AKTIV = True
NS_STANDARD = "https://ns.example.org:1234"
GEHEIM = __import__("os").system("echo nie ausführen")
'''


def flow(hass: ha_attrappe.FakeHass) -> YourLoopsConfigFlow:
    f = YourLoopsConfigFlow()
    f.hass = hass
    return f


async def test_ohne_altfassung_direkt_anmelden(hass) -> None:
    erg = await flow(hass).async_step_user()
    assert erg["type"] == "form" and erg["step_id"] == "anmelden"


async def test_pyscript_fassung_uebernehmen(hass, netz_attrappe) -> None:
    with open(hass.config.path("secrets.yaml"), "w", encoding="utf-8") as datei:
        datei.write(
            "yourloops_email: hilfe@example.org\nyourloops_passwort: 'geheim: 1'\n"
            "nightscout_token: yourloops-abc\nanderes: !env_var NICHT_DA\n"
        )
    os.makedirs(hass.config.path("pyscript"))
    with open(hass.config.path("pyscript", "yourloops.py"), "w", encoding="utf-8") as datei:
        datei.write(PYSCRIPT)
    datei_schreiben(hass, "token.json", token())
    hass.services.vorhanden.add(("pyscript", "yourloops_abrufen"))  # läuft noch – Übernahme geht trotzdem
    f = flow(hass)
    erg = await f.async_step_user()
    assert erg["type"] == "menu" and erg["menu_options"] == ["uebernehmen", "anmelden"]
    erg = await f.async_step_uebernehmen()
    assert erg["type"] == "form"
    platz = erg["description_placeholders"]
    assert platz["email"] == "hilfe@example.org" and platz["anmeldung"] == "ja"
    assert platz["nightscout"] == "https://ns.example.org:1234"
    assert platz["melden"] == "mobile_app_handy, mobile_app_tablet"
    erg = await f.async_step_uebernehmen({})
    assert erg["type"] == "create_entry"
    assert erg["data"] == {"email": "hilfe@example.org", "passwort": "geheim: 1"}
    assert erg["options"] == {
        "benachrichtigen": ["mobile_app_handy", "mobile_app_tablet"],
        "dashboard": "/lovelace/diabetes",
        "nightscout_url": "https://ns.example.org:1234",
        "nightscout_token": "yourloops-abc",
        "nightscout_aktiv": True,
    }
    assert f.unique_id == "hilfe@example.org"
    assert not netz_attrappe.aufrufe  # nichts an YourLoops geschickt
    assert datei_lesen(hass, "token.json")["refresh_token"] == "r1"  # Token unverändert


async def test_neu_anmelden_mit_code(hass, netz_attrappe) -> None:
    offen = {"url": "https://auth.example/u/mfa", "felder": {}, "code_feld": "code", "seit": time.time()}
    netz_attrappe.auth_antworten = [
        {"ergebnis": "code_noetig", "offen": offen},
        {"ergebnis": "code_falsch", "text": "Falscher Code", "offen": dict(offen, felder={"state": "neu"})},
        {"ergebnis": "ok", "token": token(refresh="frisch"), "geraet": [{"name": "c"}]},
    ]
    datei_schreiben(hass, "zustand.json", {"fehl_hash": "x", "patient_id": "p"})
    f = flow(hass)
    erg = await f.async_step_anmelden({"email": " hilfe@example.org ", "passwort": "geheim-1"})
    assert erg["type"] == "form" and erg["step_id"] == "code"
    assert erg["description_placeholders"]["email"] == "hilfe@example.org"
    erg = await f.async_step_code({"code": "12a"})
    assert erg["errors"] == {"code": "code_ungueltig"}
    erg = await f.async_step_code({"code": "111111"})
    assert erg["errors"] == {"base": "code_falsch"}
    erg = await f.async_step_code({"code": "222 222"})
    assert erg["type"] == "create_entry"
    assert erg["data"] == {"email": "hilfe@example.org", "passwort": "geheim-1"}
    assert datei_lesen(hass, "token.json")["refresh_token"] == "frisch"
    assert datei_lesen(hass, "geraet.json") == [{"name": "c"}]
    assert datei_lesen(hass, "zustand.json") == {"patient_id": "p"}  # Sperre aufgehoben, Rest bleibt


async def test_anmelden_abgelehnt_und_pyscript_aktiv(hass, netz_attrappe) -> None:
    netz_attrappe.auth_antworten = [{"ergebnis": "abgelehnt", "text": "Falsches Passwort"}]
    f = flow(hass)
    erg = await f.async_step_anmelden({"email": "a@example.org", "passwort": "x"})
    assert erg["errors"] == {"base": "abgelehnt"}
    assert erg["description_placeholders"]["fehler"] == "Falsches Passwort"
    hass.services.vorhanden.add(("pyscript", "yourloops_abrufen"))
    erg = await f.async_step_anmelden({"email": "a@example.org", "passwort": "x"})
    assert erg["errors"] == {"base": "pyscript_aktiv"}
    assert netz_attrappe.anzahl("auth", "start") == 1


async def test_code_zu_oft_falsch(hass, netz_attrappe) -> None:
    offen = {"url": "u", "felder": {}, "code_feld": "code", "seit": time.time()}
    netz_attrappe.auth_antworten = [{"ergebnis": "code_noetig", "offen": offen}] + [
        {"ergebnis": "code_falsch", "text": "nein", "offen": offen}
    ] * 3
    f = flow(hass)
    await f.async_step_anmelden({"email": "a@example.org", "passwort": "x"})
    await f.async_step_code({"code": "111111"})
    await f.async_step_code({"code": "111111"})
    erg = await f.async_step_code({"code": "111111"})
    assert erg == {"type": "abort", "reason": "code_zu_oft", "description_placeholders": None}


async def test_optionen(hass) -> None:
    entry = ha_attrappe.ConfigEntry(hass, dict(DATA), dict(OPTIONEN))
    hass.config_entries.liste.append(entry)
    f = YourLoopsOptionen()
    f.hass = hass
    f.config_entry = entry
    erg = await f.async_step_init()
    assert erg["type"] == "form"
    felder = {str(k): k for k in erg["data_schema"].schema}
    assert set(felder) == {
        "benachrichtigen",
        "dashboard",
        "nightscout_url",
        "nightscout_token",
        "nightscout_aktiv",
        "email",
        "neues_passwort",
    }
    auswahl = erg["data_schema"].schema[felder["benachrichtigen"]].konfig["options"]
    assert {o["value"] for o in auswahl} == {"mobile_app_handy", "mobile_app_tablet"}
    erg = await f.async_step_init(
        {
            "benachrichtigen": ["notify.mobile_app_tablet"],
            "dashboard": " /lovelace/x ",
            "nightscout_url": "https://ns.example.org/",
            "nightscout_token": "",
            "nightscout_aktiv": False,
            "email": "hilfe@example.org",
            "neues_passwort": "neu-2",
        }
    )
    assert erg["type"] == "create_entry"
    assert erg["data"] == {
        "benachrichtigen": ["mobile_app_tablet"],
        "dashboard": "/lovelace/x",
        "nightscout_url": "https://ns.example.org",
        "nightscout_token": "",
        "nightscout_aktiv": False,
    }
    assert entry.data == {"email": "hilfe@example.org", "passwort": "neu-2"}

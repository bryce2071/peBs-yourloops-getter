"""Ablauf: Abruf, Sensoren, Nightscout, Tageswerte, Anmeldung mit Code und Sperrschutz, Reservoir, Übernahme."""

from __future__ import annotations

from datetime import datetime, timedelta
import time

from conftest import (
    datei_lesen,
    datei_schreiben,
    dienst,
    einrichten,
    push,
    token,
    zustand,
)
import ha_attrappe
import pytest

from custom_components import yourloops
from custom_components.yourloops.beschreibung import SENSOREN


async def test_erster_abruf_sensoren_nightscout_und_tageswerte(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    # 78 feste Entitäten mit den IDs des früheren MQTT-Geräts (Parameter kommen mit den Einstellungen)
    assert {eid for _p, eid, _b in SENSOREN.values()} <= set(hass.entitaeten)
    assert len(hass.entitaeten) == 78
    assert zustand(hass, "sensor.yourloops_glukose").state == "unavailable"  # noch keine Werte

    assert await hass.spaeter_ausloesen() >= 1  # Abruf 30 s nach dem Start (dazu der Ablauf der Glukose)
    glukose = zustand(hass, "sensor.yourloops_glukose")
    assert glukose.state not in ("unknown", "unavailable")
    assert int(glukose.state) >= 100
    assert {"zeit", "trend", "pfeil"} <= set(glukose.attributes)
    assert glukose.attributes["unit_of_measurement"] == "mg/dL"
    assert zustand(hass, "binary_sensor.yourloops_loop_aktiv").state == "on"
    assert float(zustand(hass, "sensor.yourloops_insulin_heute").state) > 0
    assert zustand(hass, "sensor.yourloops_letzte_mahlzeit").state == "40.0"
    assert zustand(hass, "sensor.yourloops_letzter_alarm").state == "Hyper-Warnung"
    assert zustand(hass, "sensor.yourloops_reservoir_gewechselt").state.endswith("+00:00")
    assert zustand(hass, "sensor.yourloops_pumpe").state == "Pumpenfirma Pumpe Y"
    assert zustand(hass, "sensor.yourloops_cgm").attributes["transmitter_id"] == "TX0001"

    status = zustand(hass, "sensor.yourloops_status")
    assert status.state == "ok"
    assert status.attributes["nightscout"].startswith("ok, ")
    assert status.attributes["tageswerte"] == 3  # Tage seit Datenbeginn bis gestern
    assert status.attributes["tageswerte_offen"] == 0

    # Parameter-Sensoren entstehen mit den Einstellungen
    ziel = zustand(hass, "sensor.yourloops_einstellung_zielwert")
    assert ziel.state == "100"
    assert ziel.attributes["unit_of_measurement"] == "mg/dL"
    assert zustand(hass, "sensor.yourloops_einstellung_gewicht").attributes["device_class"] == "weight"
    assert zustand(hass, "sensor.yourloops_einstellung_insulintyp").state == "2"
    assert len(hass.entitaeten) == 81
    # Gerät mit der DBLG1-Software
    geraet = hass.geraete._suchen({("yourloops", "yourloops_dblg1")})
    assert geraet is not None and geraet.sw_version == "9.9.9.9"

    # Nightscout: Behandlungen mit Kennung, Doppelte verhindert hochgeladen.json
    arten = {d["eventType"] for d in netz_attrappe.ns_docs}
    assert {"Meal Bolus", "Correction Bolus", "Temp Basal", "Insulin Change", "Site Change", "Note"} <= arten
    assert all(d["enteredBy"] == "YourLoops" for d in netz_attrappe.ns_docs)
    hochgeladen = datei_lesen(hass, "hochgeladen.json")
    assert len(hochgeladen) == len(netz_attrappe.ns_docs)
    assert datei_lesen(hass, "zustand.json")["patient_id"] == "patient1"

    # Langzeitstatistik yourloops:<name>, ein Wert je Tag
    ids = {m["statistic_id"] for m, _z in hass.statistik}
    assert "yourloops:zeit_im_ziel" in ids and "yourloops:insulin" in ids
    assert all(m["source"] == "yourloops" and m["has_sum"] is False for m, _z in hass.statistik)
    assert float(zustand(hass, "sensor.yourloops_zeit_im_ziel_7_tage").state) >= 0

    # Nächster Takt ohne neue Daten: nur die Vorprüfung, kein großer Abruf, nichts doppelt nach Nightscout
    vorher = netz_attrappe.anzahl("api", "/data/v2/all/")
    gesendet = len(netz_attrappe.ns_docs)
    ha_attrappe.UHR.vor(minutes=1)
    netz_attrappe.ende = netz_attrappe.daten_ende() - timedelta(minutes=1) + timedelta(minutes=1)
    await hass.takt()
    assert netz_attrappe.anzahl("api", "/data/v2/all/") == vorher
    assert zustand(hass, "sensor.yourloops_status").attributes["neue_daten"] is False
    # Neue Daten: großer Abruf, nur neue Behandlungen
    ha_attrappe.UHR.vor(minutes=5)
    netz_attrappe.ende = None
    await hass.takt()
    assert netz_attrappe.anzahl("api", "/data/v2/all/") > vorher
    neu = netz_attrappe.ns_docs[gesendet:]
    assert neu and all(d["eventType"] == "Temp Basal" for d in neu)


async def test_glukose_nach_30_minuten_nicht_verfuegbar(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    sensor = hass.entitaeten["sensor.yourloops_glukose"]
    assert sensor.available
    sensor._kern.werte["glukose"]["seit"] = time.time() - 31 * 60
    sensor._abgelaufen(None)
    assert zustand(hass, "sensor.yourloops_glukose").state == "unavailable"


async def test_werte_nach_neustart_wiederhergestellt(hass, netz_attrappe) -> None:
    jetzt = ha_attrappe.UHR.utcnow()
    ha_attrappe.RestoreDaten.last_states = {
        "sensor.yourloops_insulin_heute": ha_attrappe.State(
            "sensor.yourloops_insulin_heute",
            "12.5",
            {"bolus": 8.0, "friendly_name": "YourLoops (DBLG1) Insulin heute", "unit_of_measurement": "IE"},
            jetzt,
        ),
        "sensor.yourloops_glukose": ha_attrappe.State(
            "sensor.yourloops_glukose", "150", {"zeit": "x"}, datetime.fromtimestamp(time.time() - 3600).astimezone()
        ),
        "binary_sensor.yourloops_loop_aktiv": ha_attrappe.State("binary_sensor.yourloops_loop_aktiv", "on", {}, jetzt),
        "number.yourloops_reservoir_korrigieren": ha_attrappe.State(
            "number.yourloops_reservoir_korrigieren", "123", {"min": 0.0, "max": 300.0, "geschaetzt": 123.1}, jetzt
        ),
        "sensor.yourloops_status": ha_attrappe.State(
            "sensor.yourloops_status", "ok", {"tageswerte": 90, "icon": "mdi:cloud-sync-outline"}, jetzt
        ),
    }
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    insulin = zustand(hass, "sensor.yourloops_insulin_heute")
    assert insulin.state == "12.5"
    assert insulin.attributes["bolus"] == 8.0
    assert "friendly_name" not in hass.entitaeten["sensor.yourloops_insulin_heute"].extra_state_attributes
    assert zustand(hass, "sensor.yourloops_glukose").state == "unavailable"  # zu alt
    assert zustand(hass, "binary_sensor.yourloops_loop_aktiv").state == "on"
    nummer = zustand(hass, "number.yourloops_reservoir_korrigieren")
    assert nummer.state == "123" and nummer.attributes["geschaetzt"] == 123.1
    status = zustand(hass, "sensor.yourloops_status")
    assert status.state == "ok" and status.attributes["tageswerte"] == 90


async def test_token_wird_erneuert(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token(gueltig_s=-10, refresh="alt"))
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    assert ("auth", "erneuern") in netz_attrappe.aufrufe
    assert ("auth", "start") not in netz_attrappe.aufrufe
    assert datei_lesen(hass, "token.json")["refresh_token"] == "alt+"
    assert zustand(hass, "sensor.yourloops_status").state == "ok"


async def test_anmeldung_mit_code_ueber_push(hass, netz_attrappe) -> None:
    offen = {"url": "https://auth.example/u/mfa", "felder": {}, "code_feld": "code", "seit": time.time(), "versuche": 0}
    netz_attrappe.auth_antworten = [
        {"ergebnis": "abgelaufen", "text": "invalid_grant"},  # Refresh-Token ungültig
        {"ergebnis": "code_noetig", "offen": offen},  # Anmeldung → Code per E-Mail
    ]
    datei_schreiben(hass, "token.json", token(gueltig_s=-10))
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    assert zustand(hass, "sensor.yourloops_status").state == "code_noetig"
    code_push = [p for p in push(hass) if p["title"] == "YourLoops: Code eingeben"]
    assert code_push and code_push[0]["data"]["actions"][0]["action"] == "YOURLOOPS_CODE"
    assert code_push[0]["data"]["clickAction"] == "/lovelace/yourloops"
    assert "hilfe@example.org" in code_push[0]["message"]
    assert datei_lesen(hass, "login_offen.json")["code_feld"] == "code"
    assert hass.services.gefiltert("persistent_notification", "create")[-1]["notification_id"] == "yourloops_code"

    # Während der Code offen ist, keine weitere Anmeldung
    await hass.takt()
    assert netz_attrappe.anzahl("auth", "start") == 1

    # Antwort auf die Push-Nachricht
    netz_attrappe.auth_antworten = [{"ergebnis": "ok", "token": token(refresh="neu"), "geraet": [{"name": "c"}]}]
    hass.bus.async_fire("mobile_app_notification_action", {"action": "YOURLOOPS_CODE", "reply_text": " 123 456 "})
    await hass.warten()
    assert ("auth", "code") in netz_attrappe.aufrufe
    assert datei_lesen(hass, "token.json")["refresh_token"] == "neu"
    assert datei_lesen(hass, "geraet.json") == [{"name": "c"}]
    assert datei_lesen(hass, "login_offen.json") is None
    assert any(p["title"] == "YourLoops verbunden" for p in push(hass))
    assert hass.services.gefiltert("persistent_notification", "dismiss")
    assert zustand(hass, "sensor.yourloops_status").state == "ok"  # Abruf nach der Anmeldung


async def test_nachts_keine_neue_anmeldung(hass, netz_attrappe) -> None:
    ha_attrappe.UHR.stellen(datetime(2026, 11, 25, 23, 30, tzinfo=ha_attrappe.ZEITZONE))
    netz_attrappe.auth_antworten = [{"ergebnis": "abgelaufen", "text": "invalid_grant"}]
    datei_schreiben(hass, "token.json", token(gueltig_s=-10))
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    assert netz_attrappe.anzahl("auth", "start") == 0
    status = zustand(hass, "sensor.yourloops_status")
    assert status.state == "anmeldung_noetig"
    assert "7 Uhr" in status.attributes["fehler"]


async def test_sperrschutz_nach_abgelehntem_passwort(hass, netz_attrappe) -> None:
    netz_attrappe.auth_antworten = [{"ergebnis": "abgelehnt", "text": "Falsches Passwort"}]
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    assert zustand(hass, "sensor.yourloops_status").state == "anmeldung_fehlgeschlagen"
    assert datei_lesen(hass, "zustand.json")["fehl_art"] == "abgelehnt"
    assert any("nicht noch einmal" in p["message"] for p in push(hass))
    # Mit denselben Zugangsdaten kein neuer Versuch
    await hass.takt()
    await hass.takt()
    assert netz_attrappe.anzahl("auth", "start") == 1
    # Von Hand: Sperre aufheben und neu anmelden
    netz_attrappe.auth_antworten = [{"ergebnis": "ok", "token": token(), "geraet": []}]
    antwort = await dienst(hass, "anmelden")
    assert antwort["ergebnis"] == "ok"
    assert netz_attrappe.anzahl("auth", "start") == 2
    assert "fehl_hash" not in datei_lesen(hass, "zustand.json")


async def test_reservoir_eintragen(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    assert zustand(hass, "sensor.yourloops_reservoir_fuellstand").state == "unknown"  # noch keine Füllmenge
    antwort = await dienst(hass, "reservoir", fuellstand=150)
    assert antwort["ok"] is True, antwort
    assert "Pumpenwert 150 IE" in antwort["text"]
    eingaben = datei_lesen(hass, "reservoir.json")["eingaben"]
    assert len(eingaben) == 1 and next(iter(eingaben.values()))["pumpe"] == 150
    stand = float(zustand(hass, "sensor.yourloops_reservoir_fuellstand").state)
    assert 140 <= stand <= 150
    # Eingabefeld im Dashboard (wie number.set_value)
    feld = hass.entitaeten["number.yourloops_reservoir_fuellmenge"]
    await feld.async_set_value(280)
    await hass.warten()
    assert zustand(hass, "number.yourloops_reservoir_fuellmenge").state == "280"
    # Unsinn → Meldung, nichts gespeichert
    antwort = await dienst(hass, "reservoir", fuellmenge="10")
    assert antwort["ok"] is False
    await hass.entitaeten["number.yourloops_reservoir_korrigieren"].async_set_native_value(500)
    assert hass.services.gefiltert("persistent_notification", "create")[-1]["notification_id"] == "yourloops_reservoir"


async def test_probelauf_speichert_nichts(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    antwort = await dienst(hass, "abrufen", probelauf=True)
    assert antwort["ergebnis"] == "probelauf"
    assert "Meal Bolus" in antwort["nightscout_neu"]
    assert datei_lesen(hass, "speicher.json") is None
    assert not netz_attrappe.ns_docs


async def test_nightscout_aus_und_ohne_token(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass, nightscout_aktiv=False)
    await hass.spaeter_ausloesen()
    assert zustand(hass, "sensor.yourloops_status").attributes["nightscout"] == "Übertragung ausgeschaltet"
    assert netz_attrappe.anzahl("ns") == 0


async def test_ohne_push_ziele_meldung_in_ha(hass, netz_attrappe) -> None:
    netz_attrappe.auth_antworten = [{"ergebnis": "abgelehnt", "text": "Falsches Passwort"}]
    await einrichten(hass, benachrichtigen=[])
    await hass.spaeter_ausloesen()
    assert not push(hass)
    meldungen = hass.services.gefiltert("persistent_notification", "create")
    assert meldungen and meldungen[-1]["title"] == "YourLoops: Anmeldung fehlgeschlagen"


async def test_pyscript_fassung_laeuft_noch(hass, netz_attrappe) -> None:
    hass.services.vorhanden.add(("pyscript", "yourloops_abrufen"))
    entry = ha_attrappe.ConfigEntry(hass, {}, {})
    with pytest.raises(ha_attrappe.ConfigEntryNotReady):
        await yourloops.async_setup_entry(hass, entry)
    assert not hass.entitaeten


async def test_mqtt_geraet_wird_abgeloest(hass, netz_attrappe) -> None:
    """Das frühere MQTT-Gerät verschwindet, die Entitäts-IDs bleiben dieselben."""
    alt = {
        "sensor.yourloops_glukose": "yourloops_glukose",
        "binary_sensor.yourloops_loop_aktiv": "yourloops_loop_aktiv",
        "number.yourloops_reservoir_korrigieren": "yourloops_reservoir_korrektur",
        "sensor.yourloops_einstellung_zielwert": "yourloops_einst_zielwert",
        "sensor.yourloops_sensor_aufwaermen": "yourloops_sensor_aufwaermen",  # Überbleibsel einer alten Fassung
    }
    for eid, uid in alt.items():
        hass.register.entities[eid] = ha_attrappe.RegistryEintrag(eid, "mqtt", uid)
        hass.states.setzen(eid, "1")
    hass.register.entities["sensor.anderes"] = ha_attrappe.RegistryEintrag("sensor.anderes", "mqtt", "anderes")
    hass.geraete.geraete["m1"] = ha_attrappe.Geraet("m1", {("mqtt", "yourloops_dblg1")}, "YourLoops (DBLG1)")
    datei_schreiben(
        hass,
        "einstellungen.json",
        {
            "entdecken": [
                {"key": "einst_zielwert", "name": "Zielwert", "einheit": "mg/dL", "dc": "blood_glucose_concentration"}
            ]
        },
    )
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    for eid in alt:
        if eid == "sensor.yourloops_sensor_aufwaermen":
            assert eid not in hass.register.entities and hass.states.get(eid) is None
        else:
            assert hass.register.entities[eid].platform == "yourloops", eid
    assert hass.register.entities["sensor.anderes"].platform == "mqtt"  # fremde Entitäten bleiben
    assert "m1" in hass.geraete.entfernt
    themen = {d["topic"]: d for d in hass.services.gefiltert("mqtt", "publish")}
    for thema in (
        "homeassistant/sensor/yourloops/glukose/config",
        "homeassistant/number/yourloops/reservoir_korrektur/config",
        "homeassistant/sensor/yourloops/einst_zielwert/config",
        "homeassistant/sensor/yourloops/sensor_aufwaermen/config",
        "yourloops/status/state",
        "yourloops/glukose/attr",
    ):
        assert themen[thema]["payload"] == "" and themen[thema]["retain"] is True, thema
    # Zweiter Start: nichts mehr abzulösen
    hass.services.aufrufe.clear()
    from custom_components.yourloops import mqtt_geraet_abloesen  # noqa: PLC0415

    assert await mqtt_geraet_abloesen(hass, hass.config_entries.liste[0].runtime_data) == 0
    assert not hass.services.gefiltert("mqtt", "publish")


async def test_entladen_stoppt_zeitplan(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    entry = await einrichten(hass)
    assert hass.zeitplan and hass.bus.zuhoerer["mobile_app_notification_action"]
    await entry.entladen()
    assert not hass.zeitplan
    assert not hass.spaeter
    assert not hass.bus.zuhoerer["mobile_app_notification_action"]


async def test_daten_dienst_liefert_gespeicherte_eintraege(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    leer = await dienst(hass, "daten")
    assert leer["ergebnis"] == "leer" and leer["eintraege"] == []
    await hass.spaeter_ausloesen()
    abrufe = netz_attrappe.anzahl("api")
    alle = await dienst(hass, "daten", stunden=48)
    assert alle["ergebnis"] == "ok"
    assert netz_attrappe.anzahl("api") == abrufe  # kein neuer Abruf bei YourLoops
    arten = {e["k"] for e in alle["eintraege"]}
    assert {"cbg", "bolus", "mahlzeit", "basal"} <= arten
    zeiten = [e["t"] for e in alle["eintraege"]]
    assert zeiten == sorted(zeiten) and alle["anzahl"] == len(zeiten)
    assert all(e["id"].startswith(e["k"].split("_")[0][:3]) or e["id"] for e in alle["eintraege"])
    boli = {e["id"] for e in alle["eintraege"] if e["k"] == "bolus"}
    mahlzeit = next(e for e in alle["eintraege"] if e["k"] == "mahlzeit" and e.get("ids"))
    assert {"bolus-" + i for i in mahlzeit["ids"]} & boli
    assert alle["zone"] and alle["letzte_daten"]
    assert alle["parameter"]
    nur = await dienst(hass, "daten", stunden=48, arten=["cbg", "mahlzeit"])
    assert {e["k"] for e in nur["eintraege"]} == {"cbg", "mahlzeit"}
    kurz = await dienst(hass, "daten", stunden=1)
    assert kurz["anzahl"] < alle["anzahl"]

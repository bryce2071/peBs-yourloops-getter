"""Archiv der Meldungen (archiv.json), Dienst yourloops.meldungen und Auslieferung der Karte."""

from __future__ import annotations

from conftest import datei_lesen, datei_schreiben, dienst, einrichten, token
import ha_attrappe

from custom_components.yourloops import archiv, const, logik
from custom_components.yourloops.karte import ORDNER

JETZT = "2026-12-24T17:00:00.000Z"


def alarm(t: str, code: str = "51004") -> dict:
    return {"k": "alarm", "t": t, "text": "Geräte-Alarm", "typ": "Device", "code": code, "stufe": "alarm"}


async def test_archiv_und_dienst(hass, netz_attrappe) -> None:
    datei_schreiben(hass, "token.json", token())
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    r = await dienst(hass, "meldungen")
    arten = {e["k"] for e in r["eintraege"]}
    assert {"alarm", "reservoir", "prime", "transmitter"} <= arten
    assert not arten & {"cbg", "basal", "bolus", "iob", "mahlzeit"}
    assert r["codes"]["20102"]["titel"] == "Rascher Anstieg"
    assert r["daten_ab"] and r["version"] == const.VERSION
    zeiten = [e["t"] for e in r["eintraege"]]
    assert zeiten == sorted(zeiten, reverse=True)
    assert len({e["id"] for e in r["eintraege"]}) == r["anzahl"]
    assert {e["k"] for e in datei_lesen(hass, "archiv.json").values()} <= set(archiv.ARTEN)
    assert [e["kennung"] for e in r["eintraege"] if e["k"] == "transmitter"] == ["TX0001"]
    # Nach einem Neustart kommt das Archiv aus der Datei
    entry = hass.config_entries.liste[0]
    entry.runtime_data._archiv = None
    assert (await dienst(hass, "meldungen"))["anzahl"] == r["anzahl"]


async def test_altes_format_wird_nachgeladen(hass, netz_attrappe) -> None:
    """Bestehende Tageswerte (Format 1) werden einmal neu geladen, damit das Archiv vollständig ist."""
    tag = (ha_attrappe.UHR.now()).date().replace(day=23).isoformat()
    datei_schreiben(hass, "token.json", token())
    datei_schreiben(hass, "tage.json", {"tage": {tag: {"f": 1, "berechnet": JETZT}}, "format": 1})
    await einrichten(hass)
    await hass.spaeter_ausloesen()
    assert datei_lesen(hass, "tage.json")["tage"][tag]["f"] == const.TAGE_FORMAT


def test_mischen_ersetzt_nur_gelieferte_tage() -> None:
    alt = {"a|1": alarm("2026-12-01T10:00:00.000Z"), "b|1": alarm("2026-12-02T10:00:00.000Z")}
    neu = {"c": alarm("2026-12-02T11:00:00.000Z"), "x": {"k": "cbg", "t": "2026-12-02T11:00:00.000Z", "v": 1}}
    erg = archiv.mischen(alt, neu, [["2026-12-01T23:00:00.000Z", "2026-12-02T23:00:00.000Z"]], {}, JETZT)
    c = "c|2026-12-02T11:00:00.000Z"
    assert set(erg) == {"a|1", c} and set(alt) == {"a|1", "b|1"}
    assert set(archiv.mischen(alt, neu, [], {}, JETZT)) == {"a|1", "b|1", c}


def test_gleiche_meldungsnummer_zu_anderer_zeit() -> None:
    """Das DBLG1 beginnt die Nummern neu: beide Meldungen bleiben; Einträge aus 3.2.0 (ohne Zeit) fallen weg."""
    alt = archiv.mischen({}, {"alarm-alarm5": alarm("2026-10-01T10:00:00.000Z")}, [], {}, JETZT)
    alt["alarm-alarm9"] = alarm("2026-12-24T09:00:00.000Z")
    erg = archiv.mischen(alt, {"alarm-alarm5": alarm("2026-12-01T10:00:00.000Z", "51001")}, [], {}, JETZT)
    assert sorted(e["code"] for e in erg.values()) == ["51001", "51004"]


def test_transmitterwechsel() -> None:
    g1 = {"transmitter_id": "ALT", "transmitter_ende": "2027-03-29T06:11:08.000Z"}
    a = archiv.mischen({}, {}, [], g1, JETZT)
    assert a["transmitter-ALT"]["t"] == "2026-12-09T06:11:08.000Z" and a["transmitter-ALT"]["geschaetzt"]
    assert archiv.mischen(a, {}, [], g1, JETZT) == a
    start = {"w": {"k": "warmup", "t": "2026-12-24T16:20:00.000Z"}}
    b = archiv.mischen(a, start, [], {"transmitter_id": "NEU"}, JETZT)
    assert b["transmitter-NEU"]["t"] == "2026-12-24T16:20:00.000Z" and not b["transmitter-NEU"]["geschaetzt"]


def test_einstellungen_nur_einmal() -> None:
    h = {"name": "WEIGHT", "alt": "93.0", "neu": "94", "einheit": "kg"}
    ein = {
        "einstellungen": {"historie": [{**h, "zeit": "2026-10-29T07:03:00.000Z"}]},
        "aenderungen": [{**h, "zeit": "2026-10-29T07:06:00.000Z"}, {**h, "zeit": "2026-11-29T07:06:00.000Z"}],
    }
    liste = archiv.liste({}, ein, {"WEIGHT": {"name": "Gewicht"}}, 0, JETZT)
    assert [(e["name"], e["alt"], e["neu"]) for e in liste] == [("Gewicht", "93", "94")] * 2
    assert len(archiv.liste({}, ein, {}, 30, JETZT)) == 1


def test_empfohlene_kh_mit_geaenderter_menge() -> None:
    def mahl(t: str, kh: float, art: str, empf: float | None) -> dict:
        d = {"normalTime": t, "prescriptor": art, "nutrition": {"carbohydrate": {"net": kh}}}
        return d if empf is None else {**d, "prescribedNutrition": {"carbohydrate": {"net": empf}}}

    daten = {"meals": [mahl("2026-12-20T10:00:00Z", 20, "auto", 20), mahl("2026-12-20T12:00:00Z", 10, "hybrid", 15)]}
    a = {"daten": daten, "tage": ["2026-12-20"], "zone": "Europe/Berlin", "jetzt": JETZT, "format": 2}
    e = sorted(logik.kern("tage_berechnen", a)["eintraege"].values(), key=lambda x: x["t"])
    assert "empf" not in e[0] and e[1]["empf"] == 15


def test_karte_vorhanden() -> None:
    text = (ORDNER / const.KARTE_DATEI).read_text(encoding="utf-8")
    assert "pebs-yourloops-meldungen-karte" in text
    daten = (ORDNER / const.DATEN_KARTE_DATEI).read_text(encoding="utf-8")
    assert "pebs-yourloops-daten-karte" in daten and set(const.KARTEN) == {const.KARTE_DATEI, const.DATEN_KARTE_DATEI}

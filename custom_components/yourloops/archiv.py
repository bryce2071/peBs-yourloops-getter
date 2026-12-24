"""Dauerhafte Sammlung der Meldungen und Wechsel (archiv.json) – reines Python ohne Home Assistant.

Der Speicher (speicher.json) hält nur rund zwei Tage. Hier bleiben Alarme, Reservoir-, Katheter-, Sensor- und
Transmitterwechsel, Extra-KH, Aktivitäten, Blutzuckermessungen, Spülungen und Modi seit Datenbeginn erhalten.
"""

from __future__ import annotations

import datetime
from typing import Any

ARTEN = ("alarm", "reservoir", "prime", "warmup", "kh_extra", "aktivitaet", "bz", "spuelung", "modus", "transmitter")
# YourLoops nennt zum Transmitter nur Kennung und geschätztes Ende. Das Ende liegt beim Dexcom G6 rund 110 Tage
# nach dem Start (90 Tage Nutzung plus Reserve); für den ersten bekannten Transmitter wird so zurückgerechnet.
TRANSMITTER_TAGE = 110

# Bedeutung der Meldungscodes (Quelle: öffentlicher Quelltext der YourLoops-Web-App und Anzeige des DBLG1)
CODES: dict[str, dict[str, str]] = {
    "10112": {"titel": "Bald akut niedrig", "text": "Der Transmitter rechnet damit, dass der Wert in den nächsten 20 Minuten sehr niedrig wird (Loop aus)."},
    "10113": {"titel": "Glukose hoch", "text": "Der Sensorwert liegt über der eingestellten Schwelle (Loop aus)."},
    "10117": {"titel": "Glukose niedrig", "text": "Der Sensorwert liegt unter der eingestellten Schwelle (Loop aus)."},
    "11000": {"titel": "Sensor abgelaufen", "text": "Die Sensorsitzung ist beendet, der Loop endet kurz danach."},
    "12000": {"titel": "Akut niedrig", "text": "Der Glukosewert ist sehr niedrig."},
    "15000": {"titel": "Lange sehr hoch", "text": "Der Glukosewert lag mindestens 90 Minuten sehr hoch."},
    "20100": {"titel": "Keine Werte, Hypo-Gefahr", "text": "Seit 15 Minuten kein Sensorwert, und der letzte bekannte Wert war niedrig."},
    "20102": {"titel": "Rascher Anstieg", "text": "Das System hat einen plötzlichen Anstieg der Glukose festgestellt."},
    "24000": {"titel": "Lange niedrig", "text": "Der Glukosewert lag mindestens 25 Minuten zu niedrig."},
    "51001": {"titel": "Pumpenbatterie leer", "text": "Die AAA-Batterie der Pumpe muss sofort gewechselt werden."},
    "51002": {"titel": "Reservoir leer", "text": "Die Pumpe kann kein Insulin mehr abgeben."},
    "51003": {"titel": "Unzulässige Aktion an der Pumpe", "text": "Eine Aktion an der Pumpe wird nicht unterstützt, der Loop wurde ausgeschaltet."},
    "51004": {"titel": "Verschluss", "text": "Das Insulin fließt nicht oder nur eingeschränkt."},
}  # fmt: skip


def _zeit(text: Any) -> datetime.datetime | None:
    try:
        t = datetime.datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=datetime.UTC)


def _iso(t: datetime.datetime) -> str:
    t = t.astimezone(datetime.UTC)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def _schluessel(k: str, e: dict[str, Any]) -> str:
    """Das DBLG1 beginnt seine Meldungsnummern manchmal neu – bei Alarmen gehört deshalb die Zeit dazu."""
    return f"{k}|{e['t']}" if e["k"] == "alarm" else k


def mischen(
    alt: dict[str, Any],
    neu: dict[str, Any],
    zeiten: list[list[str]],
    geraet: dict[str, Any],
    jetzt: str,
) -> dict[str, Any]:
    """Neue Einträge übernehmen. ``zeiten``: vollständig gelieferte Tage [von, bis) – dort fällt Gelöschtes weg."""
    passend = {
        _schluessel(k, e): e for k, e in neu.items() if isinstance(e, dict) and e.get("k") in ARTEN and e.get("t")
    }

    def ersetzt(schluessel: str, e: dict[str, Any]) -> bool:
        if e.get("k") == "alarm" and "|" not in schluessel:
            return True  # Fassung 3.2.0: Schlüssel ohne Zeit
        if e.get("k") == "transmitter" or schluessel in passend:
            return False
        return any(von <= str(e["t"]) < bis for von, bis in zeiten)

    erg = {k: e for k, e in alt.items() if not ersetzt(k, e)}
    for k, e in passend.items():
        erg[k] = {n: w for n, w in e.items() if not n.startswith("_") and n != "ids"}
    _transmitter(erg, geraet, jetzt)
    return erg


def _transmitter(erg: dict[str, Any], geraet: dict[str, Any], jetzt: str) -> None:
    """Neue Transmitter-Kennung → Wechsel merken."""
    kennung = str(geraet.get("transmitter_id") or "").strip()
    if not kennung:
        return
    ende = geraet.get("transmitter_ende")
    bekannt = sorted((e for e in erg.values() if e["k"] == "transmitter"), key=lambda e: str(e["t"]))
    if bekannt and bekannt[-1].get("id") == kennung:
        return
    starts = [t for t in (_zeit(e["t"]) for e in erg.values() if e["k"] == "warmup") if t]
    t_jetzt = _zeit(jetzt) or datetime.datetime.now(datetime.UTC)
    if bekannt:  # Kennung wird stündlich gelesen: Der Wechsel gehört zum Sensorstart kurz davor
        nah = [t for t in starts if datetime.timedelta(0) <= t_jetzt - t <= datetime.timedelta(hours=6)]
        t, geschaetzt = (max(nah), False) if nah else (t_jetzt, True)
    else:
        t_ende = _zeit(ende)
        if t_ende is None:
            t, geschaetzt = t_jetzt, True
        else:
            t, geschaetzt = min(t_ende - datetime.timedelta(days=TRANSMITTER_TAGE), t_jetzt), True
    erg["transmitter-" + kennung] = {
        "k": "transmitter", "t": _iso(t), "id": kennung, "ende": ende, "geschaetzt": geschaetzt,
    }  # fmt: skip


def _aenderungen(ein: dict[str, Any], namen: dict[str, Any]) -> list[dict[str, Any]]:
    """Einstellungsänderungen aus Historie und laufenden Daten, jede nur einmal (Abstand der Quellen bis 15 min)."""
    roh = list((ein.get("einstellungen") or {}).get("historie") or []) + list(ein.get("aenderungen") or [])
    aus: list[dict[str, Any]] = []
    gesehen: dict[tuple[str, str, str], list[datetime.datetime]] = {}
    for h in sorted(roh, key=lambda x: str(x.get("zeit") or "")):
        t = _zeit(h.get("zeit"))
        if t is None or not h.get("name"):
            continue
        schl = (str(h["name"]), _zahltext(h.get("alt")), _zahltext(h.get("neu")))
        if any(abs((t - v).total_seconds()) <= 900 for v in gesehen.get(schl, [])):
            continue
        gesehen.setdefault(schl, []).append(t)
        info = namen.get(schl[0]) or {}
        einheit = info.get("einheit") or {"U": "IE"}.get(str(h.get("einheit")), str(h.get("einheit") or ""))
        aus.append(
            {"id": f"einst-{schl[0]}-{int(t.timestamp())}", "k": "einstellung", "t": _iso(t),
             "name": info.get("name") or schl[0], "alt": schl[1], "neu": schl[2], "einheit": einheit}
        )  # fmt: skip
    return aus


def _zahltext(v: Any) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return "" if v is None else str(v)
    return str(round(f)) if abs(f - round(f)) < 1e-9 else f"{f:g}".replace(".", ",")


def liste(
    archiv: dict[str, Any], ein: dict[str, Any], namen: dict[str, Any], tage: int, jetzt: str
) -> list[dict[str, Any]]:
    """Alle Einträge, neueste zuerst; ``tage`` > 0 begrenzt den Zeitraum."""
    alle = [dict(e, id=k, **({"kennung": e["id"]} if e.get("id") else {})) for k, e in archiv.items()]
    alle += _aenderungen(ein, namen)
    if tage > 0:
        ab = _iso((_zeit(jetzt) or datetime.datetime.now(datetime.UTC)) - datetime.timedelta(days=tage))
        alle = [e for e in alle if str(e["t"]) >= ab]
    return sorted(alle, key=lambda e: str(e["t"]), reverse=True)

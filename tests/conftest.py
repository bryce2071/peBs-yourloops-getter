"""Gemeinsame Hilfen: Attrappen laden, Home Assistant und YourLoops/Nightscout nachbauen, Integration einrichten."""

from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime, timedelta
import inspect
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import daten  # noqa: E402
import ha_attrappe  # noqa: E402

ha_attrappe.installieren()

from custom_components.yourloops import netz  # noqa: E402

DATA = {"email": "hilfe@example.org", "passwort": "geheim-1"}
OPTIONEN: dict[str, Any] = {
    "benachrichtigen": ["mobile_app_handy"],
    "dashboard": "/lovelace/yourloops",
    "nightscout_url": "https://ns.example.org",
    "nightscout_token": "yourloops-abc123",
    "nightscout_aktiv": True,
}


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem: pytest.Function) -> bool | None:
    """async-Tests ohne Zusatzpaket: jeweils in einer eigenen Ereignisschleife ausführen."""
    if inspect.iscoroutinefunction(pyfuncitem.obj):
        argumente = {name: pyfuncitem.funcargs[name] for name in pyfuncitem._fixtureinfo.argnames}
        asyncio.run(pyfuncitem.obj(**argumente))
        return True
    return None


def jwt(sub: str = "auth0|hilfe1") -> str:
    def teil(d: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")

    return teil({"alg": "RS256"}) + "." + teil({"sub": sub}) + ".signatur"


def token(gueltig_s: float = 3600, refresh: str = "r1") -> dict[str, Any]:
    return {
        "access_token": jwt(),
        "refresh_token": refresh,
        "ablauf": time.time() + gueltig_s,
        "laufzeit_s": 86400,
        "scope": "openid",
        "erneuert": time.time(),
    }


class FakeNetz:
    """YourLoops (Auth0, API) und Nightscout: merkt sich Aufrufe, liefert Testdaten."""

    def __init__(self) -> None:
        self.aufrufe: list[tuple[str, ...]] = []
        self.auth_antworten: list[dict[str, Any]] = []
        self.ns_docs: list[dict[str, Any]] = []
        self.ns_status = 200
        self.datenbeginn = ha_attrappe.UHR.utcnow() - timedelta(days=3)
        self.ende: datetime | None = None  # bis wann Daten da sind (Standard: jetzt, auf 5 min abgerundet)
        self.patienten_status = 200

    def daten_ende(self) -> datetime:
        if self.ende is not None:
            return self.ende
        jetzt = ha_attrappe.UHR.utcnow()
        return jetzt.replace(minute=jetzt.minute - jetzt.minute % 5, second=0, microsecond=0)

    def auth(self, aktion: str, a: dict[str, Any], k: dict[str, Any]) -> dict[str, Any]:
        self.aufrufe.append(("auth", aktion))
        if self.auth_antworten:
            return self.auth_antworten.pop(0)
        if aktion == "erneuern":
            return {"ergebnis": "ok", "token": token(refresh=a["refresh_token"] + "+")}
        return {"ergebnis": "unerwartet", "text": "keine Testantwort"}

    def api_get(
        self, token_: str, pfad: str, params: dict[str, Any] | None, spur: str, k: dict[str, Any]
    ) -> dict[str, Any]:
        self.aufrufe.append(("api", pfad, json.dumps(params or {}, sort_keys=True)))
        assert spur, "x-tidepool-trace-session fehlt"
        if pfad.endswith("/patients-info"):
            assert "/caregivers/hilfe1/" in pfad
            if self.patienten_status != 200:
                return {"status": self.patienten_status, "text": "nein"}
            return {"status": 200, "daten": daten.patienten(self.datenbeginn)}
        if pfad.startswith("/data/v2/range/"):
            return {"status": 200, "daten": [daten.iso(self.datenbeginn), daten.iso(self.daten_ende())]}
        if pfad.startswith("/data/v2/all/"):
            start = datetime.fromisoformat(params["startDate"].replace("Z", "+00:00"))
            ende = min(datetime.fromisoformat(params["endDate"].replace("Z", "+00:00")), self.daten_ende())
            start = max(start, self.datenbeginn)
            return {
                "status": 200,
                "daten": daten.rohdaten(start, ende, mit_geraet=params.get("withPumpSettings") == "true"),
            }
        return {"status": 404, "text": "unbekannt"}

    def ns(self, basis: str, token_: str, methode: str, pfad: str, inhalt: Any = None) -> dict[str, Any]:
        self.aufrufe.append(("ns", methode, pfad))
        if pfad == "/api/v1/verifyauth":
            return {"status": 200, "daten": {"message": {"canWrite": True}}}
        if pfad == "/api/v1/treatments" and methode == "POST":
            if self.ns_status == 200:
                self.ns_docs.extend(inhalt)
            return {"status": self.ns_status, "daten": [] if self.ns_status == 200 else None, "text": ""}
        return {"status": 404, "daten": None, "text": ""}

    def anzahl(self, art: str, wert: str | None = None) -> int:
        return len([a for a in self.aufrufe if a[0] == art and (wert is None or wert in a[1])])


@pytest.fixture(autouse=True)
def _zuruecksetzen() -> None:
    ha_attrappe.UHR.stellen(datetime(2026, 11, 25, 10, 0, tzinfo=ha_attrappe.ZEITZONE))
    ha_attrappe.RestoreDaten.last_states = {}


@pytest.fixture
def netz_attrappe(monkeypatch: pytest.MonkeyPatch) -> FakeNetz:
    fake = FakeNetz()
    monkeypatch.setattr(netz, "auth", fake.auth)
    monkeypatch.setattr(netz, "api_get", fake.api_get)
    monkeypatch.setattr(netz, "ns", fake.ns)
    return fake


@pytest.fixture
def hass(tmp_path: Path) -> ha_attrappe.FakeHass:
    return ha_attrappe.FakeHass(str(tmp_path))


def datei_schreiben(hass: ha_attrappe.FakeHass, name: str, inhalt: Any) -> str:
    pfad = hass.config.path("yourloops", name)
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as datei:
        datei.write(inhalt if isinstance(inhalt, str) else json.dumps(inhalt, ensure_ascii=False))
    return pfad


def datei_lesen(hass: ha_attrappe.FakeHass, name: str, standard: Any = None) -> Any:
    try:
        with open(hass.config.path("yourloops", name), encoding="utf-8") as datei:
            return json.load(datei)
    except FileNotFoundError:
        return standard


async def einrichten(
    hass: ha_attrappe.FakeHass, data: dict[str, Any] | None = None, **optionen: Any
) -> ha_attrappe.ConfigEntry:
    """Integration wie Home Assistant einrichten und starten (ohne den Abruf nach 30 s)."""
    from custom_components import yourloops  # noqa: PLC0415

    if not hass.services.registriert:
        assert await yourloops.async_setup(hass, {}) is True
    entry = ha_attrappe.ConfigEntry(hass, dict(DATA if data is None else data), {**OPTIONEN, **optionen})
    hass.config_entries.liste.append(entry)
    assert await yourloops.async_setup_entry(hass, entry) is True
    entry.state = ha_attrappe.ConfigEntryState.LOADED
    await hass.warten()
    return entry


async def dienst(hass: ha_attrappe.FakeHass, name: str, /, **werte: Any) -> Any:
    antwort = await hass.services.async_call("yourloops", name, werte, blocking=True, return_response=True)
    await hass.warten()
    return antwort


def zustand(hass: ha_attrappe.FakeHass, entity_id: str) -> ha_attrappe.State:
    z = hass.states.get(entity_id)
    assert z is not None, entity_id
    return z


def push(hass: ha_attrappe.FakeHass) -> list[dict[str, Any]]:
    return hass.services.gefiltert("notify")


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)

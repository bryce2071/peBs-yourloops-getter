"""API-förmige Testdaten wie von YourLoops (/data/v2/all, patients-info) – frei erfunden."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any


def iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def patienten(beginn: datetime) -> list[dict[str, Any]]:
    return [
        {
            "userid": "patient1",
            "invitationStatus": "accepted",
            "settings": {"a1c": {"value": "6.9", "date": "2026-10-01"}},
            "medicalData": {"range": {"startDate": iso(beginn)}},
            "monitoringAlertsParameters": {"lowBg": 70, "highBg": 180, "hypoThreshold": 5, "hyperThreshold": 15},
            "glycemiaIndicators": {},
        }
    ]


def _im_bereich(t: datetime, start: datetime, ende: datetime) -> bool:
    return start <= t < ende


def rohdaten(start: datetime, ende: datetime, mit_geraet: bool = False) -> dict[str, Any]:
    """Glukose und Basal alle 5 min, ein Mahlzeitenbolus, ein automatischer Bolus, Reservoirwechsel, Alarm."""
    erst = start.replace(second=0, microsecond=0)
    erst += timedelta(minutes=(5 - erst.minute % 5) % 5)
    cbg: list[dict[str, Any]] = []
    basal: list[dict[str, Any]] = []
    t = erst
    i = 0
    while t < ende:
        cbg.append({"type": "cbg", "normalTime": iso(t), "value": 100 + (i % 24) * 5, "units": "mg/dL"})
        basal.append(
            {"type": "basal", "normalTime": iso(t), "rate": 1.2, "duration": 300000, "deliveryType": "automated"}
        )
        t += timedelta(minutes=5)
        i += 1
    # feste Ereignisse, gerechnet vom Datenende des Tages (damit sie bei jedem Abruf gleich liegen)
    tag0 = ende.replace(minute=0, second=0, microsecond=0)
    mahlzeit = tag0 - timedelta(hours=2)
    auto = tag0 - timedelta(minutes=30)
    wechsel = tag0 - timedelta(hours=30)
    daten: dict[str, Any] = {
        "cbg": cbg,
        "basal": basal,
        "bolus": [],
        "wizards": [],
        "meals": [],
        "alarmEvents": [],
        "reservoirChanges": [],
        "primes": [],
        "warmUps": [],
        "physicalActivities": [],
        "smbg": [],
        "zenModes": [],
        "confidentialModes": [],
        "nightModes": [],
        "energySavingModes": [],
        "eatingShortlyEvents": [],
        "flushes": [],
        "iob": [],
        "messages": [],
        "deviceParametersChanges": [],
        "deviceSecurityBasalsChanges": [],
        "pumpSettings": [],
    }
    if _im_bereich(mahlzeit, start, ende):
        daten["bolus"].append(
            {
                "type": "bolus",
                "id": "b-mahl",
                "normalTime": iso(mahlzeit),
                "normal": 4.0,
                "prescriptor": "hybrid",
                "insulinOnBoard": 5.2,
            }
        )
        daten["wizards"].append(
            {
                "type": "wizard",
                "normalTime": iso(mahlzeit),
                "carbInput": 40,
                "bolusIds": ["b-mahl"],
                "inputMeal": {"fat": "no"},
                "recommended": {"net": 4.0},
            }
        )
    if _im_bereich(auto, start, ende):
        daten["bolus"].append(
            {
                "type": "bolus",
                "id": "b-auto",
                "normalTime": iso(auto),
                "normal": 0.5,
                "prescriptor": "auto",
                "insulinOnBoard": 3.1,
            }
        )
        daten["alarmEvents"].append(
            {
                "type": "alarmEvent",
                "guid": "a1",
                "normalTime": iso(auto),
                "alarmEventType": "Hyperglycemia",
                "alarm": {"alarmLevel": "alert", "alarmCode": "20102", "ackStatus": "acknowledged"},
            }
        )
    if _im_bereich(wechsel, start, ende):
        daten["reservoirChanges"].append({"type": "reservoirChange", "normalTime": iso(wechsel)})
        daten["primes"].append(
            {
                "type": "prime",
                "normalTime": iso(wechsel + timedelta(minutes=2)),
                "primeTarget": "tubing",
                "volume": 12.0,
            }
        )
        daten["primes"].append(
            {
                "type": "prime",
                "normalTime": iso(wechsel + timedelta(minutes=5)),
                "primeTarget": "cannula",
                "volume": 0.3,
            }
        )
    if mit_geraet:
        daten["pumpSettings"].append(
            {
                "type": "pumpSettings",
                "normalTime": iso(ende - timedelta(minutes=10)),
                "payload": {
                    "parameters": [
                        {
                            "name": "PATIENT_GLYCEMIA_TARGET",
                            "value": "100.0",
                            "unit": "mg/dL",
                            "effectiveDate": iso(start),
                        },
                        {"name": "WEIGHT", "value": "80", "unit": "kg", "effectiveDate": iso(start)},
                        {"name": "INSULIN_TYPE_USED", "value": "2", "unit": "", "effectiveDate": iso(start)},
                    ],
                    "securityBasals": {"rates": [{"start": 0, "rate": 0.8}, {"start": 360, "rate": 1.1}]},
                    "cgm": {
                        "manufacturer": "Sensorfirma",
                        "name": "Sensor X",
                        "expirationDate": iso(ende + timedelta(days=5)),
                        "endOfLifeTransmitterDate": iso(ende + timedelta(days=40)),
                        "transmitterId": "TX0001",
                    },
                    "pump": {"manufacturer": "Pumpenfirma", "product": "Pumpe Y", "swVersion": "1.0"},
                    "device": {"name": "DBLG1", "swVersion": "9.9.9.9-DBLG1-TEST"},
                },
            }
        )
    return daten

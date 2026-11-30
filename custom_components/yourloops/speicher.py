"""Dateien unter <config>/yourloops/ (wie in der Pyscript-Fassung) und Übernahme der Zugangsdaten aus secrets.yaml.

Alle Funktionen blockieren und laufen im Executor. Dateien werden atomar geschrieben (erst .tmp, dann
umbenannt) und sind nur für Home Assistant lesbar (0600).
"""

from __future__ import annotations

import fcntl
import json
import os
from typing import Any


def json_lesen(ordner: str, name: str, standard: Any) -> Any:
    try:
        with open(os.path.join(ordner, name), encoding="utf-8") as datei:
            return json.load(datei)
    except Exception:  # noqa: BLE001 – fehlt oder kaputt: Standard wie in der Pyscript-Fassung
        return standard


def json_schreiben(ordner: str, name: str, daten: Any) -> bool:
    os.makedirs(ordner, exist_ok=True)
    pfad = os.path.join(ordner, name)
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as datei:
        json.dump(daten, datei, ensure_ascii=False, separators=(",", ":"))
    os.chmod(tmp, 0o600)
    os.replace(tmp, pfad)
    return True


def json_loeschen(ordner: str, name: str) -> bool:
    try:
        os.remove(os.path.join(ordner, name))
    except FileNotFoundError:
        pass
    return True


def ereignisse_mischen(ordner: str, neu: dict[str, Any] | None) -> dict[str, Any]:
    """Jüngste Ereignisse je Art in ereignisse.json (gesperrt gegen gleichzeitiges Schreiben)."""
    os.makedirs(ordner, exist_ok=True)
    pfad = os.path.join(ordner, "ereignisse.json")
    with open(os.path.join(ordner, ".sperre"), "a") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX)
        try:
            try:
                with open(pfad, encoding="utf-8") as datei:
                    alt = json.load(datei)
            except Exception:  # noqa: BLE001
                alt = {}
            geaendert = False
            for name, e in (neu or {}).items():
                if (
                    isinstance(e, dict)
                    and e.get("t")
                    and (name not in alt or str(e["t"]) >= str(alt[name].get("t") or ""))
                ):
                    if alt.get(name) != e:
                        alt[name] = e
                        geaendert = True
            if geaendert:
                tmp = pfad + ".tmp"
                with open(tmp, "w", encoding="utf-8") as datei:
                    json.dump(alt, datei, ensure_ascii=False, separators=(",", ":"))
                os.chmod(tmp, 0o600)
                os.replace(tmp, pfad)
            return alt
        finally:
            fcntl.flock(sperre, fcntl.LOCK_UN)


def secrets_lesen(pfad: str) -> dict[str, str]:
    """Zugangsdaten der Pyscript-Fassung aus secrets.yaml (nur für die Übernahme beim Einrichten)."""
    import yaml  # noqa: PLC0415

    class _Lader(yaml.SafeLoader):
        pass

    _Lader.add_multi_constructor("!", lambda loader, suffix, node: None)
    try:
        with open(pfad, encoding="utf-8") as datei:
            d = yaml.load(datei, Loader=_Lader) or {}  # noqa: S506 – SafeLoader mit Platzhalter für !-Tags
    except Exception as err:  # noqa: BLE001
        return {"fehler": "secrets.yaml nicht lesbar: " + type(err).__name__}
    if not isinstance(d, dict):
        return {}

    def _txt(k: str) -> str:
        v = d.get(k)
        return "" if v is None else str(v)

    return {
        "email": _txt("yourloops_email").strip(),
        "passwort": _txt("yourloops_passwort"),
        "ns_token": _txt("nightscout_token").strip(),
        "ns_url": _txt("nightscout_url").strip(),
    }


def pyscript_einstellungen(pfad: str) -> dict[str, Any]:
    """Persönliche Vorgaben der Pyscript-Fassung (Block EINSTELLUNGEN in pyscript/yourloops.py) lesen.

    Nur für die Übernahme beim Einrichten: Benachrichtigungen (MELDEN), Dashboard-Seite (DASHBOARD),
    Nightscout-Adresse (NS_STANDARD) und Nightscout an/aus (NS_AKTIV). Wird nicht ausgeführt, nur gelesen.
    """
    import ast  # noqa: PLC0415

    try:
        with open(pfad, encoding="utf-8") as datei:
            baum = ast.parse(datei.read())
    except (OSError, SyntaxError, ValueError):
        return {}
    werte: dict[str, Any] = {}
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign) and len(knoten.targets) == 1 and isinstance(knoten.targets[0], ast.Name):
            name = knoten.targets[0].id
            if name in ("MELDEN", "DASHBOARD", "NS_STANDARD", "NS_AKTIV"):
                try:
                    werte[name] = ast.literal_eval(knoten.value)
                except ValueError:
                    pass
    return werte

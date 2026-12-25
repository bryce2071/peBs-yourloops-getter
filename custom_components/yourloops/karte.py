"""Liefert die Karten „peBs YourLoops Meldungen“ und „peBs YourLoops Daten“ aus (kein Ressourcen-Eintrag nötig)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import KARTEN, KARTE_URL

ORDNER = Path(__file__).parent / "www"


def _kennungen() -> dict[str, str]:
    """Prüfsumme je Karte: Nach einem Update laden Browser und App sicher die neue Fassung."""
    return {datei: hashlib.sha256((ORDNER / datei).read_bytes()).hexdigest()[:10] for datei in KARTEN}


async def async_registrieren(hass: HomeAssistant) -> None:
    if getattr(hass, "http", None) is None:
        return
    from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415
    from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

    kennungen = await hass.async_add_executor_job(_kennungen)
    await hass.http.async_register_static_paths([StaticPathConfig(KARTE_URL, str(ORDNER), True)])
    for datei, kennung in kennungen.items():
        add_extra_js_url(hass, f"{KARTE_URL}/{datei}?v={kennung}")

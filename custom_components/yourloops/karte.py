"""Liefert die Karte „peBs YourLoops Meldungen“ mit der Integration aus (kein eigener Ressourcen-Eintrag nötig)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import KARTE_DATEI, KARTE_URL

ORDNER = Path(__file__).parent / "www"


def _kennung() -> str:
    """Prüfsumme der Karte: Nach einem Update laden Browser und App sicher die neue Fassung."""
    return hashlib.sha256((ORDNER / KARTE_DATEI).read_bytes()).hexdigest()[:10]


async def async_registrieren(hass: HomeAssistant) -> None:
    if getattr(hass, "http", None) is None:
        return
    from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415
    from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415

    kennung = await hass.async_add_executor_job(_kennung)
    await hass.http.async_register_static_paths([StaticPathConfig(KARTE_URL, str(ORDNER), True)])
    add_extra_js_url(hass, f"{KARTE_URL}/{KARTE_DATEI}?v={kennung}")

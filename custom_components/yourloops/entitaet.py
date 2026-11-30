"""Gemeinsame Grundlage der Entitäten: Wert aus dem Kern, Attribute, Wiederherstellen nach dem Start."""

from __future__ import annotations

import math
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.restore_state import RestoreEntity

from .const import MQTT_PRAEFIX, SIGNAL_WERTE
from .kern import YourLoopsKern

# Attribute, die Home Assistant selbst setzt – beim Wiederherstellen nicht als eigene Attribute übernehmen
HA_ATTRIBUTE = frozenset(
    {
        "friendly_name",
        "icon",
        "entity_picture",
        "unit_of_measurement",
        "device_class",
        "state_class",
        "assumed_state",
        "attribution",
        "supported_features",
        "restored",
        "options",
    }
)


def zahl(wert: Any) -> int | float | None:
    """Zahl wie bei MQTT: Text ohne Punkt → ganze Zahl, sonst Kommazahl; Unsinn → None."""
    if wert is None or isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return wert if math.isfinite(wert) else None
    text = str(wert).strip()
    if not text or text == "None":
        return None
    try:
        if "." not in text and "e" not in text.lower():
            return int(text)
        ergebnis = float(text)
    except ValueError:
        return None
    return ergebnis if math.isfinite(ergebnis) else None


class YourLoopsEntitaet(RestoreEntity):
    """Eine Entität des Geräts „YourLoops (DBLG1)“ – gleiche ID und unique_id-Endung wie bei MQTT."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    # Attribute, die Home Assistant zusätzlich zu HA_ATTRIBUTE selbst setzt (z. B. min/max bei Zahlen)
    _eigene_ha_attribute: frozenset[str] = frozenset()

    def __init__(self, kern: YourLoopsKern, schluessel: str, entity_id: str, beschreibung: dict[str, Any]) -> None:
        self._kern = kern
        self._schluessel = schluessel
        self.entity_id = entity_id
        self._attr_unique_id = MQTT_PRAEFIX + schluessel
        self._attr_name = beschreibung["name"]
        self._attr_icon = beschreibung.get("icon")
        kategorie = beschreibung.get("entity_category")
        if kategorie:
            self._attr_entity_category = EntityCategory(kategorie)
        self._attr_device_info = kern.geraet_info()

    @property
    def _eintrag(self) -> dict[str, Any]:
        return self._kern.werte.get(self._schluessel) or {}

    @property
    def _wert(self) -> Any:
        wert = self._eintrag.get("wert")
        return None if wert is None or wert == "None" else wert

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return dict(self._eintrag.get("attr") or {})

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._schluessel not in self._kern.werte:
            letzter = await self.async_get_last_state()
            if letzter is not None and letzter.state not in ("unknown", "unavailable"):
                attr = {
                    k: v
                    for k, v in dict(letzter.attributes).items()
                    if k not in HA_ATTRIBUTE and k not in self._eigene_ha_attribute
                }
                self._kern.wert_wiederherstellen(
                    self._schluessel, letzter.state, attr, letzter.last_updated.timestamp()
                )
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_WERTE, self._werte_neu))

    @callback
    def _werte_neu(self, schluessel: set[str] | None) -> None:
        if schluessel is None or self._schluessel in schluessel:
            self.async_write_ha_state()

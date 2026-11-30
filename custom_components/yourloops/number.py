"""Eingabefelder für das Reservoir – gleiche Entitäts-IDs wie das frühere MQTT-Gerät.

- ``number.yourloops_reservoir_korrigieren``: zeigt die Schätzung; Eintippen = Wert von der Pumpe jetzt.
- ``number.yourloops_reservoir_fuellmenge``: Füllmenge des laufenden Reservoirs (gilt auch für die nächsten).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .beschreibung import SENSOREN
from .entitaet import YourLoopsEntitaet, zahl
from .kern import YourLoopsKern


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    kern: YourLoopsKern = entry.runtime_data
    async_add_entities(
        YourLoopsZahl(kern, key, entity_id, beschreibung)
        for key, (plattform, entity_id, beschreibung) in SENSOREN.items()
        if plattform == "number"
    )


class YourLoopsZahl(YourLoopsEntitaet, NumberEntity):
    """Eingabefeld; die Eingabe geht an die Reservoir-Rechnung (wie der Dienst yourloops.reservoir)."""

    _eigene_ha_attribute = frozenset({"min", "max", "step", "mode"})

    def __init__(self, kern: YourLoopsKern, schluessel: str, entity_id: str, beschreibung: dict[str, Any]) -> None:
        super().__init__(kern, schluessel, entity_id, beschreibung)
        self._attr_native_unit_of_measurement = beschreibung.get("unit_of_measurement")
        self._attr_native_min_value = float(beschreibung.get("min", 0))
        self._attr_native_max_value = float(beschreibung.get("max", 300))
        self._attr_native_step = float(beschreibung.get("step", 1))
        self._attr_mode = NumberMode(beschreibung.get("mode", "box"))

    @property
    def native_value(self) -> float | None:
        return zahl(self._wert)  # ganze Zahl bleibt ganz (Zustand „123“ wie bei MQTT, nicht „123.0“)

    async def async_set_native_value(self, value: float) -> None:
        if self._schluessel == "reservoir_korrektur":
            await self._kern.reservoir_eintragen(fuellstand=value, quelle="Dashboard")
        else:
            await self._kern.reservoir_eintragen(fuellmenge=value, quelle="Dashboard")

"""Binärsensoren (Loop aktiv, Modi, Sport, Aufwärmen) – gleiche Entitäts-IDs wie das frühere MQTT-Gerät."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .beschreibung import SENSOREN
from .entitaet import YourLoopsEntitaet
from .kern import YourLoopsKern


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    kern: YourLoopsKern = entry.runtime_data
    async_add_entities(
        YourLoopsBinaersensor(kern, key, entity_id, beschreibung)
        for key, (plattform, entity_id, beschreibung) in SENSOREN.items()
        if plattform == "binary_sensor"
    )


class YourLoopsBinaersensor(YourLoopsEntitaet, BinarySensorEntity):
    """An/aus wie bei MQTT („ON“/„OFF“)."""

    def __init__(self, kern: YourLoopsKern, schluessel: str, entity_id: str, beschreibung: dict[str, Any]) -> None:
        super().__init__(kern, schluessel, entity_id, beschreibung)
        klasse = beschreibung.get("device_class")
        self._attr_device_class = BinarySensorDeviceClass(klasse) if klasse else None

    @property
    def is_on(self) -> bool | None:
        wert = self._wert
        if wert is None:
            return None
        text = str(wert).strip().lower()
        if text in ("on", "true", "1"):
            return True
        if text in ("off", "false", "0"):
            return False
        return None

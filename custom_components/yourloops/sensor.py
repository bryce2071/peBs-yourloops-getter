"""Sensoren des Geräts „YourLoops (DBLG1)“ – gleiche Entitäts-IDs wie das frühere MQTT-Gerät.

Feste Sensoren aus ``beschreibung.SENSOREN``; die Therapie-Parameter (``sensor.yourloops_einstellung_<name>``)
entstehen, sobald YourLoops sie liefert. ``sensor.yourloops_status`` zeigt Anmeldung und letzten Abruf.
"""

from __future__ import annotations

from collections.abc import Callable
import time
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from .beschreibung import SENSOREN
from .const import SIGNAL_PARAMETER, SIGNAL_WERTE
from .entitaet import HA_ATTRIBUTE, YourLoopsEntitaet, zahl
from .kern import YourLoopsKern


def parameter_beschreibung(e: dict[str, Any]) -> dict[str, Any]:
    """Wie die Discovery der Parameter in der Pyscript-Fassung."""
    b: dict[str, Any] = {
        "name": e["name"],
        "icon": e.get("icon") or "mdi:tune-variant",
        "entity_category": "diagnostic",
    }
    if e.get("einheit"):
        b["unit_of_measurement"] = e["einheit"]
        if e.get("dc"):
            b["device_class"] = e["dc"]
    return b


def parameter_entity_id(key: str) -> str:
    return "sensor.yourloops_" + key.replace("einst_", "einstellung_", 1)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    kern: YourLoopsKern = entry.runtime_data
    angelegt: set[str] = set()
    entitaeten: list[SensorEntity] = []
    for key, (plattform, entity_id, beschreibung) in SENSOREN.items():
        if plattform != "sensor":
            continue
        entitaeten.append(
            StatusSensor(kern, key, entity_id, beschreibung)
            if key == "status"
            else YourLoopsSensor(kern, key, entity_id, beschreibung)
        )
        angelegt.add(key)

    def _parameter(schluessel: list[str]) -> list[SensorEntity]:
        neu: list[SensorEntity] = []
        for key in schluessel:
            e = kern.parameter.get(key)
            if not e or key in angelegt:
                continue
            angelegt.add(key)
            neu.append(YourLoopsSensor(kern, key, parameter_entity_id(key), parameter_beschreibung(e)))
        return neu

    entitaeten.extend(_parameter(sorted(kern.parameter)))
    async_add_entities(entitaeten)

    @callback
    def _neue_parameter(schluessel: list[str]) -> None:
        neu = _parameter(schluessel)
        if neu:
            async_add_entities(neu)

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_PARAMETER, _neue_parameter))


class YourLoopsSensor(YourLoopsEntitaet, SensorEntity):
    """Messwert, Zeitpunkt oder Text aus YourLoops."""

    def __init__(self, kern: YourLoopsKern, schluessel: str, entity_id: str, beschreibung: dict[str, Any]) -> None:
        super().__init__(kern, schluessel, entity_id, beschreibung)
        einheit = beschreibung.get("unit_of_measurement")
        klasse = beschreibung.get("device_class")
        zustand = beschreibung.get("state_class")
        self._attr_native_unit_of_measurement = einheit
        self._attr_device_class = SensorDeviceClass(klasse) if klasse else None
        self._attr_state_class = SensorStateClass(zustand) if zustand else None
        if beschreibung.get("suggested_display_precision") is not None:
            self._attr_suggested_display_precision = beschreibung["suggested_display_precision"]
        self._zeitpunkt = klasse == "timestamp"
        self._zahl = not self._zeitpunkt and bool(einheit or zustand or klasse)
        self._gueltig_s: float | None = beschreibung.get("expire_after")
        self._ablauf_abbrechen: Callable[[], None] | None = None

    @property
    def native_value(self) -> Any:
        wert = self._wert
        if wert is None:
            return None
        if self._zeitpunkt:
            return dt_util.parse_datetime(str(wert))
        if self._zahl:
            return zahl(wert)
        if isinstance(wert, (int, float)) and not isinstance(wert, bool):
            return wert
        return str(wert)[:255]

    @property
    def available(self) -> bool:
        if self._gueltig_s:
            seit = self._eintrag.get("seit")
            if seit is None or time.time() - float(seit) > self._gueltig_s:
                return False
        return True

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._gueltig_s:
            self.async_on_remove(self._ablauf_stoppen)
            self._ablauf_planen()

    @callback
    def _werte_neu(self, schluessel: set[str] | None) -> None:
        if schluessel is None or self._schluessel in schluessel:
            if self._gueltig_s:
                self._ablauf_planen()
            self.async_write_ha_state()

    @callback
    def _ablauf_stoppen(self) -> None:
        if self._ablauf_abbrechen is not None:
            self._ablauf_abbrechen()
            self._ablauf_abbrechen = None

    @callback
    def _ablauf_planen(self) -> None:
        """Wie expire_after bei MQTT: ohne neue Werte nach der Frist „nicht verfügbar“."""
        self._ablauf_stoppen()
        seit = self._eintrag.get("seit")
        if seit is None or not self._gueltig_s:
            return
        rest = float(seit) + self._gueltig_s - time.time()
        if rest > 0:
            self._ablauf_abbrechen = async_call_later(self.hass, rest + 1, self._abgelaufen)

    @callback
    def _abgelaufen(self, _jetzt: Any) -> None:
        self._ablauf_abbrechen = None
        self.async_write_ha_state()


class StatusSensor(YourLoopsEntitaet, SensorEntity):
    """Zustand der Verbindung (ok, code_noetig, anmeldung_fehlgeschlagen …) mit Details als Attribute."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> Any:
        return self._kern.status_wert

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return dict(self._kern.status_attr)

    async def async_added_to_hass(self) -> None:
        letzter = await self.async_get_last_state()
        if letzter is not None and letzter.state not in ("unknown", "unavailable"):
            self._kern.status_wiederherstellen(
                letzter.state, {k: v for k, v in dict(letzter.attributes).items() if k not in HA_ATTRIBUTE}
            )
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_WERTE, self._werte_neu))

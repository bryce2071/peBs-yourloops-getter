"""YourLoops (DBLG1) – Daten aus YourLoops (Diabeloop) in Home Assistant und optional nach Nightscout.

Holt die DBLG1-Daten über ein eigenes Hilfsperson-Konto (inoffiziell, über dieselbe Schnittstelle wie die
Web-App app.your-loops.com) alle 5 Minuten: aktuelle Werte, Summen für heute, Statistik heute/7/14 Tage,
Wechsel und Modi, Therapie-Einstellungen, geschätzter Reservoir-Füllstand und die Tageswerte seit Datenbeginn
als Langzeitstatistik (``yourloops:<name>``). Nur zur Anzeige und Auswertung – Therapieentscheidungen trifft
weiter das DBLG1.

Übernahme aus der früheren Pyscript-Fassung (pyscript/yourloops.py mit MQTT-Gerät): Solange die Pyscript-Datei
läuft, wartet die Integration. Danach löst sie das MQTT-Gerät „YourLoops (DBLG1)“ ab – dieselben Entitäts-IDs,
Verlauf und Statistik bleiben – und nutzt die vorhandenen Dateien in <config>/yourloops/ weiter.
"""

from __future__ import annotations

import asyncio
import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from .beschreibung import SENSOREN
from .const import DATEN_MAX_STUNDEN, DIENSTE, DOMAIN, GERAET_ID, MQTT_PRAEFIX, PYSCRIPT_DIENST
from .kern import YourLoopsKern, geraet_suchen

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_ZAHL_ODER_TEXT = vol.Any(vol.Coerce(float), cv.string)
SCHEMAS = {
    "abrufen": vol.Schema(
        {
            vol.Optional("probelauf", default=False): cv.boolean,
            vol.Optional("token_erneuern", default=False): cv.boolean,
            vol.Optional("rueckblick_neu", default=False): cv.boolean,
        }
    ),
    "reservoir": vol.Schema(
        {
            vol.Optional("fuellstand"): _ZAHL_ODER_TEXT,
            vol.Optional("fuellmenge"): _ZAHL_ODER_TEXT,
            vol.Optional("zeit"): cv.string,
        }
    ),
    "anmelden": vol.Schema({}),
    "code": vol.Schema({vol.Required("code"): cv.string}),
    "daten": vol.Schema(
        {
            vol.Optional("stunden", default=30): vol.All(vol.Coerce(float), vol.Range(min=0.5, max=DATEN_MAX_STUNDEN)),
            vol.Optional("arten"): vol.All(cv.ensure_list, [cv.string]),
        }
    ),
}

type YourLoopsConfigEntry = ConfigEntry[YourLoopsKern]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dienste einmalig anmelden (sie greifen auf den geladenen Eintrag zu)."""

    async def _ausfuehren(call: ServiceCall) -> ServiceResponse:
        kern: YourLoopsKern | None = None
        for eintrag in hass.config_entries.async_entries(DOMAIN):
            if eintrag.state is ConfigEntryState.LOADED:
                kern = eintrag.runtime_data
        if kern is None:
            raise ServiceValidationError("YourLoops ist nicht eingerichtet oder noch nicht geladen.")
        return await kern.async_dienst(call.service, dict(call.data))

    for name in DIENSTE:
        hass.services.async_register(
            DOMAIN, name, _ausfuehren, schema=SCHEMAS[name], supports_response=SupportsResponse.OPTIONAL
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: YourLoopsConfigEntry) -> bool:
    """Pyscript-Fassung abwarten, MQTT-Gerät ablösen, Entitäten anlegen, Abruf starten."""
    if hass.services.has_service(*PYSCRIPT_DIENST):
        raise ConfigEntryNotReady(
            "Die Pyscript-Fassung (pyscript/yourloops.py) läuft noch – bitte die Datei löschen, dann geht es weiter."
        )
    kern = YourLoopsKern(hass, entry)
    entry.async_on_unload(kern.async_stop)
    await kern.async_vorbereiten()
    await mqtt_geraet_abloesen(hass, kern)
    entry.runtime_data = kern
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await kern.async_start()
    entry.async_on_unload(entry.add_update_listener(_optionen_geaendert))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: YourLoopsConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _optionen_geaendert(hass: HomeAssistant, entry: YourLoopsConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def mqtt_geraet_abloesen(hass: HomeAssistant, kern: YourLoopsKern) -> int:
    """Das MQTT-Gerät der Pyscript-Fassung entfernen, damit die Entitäts-IDs frei werden.

    Entfernt die Registry-Einträge (Plattform mqtt, unique_id yourloops_…) und das Gerät und leert die
    gespeicherten (retained) MQTT-Nachrichten der Pyscript-Fassung – sonst entstünde das Gerät beim nächsten
    Start wieder. Verlauf und Statistik hängen an der Entitäts-ID und bleiben. Gibt die Zahl der Entitäten zurück.
    """
    register = er.async_get(hass)
    alte = [
        e
        for e in list(register.entities.values())
        if e.platform == "mqtt" and str(e.unique_id or "").startswith(MQTT_PRAEFIX)
    ]
    geraete = dr.async_get(hass)
    geraet = geraet_suchen(geraete, ("mqtt", GERAET_ID))
    if not alte and geraet is None:
        return 0
    _LOGGER.info("YourLoops: löse das MQTT-Gerät der Pyscript-Fassung ab (%s Entitäten)", len(alte))
    themen: dict[str, str] = {}  # Schlüssel → Plattform
    for key, (plattform, _eid, _b) in SENSOREN.items():
        themen[key] = plattform
    for key in kern.parameter:
        themen[key] = "sensor"
    entity_ids = []
    for e in alte:
        key = str(e.unique_id)[len(MQTT_PRAEFIX) :]
        themen.setdefault(key, e.domain)
        entity_ids.append(e.entity_id)
        if register.async_get(e.entity_id) is not None:
            register.async_remove(e.entity_id)
    geraet = geraet_suchen(geraete, ("mqtt", GERAET_ID))
    if geraet is not None:
        geraete.async_remove_device(geraet.id)
    if hass.services.has_service("mqtt", "publish"):
        for key, plattform in themen.items():
            for thema in (
                f"homeassistant/{plattform}/yourloops/{key}/config",
                f"yourloops/{key}/state",
                f"yourloops/{key}/attr",
            ):
                try:
                    await hass.services.async_call(
                        "mqtt", "publish", {"topic": thema, "payload": "", "retain": True}, blocking=True
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning("YourLoops: MQTT-Thema %s nicht geleert: %s", thema, err)
    # Warten, bis die alten Entitäten weg sind (Home Assistant entfernt sie im Hintergrund)
    for _ in range(40):
        if all(hass.states.get(eid) is None for eid in entity_ids):
            break
        await asyncio.sleep(0.25)
    for eid in entity_ids:
        if hass.states.get(eid) is not None and register.async_get(eid) is None:
            hass.states.async_remove(eid)
    return len(alte)

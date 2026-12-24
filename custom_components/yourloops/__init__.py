"""YourLoops (DBLG1) – Daten aus YourLoops (Diabeloop) in Home Assistant und optional nach Nightscout.

Holt die DBLG1-Daten über ein eigenes Hilfsperson-Konto (inoffiziell, über dieselbe Schnittstelle wie die
Web-App app.your-loops.com) alle 5 Minuten: aktuelle Werte, Summen für heute, Statistik heute/7/14 Tage,
Wechsel und Modi, Therapie-Einstellungen, geschätzter Reservoir-Füllstand und die Tageswerte seit Datenbeginn
als Langzeitstatistik (``yourloops:<name>``). Nur zur Anzeige und Auswertung – Therapieentscheidungen trifft
weiter das DBLG1.

Übernahme aus der früheren Pyscript-Fassung (pyscript/yourloops.py): Solange die Pyscript-Datei läuft, wartet
die Integration; die vorhandenen Dateien in <config>/yourloops/ nutzt sie weiter. Das MQTT-Gerät der
Pyscript-Fassung hat sie bis Version 3.1.0 selbst abgelöst (siehe README).
"""

from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import karte
from .const import DATEN_MAX_STUNDEN, DIENSTE, DOMAIN, PYSCRIPT_DIENST
from .kern import YourLoopsKern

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
    "meldungen": vol.Schema(
        {vol.Optional("tage", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=3650))}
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
    await karte.async_registrieren(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: YourLoopsConfigEntry) -> bool:
    """Pyscript-Fassung abwarten, Entitäten anlegen, Abruf starten."""
    if hass.services.has_service(*PYSCRIPT_DIENST):
        raise ConfigEntryNotReady(
            "Die Pyscript-Fassung (pyscript/yourloops.py) läuft noch – bitte die Datei löschen, dann geht es weiter."
        )
    kern = YourLoopsKern(hass, entry)
    entry.async_on_unload(kern.async_stop)
    await kern.async_vorbereiten()
    entry.runtime_data = kern
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await kern.async_start()
    entry.async_on_unload(entry.add_update_listener(_optionen_geaendert))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: YourLoopsConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _optionen_geaendert(hass: HomeAssistant, entry: YourLoopsConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

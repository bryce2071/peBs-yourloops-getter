"""Attrappen der benötigten Home-Assistant-Schnittstellen für Tests ohne Home Assistant.

Nachgebildet ist nur, was die Integration nutzt – so lassen sich Ablauf, Fehlerfälle, Entitäten und
Einrichtungsseiten durchspielen. Ob die echte Home-Assistant-API genau so aussieht, prüfen diese Tests nicht.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import copy
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import Enum, StrEnum
import inspect
import os
import sys
import types
from typing import Any
from zoneinfo import ZoneInfo

ZEITZONE = ZoneInfo("Europe/Berlin")


class Uhr:
    """Von den Tests gesteuerte Uhr (für dt_util)."""

    def __init__(self) -> None:
        self.jetzt = datetime(2026, 11, 25, 10, 0, tzinfo=ZEITZONE)

    def utcnow(self) -> datetime:
        return self.jetzt.astimezone(UTC)

    def now(self) -> datetime:
        return self.jetzt.astimezone(ZEITZONE)

    def stellen(self, wert: datetime) -> None:
        self.jetzt = wert

    def vor(self, **dauer: float) -> None:
        self.jetzt += timedelta(**dauer)


UHR = Uhr()


def _modul(name: str, **inhalt: Any) -> types.ModuleType:
    modul = sys.modules.get(name) or types.ModuleType(name)
    for schluessel, wert in inhalt.items():
        setattr(modul, schluessel, wert)
    sys.modules[name] = modul
    if "." in name:
        eltern, _, kurz = name.rpartition(".")
        setattr(_modul(eltern), kurz, modul)
    else:
        modul.__path__ = []  # type: ignore[attr-defined]
    return modul


# ---------------------------------------------------------------- voluptuous


class Invalid(Exception):
    pass


class Marker:
    def __init__(self, schema: str, default: Any = None, description: Any = None) -> None:
        self.schema = schema
        self.default = default
        self.description = description

    def __hash__(self) -> int:
        return hash(self.schema)

    def __eq__(self, anderes: object) -> bool:
        return str(anderes) == self.schema if not isinstance(anderes, Marker) else anderes.schema == self.schema

    def __str__(self) -> str:
        return self.schema


class Required(Marker):
    pass


class Optional(Marker):
    pass


class Schema:
    def __init__(self, schema: dict[Any, Any], extra: Any = None) -> None:
        self.schema = schema
        self.extra = extra

    def __call__(self, daten: Any) -> Any:
        return daten


def Any_(*_: Any, **__: Any) -> Any:  # noqa: N802
    return "any"


def Coerce(typ: Any) -> Any:  # noqa: N802
    return typ


def All(*_: Any, **__: Any) -> Any:  # noqa: N802
    return "all"


def Range(*_: Any, **__: Any) -> Any:  # noqa: N802
    return "range"


# ---------------------------------------------------------------- core


def callback(funktion: Callable[..., Any]) -> Callable[..., Any]:
    return funktion


class SupportsResponse(StrEnum):
    NONE = "none"
    OPTIONAL = "optional"
    ONLY = "only"


class HomeAssistantError(Exception):
    pass


class ServiceValidationError(HomeAssistantError):
    pass


class ConfigEntryNotReady(HomeAssistantError):
    pass


@dataclass
class State:
    entity_id: str
    state: str
    attributes: dict[str, Any] = field(default_factory=dict)
    last_updated: datetime = field(default_factory=UHR.utcnow)


@dataclass
class Event:
    event_type: str
    data: dict[str, Any] = field(default_factory=dict)


class Zustaende:
    def __init__(self) -> None:
        self._werte: dict[str, State] = {}

    def get(self, entity_id: str) -> State | None:
        return self._werte.get(entity_id)

    def setzen(self, entity_id: str, wert: Any, attribute: dict[str, Any] | None = None) -> None:
        self._werte[entity_id] = State(entity_id, "unknown" if wert is None else str(wert), dict(attribute or {}))

    def async_all(self, domain: str | None = None) -> list[State]:
        return [s for eid, s in self._werte.items() if domain is None or eid.split(".")[0] == domain]

    def async_remove(self, entity_id: str) -> bool:
        return self._werte.pop(entity_id, None) is not None


@dataclass
class ServiceCall:
    domain: str
    service: str
    data: dict[str, Any]


class Dienste:
    def __init__(self, hass: FakeHass) -> None:
        self._hass = hass
        self.aufrufe: list[tuple[str, str, dict[str, Any]]] = []
        self.fehler: dict[tuple[str, str], Exception] = {}
        self.registriert: dict[tuple[str, str], tuple[Callable[..., Any], Any, Any]] = {}
        self.vorhanden: set[tuple[str, str]] = {
            ("notify", "mobile_app_handy"),
            ("notify", "mobile_app_tablet"),
            ("notify", "send_message"),
            ("persistent_notification", "create"),
            ("persistent_notification", "dismiss"),
            ("mqtt", "publish"),
        }

    def has_service(self, domain: str, dienst: str) -> bool:
        return (domain, dienst) in self.vorhanden or (domain, dienst) in self.registriert

    def async_services_for_domain(self, domain: str) -> dict[str, Any]:
        namen = {d for (dom, d) in self.vorhanden if dom == domain} | {
            d for (dom, d) in self.registriert if dom == domain
        }
        return {n: object() for n in namen}

    def async_register(
        self, domain: str, dienst: str, handler: Callable[..., Any], schema: Any = None, supports_response: Any = None
    ) -> None:
        self.registriert[(domain, dienst)] = (handler, schema, supports_response)

    def async_remove(self, domain: str, dienst: str) -> None:
        self.registriert.pop((domain, dienst), None)
        self.vorhanden.discard((domain, dienst))

    async def async_call(
        self, domain: str, dienst: str, daten: dict[str, Any], blocking: bool = False, return_response: bool = False
    ) -> Any:
        await asyncio.sleep(0)
        if (domain, dienst) in self.registriert:
            handler, _schema, _antwort = self.registriert[(domain, dienst)]
            return await handler(ServiceCall(domain, dienst, dict(daten)))
        self.aufrufe.append((domain, dienst, copy.deepcopy(daten)))
        if (fehler := self.fehler.get((domain, dienst))) is not None:
            raise fehler
        if (domain, dienst) not in self.vorhanden:
            raise HomeAssistantError(f"Dienst {domain}.{dienst} fehlt")
        return None

    def gefiltert(self, domain: str, dienst: str | None = None) -> list[dict[str, Any]]:
        return [d for (dom, srv, d) in self.aufrufe if dom == domain and (dienst is None or srv == dienst)]


class Bus:
    def __init__(self) -> None:
        self.zuhoerer: dict[str, list[Callable[[Event], Any]]] = {}

    def async_listen(self, art: str, rueckruf: Callable[[Event], Any]) -> Callable[[], None]:
        self.zuhoerer.setdefault(art, []).append(rueckruf)
        return lambda: self.zuhoerer[art].remove(rueckruf)

    def async_fire(self, art: str, daten: dict[str, Any] | None = None) -> None:
        for rueckruf in list(self.zuhoerer.get(art, [])):
            rueckruf(Event(art, dict(daten or {})))


class Konfiguration:
    def __init__(self, ordner: str) -> None:
        self.config_dir = ordner
        self.time_zone = "Europe/Berlin"

    def path(self, *teile: str) -> str:
        return os.path.join(self.config_dir, *teile)


class ConfigEntryState(Enum):
    LOADED = "loaded"
    NOT_LOADED = "not_loaded"
    SETUP_RETRY = "setup_retry"


class Eintraege:
    def __init__(self, hass: FakeHass) -> None:
        self._hass = hass
        self.liste: list[ConfigEntry] = []
        self.neu_geladen: list[str] = []
        self.aktualisiert: list[dict[str, Any]] = []

    def async_entries(self, domain: str) -> list[ConfigEntry]:
        return [e for e in self.liste if getattr(e, "domain", "yourloops") == domain]

    async def async_forward_entry_setups(self, entry: ConfigEntry, plattformen: list[Any]) -> None:
        for plattform in plattformen:
            modul = __import__(f"custom_components.yourloops.{plattform}", fromlist=["x"])
            await modul.async_setup_entry(self._hass, entry, lambda e, p=str(plattform): self._hinzufuegen(p, e))
            await self._hass.warten()

    def _hinzufuegen(self, plattform: str, entitaeten: Any) -> None:
        aufgabe = asyncio.get_running_loop().create_task(self._hass.entitaeten_anlegen(plattform, list(entitaeten)))
        self._hass.aufgaben.append(aufgabe)

    async def async_unload_platforms(self, entry: ConfigEntry, plattformen: list[Any]) -> bool:
        for eid, entitaet in list(self._hass.entitaeten.items()):
            for rueckruf in getattr(entitaet, "_beim_entfernen", []):
                rueckruf()
            del self._hass.entitaeten[eid]
        return True

    async def async_reload(self, entry_id: str) -> None:
        self.neu_geladen.append(entry_id)

    def async_update_entry(self, entry: ConfigEntry, *, data: Any = None, options: Any = None) -> bool:
        if data is not None:
            entry.data = data
        if options is not None:
            entry.options = options
        self.aktualisiert.append({"data": data, "options": options})
        return True


# ---------------------------------------------------------------- Registry


@dataclass
class RegistryEintrag:
    entity_id: str
    platform: str
    unique_id: str

    @property
    def domain(self) -> str:
        return self.entity_id.split(".")[0]


class EntityRegister:
    def __init__(self, hass: FakeHass) -> None:
        self._hass = hass
        self.entities: dict[str, RegistryEintrag] = {}
        self.entfernt: list[str] = []

    def async_get(self, entity_id: str) -> RegistryEintrag | None:
        return self.entities.get(entity_id)

    def async_remove(self, entity_id: str) -> None:
        del self.entities[entity_id]  # wie Home Assistant: KeyError, wenn es den Eintrag nicht gibt
        self.entfernt.append(entity_id)
        # Home Assistant entfernt die Entität danach im Hintergrund
        loop = asyncio.get_running_loop()
        loop.call_soon(self._hass.states.async_remove, entity_id)

    def anlegen(self, entity_id: str, platform: str, unique_id: str) -> str:
        """Wie async_get_or_create: freie Entitäts-ID, sonst mit _2."""
        for e in self.entities.values():
            if e.platform == platform and e.unique_id == unique_id:
                return e.entity_id
        eid = entity_id
        n = 2
        while eid in self.entities or self._hass.states.get(eid) is not None:
            eid = f"{entity_id}_{n}"
            n += 1
        self.entities[eid] = RegistryEintrag(eid, platform, unique_id)
        return eid


@dataclass
class Geraet:
    id: str
    identifiers: set[tuple[str, str]]
    name: str = ""
    sw_version: str | None = None


class GeraeteRegister:
    def __init__(self) -> None:
        self.geraete: dict[str, Geraet] = {}
        self.entfernt: list[str] = []

    @property
    def devices(self) -> dict[str, Geraet]:
        return self.geraete

    def async_get(self, geraet_id: str) -> Geraet | None:
        return self.geraete.get(geraet_id)

    def _suchen(self, identifiers: set[tuple[str, str]]) -> Geraet | None:
        for g in self.geraete.values():
            if g.identifiers & set(identifiers):
                return g
        return None

    def async_remove_device(self, geraet_id: str) -> None:
        del self.geraete[geraet_id]
        self.entfernt.append(geraet_id)

    def async_update_device(self, geraet_id: str, **aenderungen: Any) -> Geraet:
        g = self.geraete[geraet_id]
        for k, v in aenderungen.items():
            setattr(g, k, v)
        return g

    def anlegen(self, info: dict[str, Any]) -> Geraet:
        g = self._suchen(info["identifiers"])
        if g is None:
            g = Geraet(f"g{len(self.geraete) + 1}", set(info["identifiers"]), info["name"], info.get("sw_version"))
            self.geraete[g.id] = g
        elif "sw_version" in info:
            g.sw_version = info["sw_version"]
        return g


# ---------------------------------------------------------------- Home Assistant


class FakeHass:
    def __init__(self, ordner: str) -> None:
        self.states = Zustaende()
        self.services = Dienste(self)
        self.config = Konfiguration(ordner)
        self.config_entries = Eintraege(self)
        self.data: dict[str, Any] = {}
        self.zeitplan: list[tuple[Any, Any, Callable[..., Any]]] = []
        self.spaeter: list[tuple[float, Callable[..., Any]]] = []
        self.signale: dict[str, list[Callable[..., None]]] = {}
        self.entitaeten: dict[str, Any] = {}
        self.aufgaben: list[asyncio.Task[Any]] = []
        self.bus = Bus()
        self.register = EntityRegister(self)
        self.geraete = GeraeteRegister()
        self.statistik: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []

    async def warten(self) -> None:
        """Offene Hintergrund-Aufgaben abwarten."""
        while True:
            await asyncio.sleep(0)
            offen = [a for a in self.aufgaben if not a.done()]
            if not offen:
                return
            await asyncio.gather(*offen, return_exceptions=True)

    async def async_add_executor_job(self, funktion: Callable[..., Any], *args: Any) -> Any:
        return funktion(*args)

    async def entitaeten_anlegen(self, plattform: str, entitaeten: list[Any]) -> None:
        for entitaet in entitaeten:
            gewuenscht = entitaet.entity_id
            eid = self.register.anlegen(gewuenscht, "yourloops", entitaet.unique_id)
            if eid != gewuenscht:
                raise HomeAssistantError(f"Entitäts-ID {gewuenscht} belegt – angelegt wäre {eid}")
            entitaet.entity_id = eid
            entitaet.hass = self
            if entitaet._attr_device_info is not None:
                self.geraete.anlegen(entitaet._attr_device_info)
            await entitaet.async_added_to_hass()
            entitaet.async_write_ha_state()
            self.entitaeten[eid] = entitaet

    async def takt(self) -> None:
        """Den 5-Minuten-Takt auslösen."""
        for _stunde, _minute, aktion in list(self.zeitplan):
            ergebnis = aktion(UHR.now())
            if inspect.iscoroutine(ergebnis):
                await ergebnis
        await self.warten()

    async def spaeter_ausloesen(self) -> int:
        """Alle mit async_call_later geplanten Aufrufe ausführen. Gibt die Anzahl zurück."""
        anzahl = 0
        while self.spaeter:
            _verzoegerung, aktion = self.spaeter.pop(0)
            ergebnis = aktion(UHR.now())
            if inspect.iscoroutine(ergebnis):
                await ergebnis
            anzahl += 1
        await self.warten()
        return anzahl


def async_track_time_change(
    hass: FakeHass, aktion: Callable[..., Any], hour: Any = None, minute: Any = None, second: Any = None
) -> Callable[[], None]:
    eintrag = (hour, minute, aktion)
    hass.zeitplan.append(eintrag)
    return lambda: hass.zeitplan.remove(eintrag)


def async_call_later(hass: FakeHass, verzoegerung: float, aktion: Callable[..., Any]) -> Callable[[], None]:
    eintrag = (verzoegerung, aktion)
    hass.spaeter.append(eintrag)

    def abbrechen() -> None:
        if eintrag in hass.spaeter:
            hass.spaeter.remove(eintrag)

    return abbrechen


def async_dispatcher_send(hass: FakeHass, signal: str, *args: Any) -> None:
    for rueckruf in list(hass.signale.get(signal, [])):
        rueckruf(*args)


def async_dispatcher_connect(hass: FakeHass, signal: str, rueckruf: Callable[..., None]) -> Callable[[], None]:
    hass.signale.setdefault(signal, []).append(rueckruf)
    return lambda: hass.signale[signal].remove(rueckruf)


# ---------------------------------------------------------------- Recorder


class Umrechner:
    def __init__(self, klasse: str) -> None:
        self.UNIT_CLASS = klasse


STATISTIC_UNIT_TO_UNIT_CONVERTER = {"%": None, "mg/dL": Umrechner("blood_glucose_concentration")}


class StatisticMeanType(Enum):
    NONE = 0
    ARITHMETIC = 1
    CIRCULAR = 2


def async_add_external_statistics(hass: FakeHass, meta: dict[str, Any], zeilen: list[dict[str, Any]]) -> None:
    hass.statistik.append((dict(meta), list(zeilen)))


# ---------------------------------------------------------------- Config-Einträge und Dialoge


class ConfigEntry:
    def __init__(
        self, hass: FakeHass, data: dict[str, Any], options: dict[str, Any], *, entry_id: str = "eintrag1"
    ) -> None:
        self.hass = hass
        self.domain = "yourloops"
        self.entry_id = entry_id
        self.title = "YourLoops (DBLG1)"
        self.aufgaben: list[asyncio.Task[Any]] = []
        self.data = data
        self.options = options
        self.runtime_data: Any = None
        self.state = ConfigEntryState.NOT_LOADED
        self.beim_entladen: list[Callable[[], Any]] = []

    def __class_getitem__(cls, _: Any) -> type[ConfigEntry]:
        return cls

    def async_on_unload(self, funktion: Callable[[], Any]) -> None:
        self.beim_entladen.append(funktion)

    def add_update_listener(self, zuhoerer: Any) -> Callable[[], None]:
        return lambda: None

    def async_create_background_task(self, hass: Any, ziel: Any, name: str, eager_start: bool = True) -> Any:
        aufgabe = asyncio.get_running_loop().create_task(ziel, name=name)
        self.aufgaben.append(aufgabe)
        hass.aufgaben.append(aufgabe)
        return aufgabe

    async def entladen(self) -> None:
        from custom_components import yourloops  # noqa: PLC0415

        assert await yourloops.async_unload_entry(self.hass, self)
        for aufgabe in list(self.aufgaben):
            aufgabe.cancel()
        while self.beim_entladen:
            self.beim_entladen.pop()()
        self.state = ConfigEntryState.NOT_LOADED


class AbortFlow(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class FlowHandler:
    hass: FakeHass

    def async_show_form(
        self,
        *,
        step_id: str,
        data_schema: Any = None,
        errors: dict[str, str] | None = None,
        description_placeholders: dict[str, str] | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        return {
            "type": "form",
            "step_id": step_id,
            "data_schema": data_schema,
            "errors": errors or {},
            "description_placeholders": description_placeholders,
        }

    def async_show_menu(self, *, step_id: str, menu_options: list[str], **_: Any) -> dict[str, Any]:
        return {"type": "menu", "step_id": step_id, "menu_options": list(menu_options)}

    def async_abort(self, *, reason: str, description_placeholders: Any = None) -> dict[str, Any]:
        return {"type": "abort", "reason": reason, "description_placeholders": description_placeholders}

    def async_create_entry(
        self, *, data: Any, title: str | None = None, options: Any = None, **_: Any
    ) -> dict[str, Any]:
        return {"type": "create_entry", "title": title, "data": data, "options": options}


class ConfigFlow(FlowHandler):
    unique_id: str | None = None

    def __init_subclass__(cls, domain: str | None = None, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.domain = domain

    async def async_set_unique_id(self, unique_id: str) -> None:
        self.unique_id = unique_id

    def _abort_if_unique_id_configured(self) -> None:
        for e in self.hass.config_entries.liste:
            if getattr(e, "unique_id", None) == self.unique_id:
                raise AbortFlow("already_configured")


class OptionsFlow(FlowHandler):
    config_entry: ConfigEntry


# ---------------------------------------------------------------- Entitäten


class Entity:
    hass: Any = None
    entity_id: str | None = None
    _attr_has_entity_name = False
    _attr_should_poll = True
    _attr_unique_id: str | None = None
    _attr_device_info: Any = None
    _attr_name: str | None = None
    _attr_icon: str | None = None
    _attr_entity_category: Any = None
    _attr_available = True

    @property
    def unique_id(self) -> str | None:
        return self._attr_unique_id

    @property
    def available(self) -> bool:
        return self._attr_available

    @property
    def extra_state_attributes(self) -> Any:
        return None

    async def async_added_to_hass(self) -> None:
        pass

    def async_on_remove(self, funktion: Callable[[], None]) -> None:
        self.__dict__.setdefault("_beim_entfernen", []).append(funktion)

    def _ha_zustand(self) -> Any:
        return None

    def _ha_attribute(self) -> dict[str, Any]:
        return {}

    def async_write_ha_state(self) -> None:
        if self.hass is None:
            raise RuntimeError("Entität ist nicht hinzugefügt")
        attribute = {**self._ha_attribute(), **dict(self.extra_state_attributes or {})}
        if self._attr_icon:
            attribute["icon"] = self._attr_icon
        zustand = "unavailable" if not self.available else self._ha_zustand()
        self.hass.states.setzen(self.entity_id, zustand, attribute)
        self.__dict__["schreibvorgaenge"] = self.__dict__.get("schreibvorgaenge", 0) + 1


class RestoreDaten:
    last_states: dict[str, State] = {}


class RestoreEntity(Entity):
    async def async_get_last_state(self) -> State | None:
        return RestoreDaten.last_states.get(self.entity_id or "")


class SensorDeviceClass(StrEnum):
    TIMESTAMP = "timestamp"
    BLOOD_GLUCOSE_CONCENTRATION = "blood_glucose_concentration"
    WEIGHT = "weight"
    DISTANCE = "distance"


class SensorStateClass(StrEnum):
    MEASUREMENT = "measurement"
    TOTAL_INCREASING = "total_increasing"


class SensorEntity(Entity):
    _attr_native_unit_of_measurement: str | None = None
    _attr_device_class: Any = None
    _attr_state_class: Any = None
    _attr_suggested_display_precision: int | None = None

    @property
    def native_value(self) -> Any:
        return None

    def _ha_zustand(self) -> Any:
        wert = self.native_value
        if isinstance(wert, datetime):
            if wert.tzinfo is None:
                raise ValueError(f"{self.entity_id}: Zeitpunkt ohne Zeitzone")
            return wert.astimezone(UTC).isoformat(timespec="seconds")
        if wert is not None and (self._attr_native_unit_of_measurement or self._attr_state_class):
            if not isinstance(wert, (int, float)):
                raise ValueError(f"{self.entity_id}: {wert!r} ist keine Zahl")
        return wert

    def _ha_attribute(self) -> dict[str, Any]:
        a: dict[str, Any] = {}
        if self._attr_native_unit_of_measurement:
            a["unit_of_measurement"] = self._attr_native_unit_of_measurement
        if self._attr_device_class:
            a["device_class"] = str(self._attr_device_class)
        if self._attr_state_class:
            a["state_class"] = str(self._attr_state_class)
        return a


class BinarySensorDeviceClass(StrEnum):
    RUNNING = "running"


class BinarySensorEntity(Entity):
    _attr_device_class: Any = None

    @property
    def is_on(self) -> bool | None:
        return None

    def _ha_zustand(self) -> Any:
        an = self.is_on
        return None if an is None else ("on" if an else "off")


class NumberMode(StrEnum):
    AUTO = "auto"
    BOX = "box"
    SLIDER = "slider"


class NumberEntity(Entity):
    _attr_native_unit_of_measurement: str | None = None
    _attr_native_min_value = 0.0
    _attr_native_max_value = 100.0
    _attr_native_step = 1.0
    _attr_mode: Any = NumberMode.AUTO

    @property
    def native_value(self) -> Any:
        return None

    def _ha_zustand(self) -> Any:
        return self.native_value

    def _ha_attribute(self) -> dict[str, Any]:
        return {
            "min": self._attr_native_min_value,
            "max": self._attr_native_max_value,
            "step": self._attr_native_step,
            "mode": str(self._attr_mode),
            "unit_of_measurement": self._attr_native_unit_of_measurement,
        }

    async def async_set_value(self, wert: float) -> None:
        """Wie number.set_value: Bereich prüfen, dann an die Entität."""
        if not self._attr_native_min_value <= wert <= self._attr_native_max_value:
            raise ServiceValidationError("außerhalb des Bereichs")
        await self.async_set_native_value(wert)


class Platform(StrEnum):
    SENSOR = "sensor"
    BINARY_SENSOR = "binary_sensor"
    NUMBER = "number"


class EntityCategory(StrEnum):
    CONFIG = "config"
    DIAGNOSTIC = "diagnostic"


class DeviceInfo(dict):  # in Home Assistant ein TypedDict
    pass


class _Selektor:
    def __init__(self, konfig: Any = None) -> None:
        self.konfig = konfig or {}


class TextSelectorType(StrEnum):
    TEXT = "text"
    PASSWORD = "password"
    EMAIL = "email"
    URL = "url"


class SelectSelectorMode(StrEnum):
    DROPDOWN = "dropdown"


def SelectOptionDict(**werte: Any) -> dict[str, Any]:  # noqa: N802
    return dict(werte)


def _konfig(**werte: Any) -> dict[str, Any]:
    return dict(werte)


def _parse_datetime(text: str) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def installieren() -> None:
    """Attrappen als Module registrieren."""
    _modul(
        "voluptuous",
        Invalid=Invalid,
        Required=Required,
        Optional=Optional,
        Schema=Schema,
        Marker=Marker,
        Any=Any_,
        Coerce=Coerce,
        All=All,
        Range=Range,
        ALLOW_EXTRA="allow_extra",
    )
    _modul("homeassistant")
    _modul("homeassistant.const", Platform=Platform, EntityCategory=EntityCategory)
    _modul(
        "homeassistant.core",
        callback=callback,
        Event=Event,
        HomeAssistant=FakeHass,
        ServiceCall=ServiceCall,
        ServiceResponse=dict,
        SupportsResponse=SupportsResponse,
        State=State,
    )
    _modul(
        "homeassistant.exceptions",
        HomeAssistantError=HomeAssistantError,
        ServiceValidationError=ServiceValidationError,
        ConfigEntryNotReady=ConfigEntryNotReady,
    )
    _modul(
        "homeassistant.config_entries",
        ConfigEntry=ConfigEntry,
        ConfigEntryState=ConfigEntryState,
        ConfigFlow=ConfigFlow,
        ConfigFlowResult=dict,
        OptionsFlow=OptionsFlow,
    )
    _modul("homeassistant.components")
    _modul(
        "homeassistant.components.sensor",
        SensorEntity=SensorEntity,
        SensorDeviceClass=SensorDeviceClass,
        SensorStateClass=SensorStateClass,
    )
    _modul(
        "homeassistant.components.binary_sensor",
        BinarySensorEntity=BinarySensorEntity,
        BinarySensorDeviceClass=BinarySensorDeviceClass,
    )
    _modul("homeassistant.components.number", NumberEntity=NumberEntity, NumberMode=NumberMode)
    _modul("homeassistant.components.recorder")
    _modul(
        "homeassistant.components.recorder.statistics",
        STATISTIC_UNIT_TO_UNIT_CONVERTER=STATISTIC_UNIT_TO_UNIT_CONVERTER,
        async_add_external_statistics=async_add_external_statistics,
    )
    _modul("homeassistant.components.recorder.models", StatisticMeanType=StatisticMeanType)
    _modul("homeassistant.helpers")
    _modul(
        "homeassistant.helpers.config_validation",
        config_entry_only_config_schema=lambda domain: {"nur_eintraege": domain},
        string=str,
        boolean=bool,
        ensure_list=lambda wert: wert if isinstance(wert, list) else [wert],
    )
    _modul("homeassistant.helpers.typing", ConfigType=dict)
    _modul(
        "homeassistant.helpers.dispatcher",
        async_dispatcher_send=async_dispatcher_send,
        async_dispatcher_connect=async_dispatcher_connect,
    )
    _modul(
        "homeassistant.helpers.event",
        async_call_later=async_call_later,
        async_track_time_change=async_track_time_change,
    )
    _modul("homeassistant.helpers.restore_state", RestoreEntity=RestoreEntity)
    _modul("homeassistant.helpers.entity_registry", async_get=lambda hass: hass.register)
    _modul("homeassistant.helpers.device_registry", DeviceInfo=DeviceInfo, async_get=lambda hass: hass.geraete)
    _modul("homeassistant.helpers.entity_platform", AddEntitiesCallback=Callable)
    _modul(
        "homeassistant.helpers.selector",
        BooleanSelector=_Selektor,
        TextSelector=_Selektor,
        TextSelectorConfig=_konfig,
        TextSelectorType=TextSelectorType,
        SelectSelector=_Selektor,
        SelectSelectorConfig=_konfig,
        SelectSelectorMode=SelectSelectorMode,
        SelectOptionDict=SelectOptionDict,
    )
    _modul("homeassistant.util")
    _modul(
        "homeassistant.util.dt",
        utcnow=UHR.utcnow,
        now=UHR.now,
        parse_datetime=_parse_datetime,
        as_local=lambda t: t.astimezone(ZEITZONE),
        utc_from_timestamp=lambda ts: datetime.fromtimestamp(ts, tz=UTC),
    )

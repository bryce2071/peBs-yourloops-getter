"""Einrichtung und Optionen.

Einrichtung:
- „Anmelden“: E-Mail und Passwort des Hilfsperson-Kontos; YourLoops schickt dann meist einen Code per E-Mail,
  der auf der nächsten Seite eingegeben wird („Gerät merken“ wird angehakt).
- „Übernehmen“ (nur wenn es die frühere Pyscript-Fassung gab): Zugangsdaten aus secrets.yaml, Anmeldung aus
  <config>/yourloops/token.json und die Vorgaben aus pyscript/yourloops.py (Push-Ziele, Dashboard, Nightscout).
  Dabei wird nichts an YourLoops geschickt – so stört die Übernahme die noch laufende Pyscript-Fassung nicht.
Optionen: Push-Ziele, Dashboard-Seite, Nightscout (Adresse, Token, an/aus), E-Mail und neues Passwort.
"""

from __future__ import annotations

import os
import re
import time
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import netz, speicher
from .const import (
    CODE_GUELTIG_MIN,
    CONF_EMAIL,
    CONF_PASSWORT,
    DOMAIN,
    KONF,
    MAX_CODE_VERSUCHE,
    NAME,
    OPT_DASHBOARD,
    OPT_MELDEN,
    OPT_NS_AKTIV,
    OPT_NS_TOKEN,
    OPT_NS_URL,
    ORDNER,
    PYSCRIPT_DIENST,
    STANDARD,
)

_TEXT = TextSelector()
_EMAIL = TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL))
_PASSWORT = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
_URL = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
_JA_NEIN = BooleanSelector()


def _pyscript_aktiv(hass: HomeAssistant) -> bool:
    return hass.services.has_service(*PYSCRIPT_DIENST)


def altfassung_lesen(config_dir: str) -> dict[str, Any]:
    """Was die Pyscript-Fassung hinterlassen hat (blockierend, im Executor)."""
    ordner = os.path.join(config_dir, ORDNER)
    zugang = speicher.secrets_lesen(os.path.join(config_dir, "secrets.yaml"))
    token = speicher.json_lesen(ordner, "token.json", {})
    vorgaben = speicher.pyscript_einstellungen(os.path.join(config_dir, "pyscript", "yourloops.py"))
    melden = vorgaben.get("MELDEN")
    return {
        "email": str(zugang.get("email") or ""),
        "passwort": str(zugang.get("passwort") or ""),
        "ns_token": str(zugang.get("ns_token") or ""),
        "ns_url": str(zugang.get("ns_url") or vorgaben.get("NS_STANDARD") or ""),
        "ns_aktiv": bool(vorgaben.get("NS_AKTIV", True)),
        "melden": [str(m) for m in melden] if isinstance(melden, list) else [],
        "dashboard": str(vorgaben.get("DASHBOARD") or ""),
        "token": bool(isinstance(token, dict) and token.get("refresh_token")),
    }


def anmeldung_speichern(ordner: str, r: dict[str, Any]) -> None:
    """Tokens und Geräte-Cookies wie nach einer Anmeldung im Betrieb ablegen (blockierend)."""
    speicher.json_schreiben(ordner, "token.json", r["token"])
    if r.get("geraet"):
        speicher.json_schreiben(ordner, "geraet.json", r["geraet"])
    speicher.json_loeschen(ordner, "login_offen.json")
    z = speicher.json_lesen(ordner, "zustand.json", {})
    if isinstance(z, dict):
        for key in ("fehl_hash", "fehl_text", "fehl_art", "fehl_zeit", "warte_auf_nutzer", "code_gemeldet"):
            z.pop(key, None)
        speicher.json_schreiben(ordner, "zustand.json", z)


def _benachrichtigungen(hass: HomeAssistant, gewaehlt: list[str]) -> list[SelectOptionDict]:
    namen = sorted(
        n
        for n in hass.services.async_services_for_domain("notify")
        if n not in ("send_message", "persistent_notification")
    )
    for n in gewaehlt:
        if n not in namen:
            namen.append(n)
    return [SelectOptionDict(value=n, label=n) for n in namen]


def _schema_optionen(hass: HomeAssistant, werte: dict[str, Any], email: str) -> vol.Schema:
    gewaehlt = [str(x) for x in (werte.get(OPT_MELDEN) or [])]
    return vol.Schema(
        {
            vol.Optional(OPT_MELDEN, default=gewaehlt): SelectSelector(
                SelectSelectorConfig(
                    options=_benachrichtigungen(hass, gewaehlt),
                    multiple=True,
                    custom_value=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(OPT_DASHBOARD, description={"suggested_value": werte.get(OPT_DASHBOARD) or ""}): _TEXT,
            vol.Optional(OPT_NS_URL, description={"suggested_value": werte.get(OPT_NS_URL) or ""}): _URL,
            vol.Optional(OPT_NS_TOKEN, description={"suggested_value": werte.get(OPT_NS_TOKEN) or ""}): _PASSWORT,
            vol.Required(OPT_NS_AKTIV, default=bool(werte.get(OPT_NS_AKTIV, True))): _JA_NEIN,
            vol.Required(CONF_EMAIL, default=email): _EMAIL,
            vol.Optional("neues_passwort"): _PASSWORT,
        }
    )


def _optionen_uebernehmen(eingabe: dict[str, Any]) -> dict[str, Any]:
    return {
        OPT_MELDEN: [str(x).strip().removeprefix("notify.") for x in (eingabe.get(OPT_MELDEN) or []) if str(x).strip()],
        OPT_DASHBOARD: str(eingabe.get(OPT_DASHBOARD) or "").strip(),
        OPT_NS_URL: str(eingabe.get(OPT_NS_URL) or "").strip().rstrip("/"),
        OPT_NS_TOKEN: str(eingabe.get(OPT_NS_TOKEN) or "").strip(),
        OPT_NS_AKTIV: bool(eingabe.get(OPT_NS_AKTIV, True)),
    }


class YourLoopsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Anmelden (mit E-Mail-Code) oder die Pyscript-Fassung übernehmen."""

    VERSION = 1

    def __init__(self) -> None:
        self._alt: dict[str, Any] = {}
        self._daten: dict[str, Any] = {}
        self._offen: dict[str, Any] | None = None
        self._versuche = 0

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._alt = await self.hass.async_add_executor_job(altfassung_lesen, self.hass.config.config_dir)
        if self._alt["token"] or (self._alt["email"] and self._alt["passwort"]):
            return self.async_show_menu(step_id="user", menu_options=["uebernehmen", "anmelden"])
        return await self.async_step_anmelden()

    async def async_step_uebernehmen(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        alt = self._alt
        if user_input is not None:
            if alt["email"]:
                await self.async_set_unique_id(alt["email"].lower())
                self._abort_if_unique_id_configured()
            optionen = {
                **STANDARD,
                OPT_MELDEN: list(alt["melden"]),
                OPT_DASHBOARD: alt["dashboard"],
                OPT_NS_URL: alt["ns_url"].rstrip("/"),
                OPT_NS_TOKEN: alt["ns_token"],
                OPT_NS_AKTIV: alt["ns_aktiv"],
            }
            return self.async_create_entry(
                title=NAME, data={CONF_EMAIL: alt["email"], CONF_PASSWORT: alt["passwort"]}, options=optionen
            )
        return self.async_show_form(
            step_id="uebernehmen",
            description_placeholders={
                "email": alt["email"] or "–",
                "anmeldung": "ja" if alt["token"] else "nein (neue Anmeldung mit E-Mail-Code nötig)",
                "nightscout": alt["ns_url"] or "–",
                "melden": ", ".join(alt["melden"]) or "–",
                "dashboard": alt["dashboard"] or "–",
            },
        )

    async def async_step_anmelden(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        platzhalter = {"fehler": ""}
        if _pyscript_aktiv(self.hass):
            errors["base"] = "pyscript_aktiv"
        elif user_input is not None:
            email = str(user_input.get(CONF_EMAIL) or "").strip()
            passwort = str(user_input.get(CONF_PASSWORT) or "")
            await self.async_set_unique_id(email.lower())
            self._abort_if_unique_id_configured()
            ordner = self.hass.config.path(ORDNER)
            geraet = await self.hass.async_add_executor_job(speicher.json_lesen, ordner, "geraet.json", [])
            r = await self.hass.async_add_executor_job(
                netz.auth, "start", {"email": email, "passwort": passwort, "geraet": geraet}, KONF
            )
            self._daten = {CONF_EMAIL: email, CONF_PASSWORT: passwort}
            if r["ergebnis"] == "ok":
                return await self._fertig(r)
            if r["ergebnis"] == "code_noetig":
                self._offen = r["offen"]
                self._versuche = 0
                return await self.async_step_code()
            errors["base"] = {
                "abgelehnt": "abgelehnt",
                "captcha": "captcha",
                "gesperrt": "gesperrt",
                "netz": "netz",
            }.get(r["ergebnis"], "unerwartet")
            platzhalter["fehler"] = str(r.get("text") or "")
        return self.async_show_form(
            step_id="anmelden",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_EMAIL, default=str((user_input or {}).get(CONF_EMAIL) or self._alt.get("email") or "")
                    ): _EMAIL,
                    vol.Required(CONF_PASSWORT): _PASSWORT,
                }
            ),
            errors=errors,
            description_placeholders=platzhalter,
        )

    async def async_step_code(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        platzhalter = {"email": str(self._daten.get(CONF_EMAIL) or ""), "minuten": str(CODE_GUELTIG_MIN), "fehler": ""}
        if self._offen is None:
            return self.async_abort(reason="keine_anmeldung")
        if user_input is not None:
            code = re.sub(r"\s+", "", str(user_input.get("code") or ""))
            if not re.match(r"^[0-9]{4,8}$", code):
                errors["code"] = "code_ungueltig"
            elif time.time() - float(self._offen.get("seit") or 0) > CODE_GUELTIG_MIN * 60:
                return self.async_abort(reason="code_abgelaufen")
            else:
                r = await self.hass.async_add_executor_job(
                    netz.auth, "code", {"offen": self._offen, "code": code}, KONF
                )
                if r["ergebnis"] == "ok":
                    return await self._fertig(r)
                if r["ergebnis"] == "code_falsch":
                    self._offen = r["offen"]
                    self._versuche += 1
                    if self._versuche >= MAX_CODE_VERSUCHE:
                        return self.async_abort(reason="code_zu_oft")
                    errors["base"] = "code_falsch"
                    platzhalter["fehler"] = str(r.get("text") or "")
                elif r["ergebnis"] == "code_noetig":
                    self._offen = r["offen"]
                    errors["base"] = "noch_ein_code"
                else:
                    return self.async_abort(
                        reason="anmeldung_fehlgeschlagen",
                        description_placeholders={"fehler": str(r.get("text") or r["ergebnis"])},
                    )
        return self.async_show_form(
            step_id="code",
            data_schema=vol.Schema({vol.Required("code"): _TEXT}),
            errors=errors,
            description_placeholders=platzhalter,
        )

    async def _fertig(self, r: dict[str, Any]) -> ConfigFlowResult:
        await self.hass.async_add_executor_job(anmeldung_speichern, self.hass.config.path(ORDNER), r)
        return self.async_create_entry(title=NAME, data=dict(self._daten), options=dict(STANDARD))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return YourLoopsOptionen()


class YourLoopsOptionen(OptionsFlow):
    """Push-Ziele, Dashboard, Nightscout und Zugangsdaten ändern."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        werte = {**STANDARD, **dict(self.config_entry.options)}
        email = str(self.config_entry.data.get(CONF_EMAIL) or "")
        if user_input is not None:
            daten = dict(self.config_entry.data)
            neue_email = str(user_input.get(CONF_EMAIL) or "").strip()
            neues_passwort = str(user_input.get("neues_passwort") or "")
            if neue_email and neue_email != email:
                daten[CONF_EMAIL] = neue_email
            if neues_passwort:
                daten[CONF_PASSWORT] = neues_passwort
            if daten != dict(self.config_entry.data):
                self.hass.config_entries.async_update_entry(self.config_entry, data=daten)
            return self.async_create_entry(data={**werte, **_optionen_uebernehmen(user_input)})
        return self.async_show_form(step_id="init", data_schema=_schema_optionen(self.hass, werte, email))

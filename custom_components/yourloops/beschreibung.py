"""Entitäten der Integration – dieselben Schlüssel, Entitäts-IDs, Namen, Symbole und Einheiten wie das
frühere MQTT-Gerät „YourLoops (DBLG1)“ der Pyscript-Fassung 2.2.0.

Beschreibung je Schlüssel: name, icon, unit_of_measurement, device_class, state_class, entity_category,
suggested_display_precision; dazu expire_after (Sekunden ohne neue Werte → nicht verfügbar) und bei den
Eingabefeldern min, max, step, mode.
"""

# ruff: noqa: E501
from __future__ import annotations


def _cfg(name, icon, einheit=None, dc=None, sc=None, kat=None, stellen=None, extra=None):
    c = {"name": name, "icon": icon}
    if einheit:
        c["unit_of_measurement"] = einheit
    if dc:
        c["device_class"] = dc
    if sc:
        c["state_class"] = sc
    if kat:
        c["entity_category"] = kat
    if stellen is not None:
        c["suggested_display_precision"] = stellen
    if extra:
        c.update(extra)
    return c


# Schlüssel → (Plattform, Entitäts-ID, Beschreibung) – wie die Discovery-Konfiguration der Pyscript-Fassung.
SENSOREN = {
    # aktuell
    "glukose": ("sensor", "sensor.yourloops_glukose",
                _cfg("Glukose", "mdi:diabetes", "mg/dL", "blood_glucose_concentration", "measurement", stellen=0,
                     extra={"expire_after": 1800})),
    "insulin_aktiv": ("sensor", "sensor.yourloops_insulin_aktiv",
                      _cfg("Insulin aktiv (beim letzten Bolus)", "mdi:water-percent", "IE", sc="measurement", stellen=2)),
    "basal": ("sensor", "sensor.yourloops_basalrate",
              _cfg("Basalrate", "mdi:chart-bell-curve-cumulative", "IE/h", sc="measurement", stellen=2)),
    "loop_aktiv": ("binary_sensor", "binary_sensor.yourloops_loop_aktiv", _cfg("Loop aktiv", "mdi:sync-circle", dc="running")),
    "letzter_bolus": ("sensor", "sensor.yourloops_letzter_bolus", _cfg("Letzter Bolus", "mdi:needle", "IE", stellen=2)),
    "letzte_kh": ("sensor", "sensor.yourloops_letzte_kh", _cfg("Letzte KH", "mdi:silverware-fork-knife", "g", stellen=0)),
    "letzte_mahlzeit": ("sensor", "sensor.yourloops_letzte_mahlzeit", _cfg("Letzte Mahlzeit", "mdi:food", "g", stellen=0)),
    "letzte_extra_kh": ("sensor", "sensor.yourloops_letzte_extra_kh",
                        _cfg("Letzte Extra-KH", "mdi:candy-outline", "g", stellen=0)),
    "letzter_alarm": ("sensor", "sensor.yourloops_letzter_alarm", _cfg("Letzter Alarm", "mdi:alarm-light-outline")),
    "letzte_daten": ("sensor", "sensor.yourloops_letzte_daten", _cfg("Letzte Daten", "mdi:clock-check-outline", dc="timestamp")),
    # heute (Summen ab 0 Uhr)
    "insulin_heute": ("sensor", "sensor.yourloops_insulin_heute",
                      _cfg("Insulin heute", "mdi:counter", "IE", sc="total_increasing", stellen=1)),
    "bolus_heute": ("sensor", "sensor.yourloops_bolus_heute", _cfg("Bolus heute", "mdi:needle", "IE", sc="total_increasing", stellen=1)),
    "basal_heute": ("sensor", "sensor.yourloops_basal_heute",
                    _cfg("Basal heute", "mdi:chart-bell-curve-cumulative", "IE", sc="total_increasing", stellen=1)),
    "kh_heute": ("sensor", "sensor.yourloops_kh_heute",
                 _cfg("KH heute", "mdi:food-apple-outline", "g", sc="total_increasing", stellen=0)),
    "extra_kh_heute": ("sensor", "sensor.yourloops_extra_kh_heute",
                       _cfg("Extra-KH heute", "mdi:candy-outline", "g", sc="total_increasing", stellen=0)),
    "alarme_heute": ("sensor", "sensor.yourloops_alarme_heute",
                     _cfg("Alarme heute", "mdi:alarm-light-outline", sc="total_increasing", stellen=0)),
    "hypo_alarme_heute": ("sensor", "sensor.yourloops_hypo_alarme_heute",
                          _cfg("Hypo-Alarme heute", "mdi:arrow-down-bold-circle-outline", sc="total_increasing", stellen=0)),
    "hyper_alarme_heute": ("sensor", "sensor.yourloops_hyper_alarme_heute",
                           _cfg("Hyper-Alarme heute", "mdi:arrow-up-bold-circle-outline", sc="total_increasing", stellen=0)),
    # Wechsel und Ereignisse
    "reservoir_gewechselt": ("sensor", "sensor.yourloops_reservoir_gewechselt",
                             _cfg("Reservoir gewechselt", "mdi:cup-water", dc="timestamp")),
    # Reservoir-Füllstand (geschätzt; YourLoops überträgt ihn nicht) und die beiden Eingabefelder dafür
    "reservoir_fuellstand": ("sensor", "sensor.yourloops_reservoir_fuellstand",
                             _cfg("Reservoir-Füllstand (geschätzt)", "mdi:cup-water", "IE", sc="measurement", stellen=0)),
    "reservoir_leer": ("sensor", "sensor.yourloops_reservoir_leer",
                       _cfg("Reservoir leer (Prognose)", "mdi:cup-off-outline", dc="timestamp")),
    "reservoir_korrektur": ("number", "number.yourloops_reservoir_korrigieren",
                            _cfg("Reservoir-Füllstand korrigieren", "mdi:cellphone-check", "IE",
                                 extra={"min": 0, "max": 300, "step": 1, "mode": "box"})),
    "reservoir_fuellmenge": ("number", "number.yourloops_reservoir_fuellmenge",
                             _cfg("Reservoir-Füllmenge beim Wechsel", "mdi:needle", "IE", kat="config",
                                  extra={"min": 20, "max": 300, "step": 1, "mode": "box"})),
    "katheter_gewechselt": ("sensor", "sensor.yourloops_katheter_gewechselt",
                            _cfg("Katheter gewechselt", "mdi:needle", dc="timestamp")),
    "sensor_gestartet": ("sensor", "sensor.yourloops_sensor_gestartet",
                         _cfg("Sensor gestartet", "mdi:access-point-plus", dc="timestamp")),
    "sensor_waermt_auf": ("binary_sensor", "binary_sensor.yourloops_sensor_waermt_auf",
                          _cfg("Sensor wärmt auf", "mdi:timer-sand", dc="running")),
    "letzte_sportankuendigung": ("sensor", "sensor.yourloops_letzte_sportankuendigung",
                                 _cfg("Letzte Sport-Ankündigung", "mdi:run", dc="timestamp")),
    "sport_angekuendigt": ("binary_sensor", "binary_sensor.yourloops_sport_angekuendigt",
                           _cfg("Sport angekündigt", "mdi:run-fast")),
    "zen_modus": ("binary_sensor", "binary_sensor.yourloops_zen_modus", _cfg("Zen-Modus", "mdi:meditation")),
    "vertraulicher_modus": ("binary_sensor", "binary_sensor.yourloops_vertraulicher_modus",
                            _cfg("Vertraulicher Modus", "mdi:incognito")),
    "nachtmodus": ("binary_sensor", "binary_sensor.yourloops_nachtmodus", _cfg("Nachtmodus", "mdi:weather-night")),
    "energiesparmodus": ("binary_sensor", "binary_sensor.yourloops_energiesparmodus", _cfg("Energiesparmodus", "mdi:leaf")),
    "gleich_essen": ("binary_sensor", "binary_sensor.yourloops_gleich_essen", _cfg("Gleich essen", "mdi:food-clock")),
    "letzte_bz_messung": ("sensor", "sensor.yourloops_letzte_bz_messung",
                          _cfg("Letzte Blutzuckermessung", "mdi:water", "mg/dL", "blood_glucose_concentration", stellen=0)),
    "letzte_spuelung": ("sensor", "sensor.yourloops_letzte_spuelung", _cfg("Letzte Spülung", "mdi:water-sync", dc="timestamp")),
    "hba1c": ("sensor", "sensor.yourloops_hba1c", _cfg("HbA1c (Eintrag)", "mdi:water-percent", "%", stellen=1)),
    # Geräte, Einstellungen, Profil (Diagnose)
    "sensor_ende": ("sensor", "sensor.yourloops_sensor_ende",
                    _cfg("CGM-Sensor Ende", "mdi:timer-sand", dc="timestamp", kat="diagnostic")),
    "transmitter_ende": ("sensor", "sensor.yourloops_transmitter_ende",
                         _cfg("Transmitter Ende", "mdi:access-point", dc="timestamp", kat="diagnostic")),
    "pumpe": ("sensor", "sensor.yourloops_pumpe", _cfg("Pumpe", "mdi:cellphone-information", kat="diagnostic")),
    "cgm": ("sensor", "sensor.yourloops_cgm", _cfg("CGM", "mdi:access-point", kat="diagnostic")),
    "software": ("sensor", "sensor.yourloops_software", _cfg("DBLG1-Software", "mdi:cellphone-cog", kat="diagnostic")),
    "sicherheitsbasal": ("sensor", "sensor.yourloops_sicherheitsbasal",
                         _cfg("Sicherheitsbasal jetzt", "mdi:shield-half-full", "IE/h", kat="diagnostic", stellen=2)),
    "letzte_einstellungsaenderung": ("sensor", "sensor.yourloops_letzte_einstellungsaenderung",
                                     _cfg("Letzte Einstellungsänderung", "mdi:tune-variant", dc="timestamp", kat="diagnostic")),
    "fernueberwachung": ("sensor", "sensor.yourloops_fernueberwachung",
                         _cfg("Fernüberwachung", "mdi:account-eye-outline", kat="diagnostic")),
    "daten_seit": ("sensor", "sensor.yourloops_daten_seit", _cfg("Daten seit", "mdi:calendar-start", dc="timestamp", kat="diagnostic")),
    "status": ("sensor", "sensor.yourloops_status", _cfg("Status", "mdi:cloud-sync-outline", kat="diagnostic")),
}
# Statistik: heute (ab 0 Uhr) und die letzten 7 / 14 vollständigen Tage
for _zr in (["heute", "heute"], ["7_tage", "7 Tage"], ["14_tage", "14 Tage"]):
    _k = _zr[0]
    _sc = None if _k == "heute" else "measurement"
    SENSOREN["zeit_im_ziel_" + _k] = ("sensor", "sensor.yourloops_zeit_im_ziel_" + _k,
                                      _cfg("Zeit im Zielbereich " + _zr[1], "mdi:bullseye-arrow", "%", sc=_sc, stellen=0))
    SENSOREN["zeit_unter_70_" + _k] = ("sensor", "sensor.yourloops_zeit_unter_70_" + _k,
                                       _cfg("Zeit unter 70 " + _zr[1], "mdi:arrow-down-bold-box-outline", "%", sc=_sc, stellen=1))
    SENSOREN["zeit_ueber_180_" + _k] = ("sensor", "sensor.yourloops_zeit_ueber_180_" + _k,
                                        _cfg("Zeit über 180 " + _zr[1], "mdi:arrow-up-bold-box-outline", "%", sc=_sc, stellen=0))
    SENSOREN["glukose_mittel_" + _k] = ("sensor", "sensor.yourloops_glukose_mittel_" + _k,
                                        _cfg("Ø Glukose " + _zr[1], "mdi:chart-bell-curve", "mg/dL",
                                             "blood_glucose_concentration", _sc, stellen=0))
    SENSOREN["glukose_cv_" + _k] = ("sensor", "sensor.yourloops_glukose_cv_" + _k,
                                    _cfg("Variationskoeffizient " + _zr[1], "mdi:sine-wave", "%", sc=_sc, stellen=1))
    SENSOREN["sensornutzung_" + _k] = ("sensor", "sensor.yourloops_sensornutzung_" + _k,
                                       _cfg("Sensornutzung " + _zr[1], "mdi:access-point-check", "%", sc=_sc, stellen=0))
    SENSOREN["loop_anteil_" + _k] = ("sensor", "sensor.yourloops_loop_anteil_" + _k,
                                     _cfg("Loop-Anteil " + _zr[1], "mdi:sync-circle", "%", sc=_sc, stellen=0))
    SENSOREN["basal_anteil_" + _k] = ("sensor", "sensor.yourloops_basal_anteil_" + _k,
                                      _cfg("Basal-Anteil " + _zr[1], "mdi:chart-pie", "%", sc=_sc, stellen=0))
    if _k != "heute":
        SENSOREN["gmi_" + _k] = ("sensor", "sensor.yourloops_gmi_" + _k,
                                 _cfg("GMI " + _zr[1], "mdi:water-percent", "%", sc=_sc, stellen=1))
        SENSOREN["insulin_pro_tag_" + _k] = ("sensor", "sensor.yourloops_insulin_pro_tag_" + _k,
                                             _cfg("Ø Insulin pro Tag " + _zr[1], "mdi:needle", "IE", sc=_sc, stellen=1))
        SENSOREN["kh_pro_tag_" + _k] = ("sensor", "sensor.yourloops_kh_pro_tag_" + _k,
                                        _cfg("Ø KH pro Tag " + _zr[1], "mdi:food-apple-outline", "g", sc=_sc, stellen=0))
        SENSOREN["alarme_pro_tag_" + _k] = ("sensor", "sensor.yourloops_alarme_pro_tag_" + _k,
                                            _cfg("Ø Alarme pro Tag " + _zr[1], "mdi:alarm-light-outline", sc=_sc, stellen=1))
# Therapie-Parameter aus den DBLG1-Einstellungen (Sensoren entstehen, sobald YourLoops sie liefert)
PARAMETER = {
    "PATIENT_GLYCEMIA_TARGET": {"key": "zielwert", "name": "Zielwert", "dc": "blood_glucose_concentration", "icon": "mdi:target"},
    "PATIENT_GLY_HYPO_LIMIT": {"key": "hypo_grenze", "name": "Hypo-Grenze", "dc": "blood_glucose_concentration",
                               "icon": "mdi:arrow-collapse-down"},
    "PATIENT_GLY_HYPER_LIMIT": {"key": "hyper_grenze", "name": "Hyper-Grenze", "dc": "blood_glucose_concentration",
                                "icon": "mdi:arrow-collapse-up"},
    "BOLUS_AGGRESSIVENESS_FACTOR": {"key": "aggressivitaet_bolus", "name": "Aggressivität Bolus", "icon": "mdi:speedometer"},
    "PATIENT_BASAL_AGGRESSIVENESS_FACTOR_LEVEL_IN_EUGLYCAEMIA": {"key": "aggressivitaet_basal", "name": "Aggressivität Basal",
                                                                "icon": "mdi:speedometer-medium"},
    "MEAL_RATIO_BREAKFAST_FACTOR": {"key": "mahlzeitfaktor_fruehstueck", "name": "Mahlzeitfaktor Frühstück", "icon": "mdi:coffee"},
    "MEAL_RATIO_LUNCH_FACTOR": {"key": "mahlzeitfaktor_mittag", "name": "Mahlzeitfaktor Mittagessen", "icon": "mdi:food"},
    "MEAL_RATIO_DINNER_FACTOR": {"key": "mahlzeitfaktor_abend", "name": "Mahlzeitfaktor Abendessen", "icon": "mdi:food-variant"},
    "SMALL_MEAL_BREAKFAST": {"key": "fruehstueck_klein", "name": "Frühstück klein", "icon": "mdi:coffee"},
    "MEDIUM_MEAL_BREAKFAST": {"key": "fruehstueck_mittel", "name": "Frühstück mittel", "icon": "mdi:coffee"},
    "LARGE_MEAL_BREAKFAST": {"key": "fruehstueck_gross", "name": "Frühstück groß", "icon": "mdi:coffee"},
    "SMALL_MEAL_LUNCH": {"key": "mittag_klein", "name": "Mittagessen klein", "icon": "mdi:food"},
    "MEDIUM_MEAL_LUNCH": {"key": "mittag_mittel", "name": "Mittagessen mittel", "icon": "mdi:food"},
    "LARGE_MEAL_LUNCH": {"key": "mittag_gross", "name": "Mittagessen groß", "icon": "mdi:food"},
    "SMALL_MEAL_DINNER": {"key": "abend_klein", "name": "Abendessen klein", "icon": "mdi:food-variant"},
    "MEDIUM_MEAL_DINNER": {"key": "abend_mittel", "name": "Abendessen mittel", "icon": "mdi:food-variant"},
    "LARGE_MEAL_DINNER": {"key": "abend_gross", "name": "Abendessen groß", "icon": "mdi:food-variant"},
    "TOTAL_INSULIN_FOR_24H": {"key": "gesamtinsulin", "name": "Gesamtinsulin 24 h", "icon": "mdi:needle"},
    "WEIGHT": {"key": "gewicht", "name": "Gewicht", "dc": "weight", "icon": "mdi:scale-bathroom"},
    "HEIGHT": {"key": "groesse", "name": "Größe", "dc": "distance", "icon": "mdi:human-male-height"},
    "INSULIN_TYPE_USED": {"key": "insulintyp", "name": "Insulintyp", "icon": "mdi:bottle-tonic-outline"},
}

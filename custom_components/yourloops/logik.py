"""Auswertung der YourLoops-Daten – unverändert aus der Pyscript-Fassung 2.2.0 übernommen.

Reines Python ohne Zugriff auf Home Assistant; läuft im Executor (``hass.async_add_executor_job``).
Eingaben und Ausgaben sind JSON-fähige dicts, Zeiten als ISO-Text in UTC.
"""

# ruff: noqa
from __future__ import annotations


def kern(aktion: str, a: dict) -> dict:  # noqa: C901, PLR0915
    """Auswertung der YourLoops-Daten (normales Python im Executor, ohne HA-Zugriff).

    aktion "verarbeiten":    neue Daten in den Speicher (50 h) mischen → Sensorwerte, Nightscout-Behandlungen.
    aktion "tage_plan":      welche Kalendertage (Tageswerte) fehlen oder sind noch nicht endgültig → Abrufblöcke.
    aktion "tage_berechnen": Tageswerte (Glukose, Insulin, KH, Loop, Alarme) aus einem Abrufblock.
    aktion "zeitraeume":     Statistik der letzten 7 und 14 vollständigen Tage.
    aktion "lz_zeilen":      Tageswerte → Zeilen für die Langzeitstatistik (nur neue oder geänderte Tage).
    aktion "zeitwerte":      zeitabhängige Werte (Modi, Aufwärmen, Sport, Sicherheitsbasal jetzt).
    aktion "info":           Einstellungen, Geräte und Profil → Sensorwerte und Discovery-Liste der Parameter.
    aktion "reservoir":      Pumpenwert oder Füllmenge für das aktuelle Reservoir eintragen → Füllstand neu.
    Zeiten intern in UTC; Kalendertage in der Zeitzone a["zone"].
    """
    import datetime
    import json
    import math
    import re
    from zoneinfo import ZoneInfo

    UTC = datetime.timezone.utc
    TAG = datetime.timedelta(days=1)
    MODI = (("zenModes", "zen"), ("confidentialModes", "vertraulich"), ("nightModes", "nacht"),
            ("energySavingModes", "energiesparen"), ("eatingShortlyEvents", "gleich_essen"))
    STUFE = {"low": "niedrig", "medium": "mittel", "high": "hoch"}
    ALARMNAME = {"Hypoglycemia": "Hypo", "Hyperglycemia": "Hyper", "Device": "Geräte",
                 "DeviceDisconnection": "Verbindungs", "SensorSessionExpired": "Sensor", "Occlusion": "Verschluss"}
    EINHEIT = {"U": "IE", "": None}
    RES_ARTEN = ("basal", "bolus", "prime", "spuelung", "reservoir")  # bleiben bis zum letzten Reservoirwechsel
    LZ = (("zeit_im_ziel", "Zeit im Zielbereich", "%"), ("zeit_unter_70", "Zeit unter 70", "%"),
          ("zeit_unter_54", "Zeit unter 54", "%"), ("zeit_ueber_180", "Zeit über 180", "%"),
          ("zeit_ueber_250", "Zeit über 250", "%"), ("glukose_mittel", "Ø Glukose", "mg/dL"),
          ("glukose_sd", "Standardabweichung", "mg/dL"), ("glukose_cv", "Variationskoeffizient", "%"),
          ("sensornutzung", "Sensornutzung", "%"), ("loop_anteil", "Loop-Anteil", "%"),
          ("insulin", "Insulin", "IE"), ("basal", "Basal", "IE"), ("bolus", "Bolus", "IE"),
          ("basal_anteil", "Basal-Anteil", "%"), ("kh", "KH Mahlzeiten", "g"), ("extra_kh", "Extra-KH", "g"),
          ("alarme", "Alarme", None), ("hypo_alarme", "Hypo-Alarme", None), ("hyper_alarme", "Hyper-Alarme", None),
          ("geraete_alarme", "Geräte-Alarme", None), ("zeit_54_69", "Zeit 54–69", "%"),
          ("zeit_181_250", "Zeit 181–250", "%"))

    # ----- kleine Helfer -----------------------------------------------------------------------------------
    def _p(v):
        if not v or not isinstance(v, str):
            return None
        try:
            t = datetime.datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return None
        return (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC)

    def _zeit(x):
        t = _p(x.get("normalTime") or x.get("time"))
        if t is not None:
            return t
        v = x.get("epoch")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return datetime.datetime.fromtimestamp(v / 1000.0, tz=UTC)
        return None

    def _zahl(v):
        if isinstance(v, bool):
            return None
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        return f if math.isfinite(f) else None

    def _iso(t):
        t = t.astimezone(UTC)
        return t.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % int(t.microsecond / 1000)

    def _t(e):
        return _p(e.get("t"))

    def _ms(t):
        return str(int(t.timestamp() * 1000))  # wie bisher abgeschnitten (gleiche Speicher-Schlüssel)

    def _ende(x, t):
        e = _p(x.get("normalEnd"))
        if e is not None:
            return e
        v = x.get("epochEnd")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return datetime.datetime.fromtimestamp(v / 1000.0, tz=UTC)
        d = x.get("duration")
        sek = None
        if isinstance(d, dict):
            w = _zahl(d.get("value"))
            u = str(d.get("units") or "seconds").lower()
            if w is not None:
                sek = w / 1000.0 if u.startswith("milli") else (w * 60.0 if u.startswith("minute") else
                                                               (w * 3600.0 if u.startswith("hour") else w))
        else:
            w = _zahl(d)
            if w is not None:
                sek = w / 1000.0 if w > 86400 else w
        return t + datetime.timedelta(seconds=sek) if sek is not None else None

    def _mitternacht(d, tz):
        return datetime.datetime(d.year, d.month, d.day, tzinfo=tz).astimezone(UTC)

    def _r(v, n=1):
        return None if v is None else round(v, n)

    def _zahltext(v):
        f = _zahl(v)
        if f is None:
            return "" if v is None else str(v)
        return str(int(round(f))) if abs(f - round(f)) < 1e-9 else ("%g" % f).replace(".", ",")

    def _alarmart(e):
        typ = str(e.get("typ") or "")
        text = str(e.get("text") or "")
        if typ == "Hypoglycemia" or text.startswith("Hypo"):
            return "hypo"
        if typ == "Hyperglycemia" or text.startswith("Hyper"):
            return "hyper"
        return "geraet"

    def _alarmtext(typ, stufe):
        stufe_text = {"alert": "Warnung", "alarm": "Alarm"}.get(stufe, "Meldung")
        name = ALARMNAME.get(typ, typ)
        return (name + "-" + stufe_text) if name else stufe_text

    # ----- Rohdaten → kompakte Einträge --------------------------------------------------------------------
    def kompakt(daten):
        def liste(name):
            v = daten.get(name) if isinstance(daten, dict) else None
            return [x for x in (v or []) if isinstance(x, dict)]

        neu = {}
        mahl_bolus = {}
        for x in liste("wizards"):
            t = _zeit(x)
            kh = _zahl(x.get("carbInput"))
            if t is None or not kh:
                continue
            ids = [str(b) for b in (x.get("bolusIds") or []) if b]
            if not ids and x.get("bolusId"):
                ids = [str(x["bolusId"])]
            e = {"k": "mahlzeit", "t": _iso(t), "kh": round(kh, 1)}
            mahl = x.get("inputMeal") if isinstance(x.get("inputMeal"), dict) else {}
            if mahl.get("fat") not in (None, ""):
                e["fett"] = str(mahl.get("fat")).lower() in ("yes", "true", "1")
            empf = x.get("recommended") if isinstance(x.get("recommended"), dict) else {}
            if _zahl(empf.get("net")) is not None:
                e["empf"] = round(_zahl(empf.get("net")), 2)
            if ids:
                e["ids"] = ids
            neu["mahlzeit-" + _ms(t)] = e
            for bid in ids:
                mahl_bolus[bid] = round(kh, 1)
        boli = []
        bip_kh = {}
        for x in liste("bolus"):
            t = _zeit(x)
            ie = _zahl(x.get("normal"))
            if t is None or ie is None:
                continue
            bid = str(x.get("id") or "")
            e = {"k": "bolus", "t": _iso(t), "ie": round(ie, 3), "art": str(x.get("prescriptor") or "")}
            soll = _zahl(x.get("expectedNormal"))
            if soll is not None and abs(soll - ie) > 0.001:
                e["soll"] = round(soll, 3)
            iob = _zahl(x.get("insulinOnBoard"))
            if iob is not None:
                e["iob"] = round(iob, 2)
            if x.get("biphasicId"):
                e["bip"] = str(x["biphasicId"])
                if x.get("part") not in (None, ""):
                    e["teil"] = str(x["part"])
            if bid in mahl_bolus:
                e["kh"] = mahl_bolus[bid]
                if e.get("bip"):
                    bip_kh[e["bip"]] = e["kh"]
            boli.append((bid, t, e))
        for bid, t, e in boli:
            if "kh" not in e and e.get("bip") in bip_kh:
                e["kh"] = bip_kh[e["bip"]]
            neu["bolus-" + (bid or _ms(t))] = e
        for x in liste("basal"):
            t = _zeit(x)
            rate = _zahl(x.get("rate"))
            if t is None or rate is None:
                continue
            neu["basal-" + _ms(t)] = {"k": "basal", "t": _iso(t), "rate": round(rate, 3),
                                      "ms": int(_zahl(x.get("duration")) or 0),
                                      "art": str(x.get("deliveryType") or x.get("subType") or "")}
        for x in liste("meals"):
            t = _zeit(x)
            kh = _zahl(((x.get("nutrition") or {}).get("carbohydrate") or {}).get("net"))
            if t is None or not kh:
                continue
            e = {"k": "kh_extra", "t": _iso(t), "kh": round(kh, 1), "art": str(x.get("prescriptor") or "")}
            empf = _zahl(((x.get("prescribedNutrition") or {}).get("carbohydrate") or {}).get("net"))
            if empf is not None and abs(empf - kh) > 0.05:
                e["empf"] = round(empf, 1)  # Empfehlung des Systems, vor dem Bestätigen geändert
            neu["kh-" + _ms(t)] = e
        for x in liste("alarmEvents"):
            t = _zeit(x)
            if t is None:
                continue
            al = x.get("alarm") if isinstance(x.get("alarm"), dict) else {}
            typ = str(x.get("alarmEventType") or al.get("alarmType") or "")
            stufe = str(al.get("alarmLevel") or "")
            neu["alarm-" + str(x.get("guid") or _ms(t))] = {
                "k": "alarm", "t": _iso(t), "text": _alarmtext(typ, stufe), "typ": typ,
                "code": str(al.get("alarmCode") or ""), "stufe": stufe, "quittiert": str(al.get("ackStatus") or "")}
        for x in liste("physicalActivities"):
            t = _zeit(x)
            if t is None:
                continue
            ende = _ende(x, t)
            minuten = (ende - t).total_seconds() / 60.0 if ende else None
            neu["aktiv-" + _ms(t)] = {"k": "aktivitaet", "t": _iso(t), "ende": _iso(ende) if ende else None,
                                      "min": int(round(minuten)) if minuten else None,
                                      "stufe": str(x.get("reportedIntensity") or "")}
        for x in liste("smbg"):
            t = _zeit(x)
            v = _zahl(x.get("value"))
            if t is None or v is None:
                continue
            if str(x.get("units") or "").lower().startswith("mmol"):
                v = v * 18.0182
            neu["bz-" + _ms(t)] = {"k": "bz", "t": _iso(t), "wert": int(round(v))}
        for x in liste("reservoirChanges"):
            t = _zeit(x)
            if t is not None:
                neu["reservoir-" + _ms(t)] = {"k": "reservoir", "t": _iso(t)}
        for x in liste("iob"):
            t = _zeit(x)
            v = _zahl(x.get("value"))
            if t is not None and v is not None:
                neu["iob-" + _ms(t)] = {"k": "iob", "t": _iso(t), "ie": round(v, 2)}
        for x in liste("cbg"):
            t = _zeit(x)
            v = _zahl(x.get("value"))
            if t is None or v is None:
                continue
            if str(x.get("units") or "").lower().startswith("mmol"):
                v = v * 18.0182
            neu["cbg-" + _ms(t)] = {"k": "cbg", "t": _iso(t), "v": int(round(v))}
        for x in liste("primes"):
            t = _zeit(x)
            if t is None:
                continue
            e = {"k": "prime", "t": _iso(t), "ziel": str(x.get("primeTarget") or "")}
            if _zahl(x.get("volume")) is not None:
                e["vol"] = round(_zahl(x.get("volume")), 2)
            neu["prime-" + _ms(t)] = e
        for x in liste("warmUps"):
            t = _zeit(x)
            if t is None:
                continue
            ende = _ende(x, t)
            neu["warmup-" + _ms(t)] = {"k": "warmup", "t": _iso(t), "ende": _iso(ende) if ende else None,
                                       "modell": str(x.get("warmupSensorModel") or "")}
        for name, art in MODI:
            for x in liste(name):
                t = _zeit(x)
                if t is None:
                    continue
                ende = _ende(x, t)
                neu["modus-" + art + "-" + _ms(t)] = {"k": "modus", "art": art, "t": _iso(t),
                                                      "ende": _iso(ende) if ende else None}
        for x in liste("flushes"):
            t = _zeit(x)
            if t is None:
                continue
            e = {"k": "spuelung", "t": _iso(t)}
            if _zahl(x.get("volume")) is not None:
                e["vol"] = round(_zahl(x.get("volume")), 2)
            neu["spuelung-" + _ms(t)] = e

        extra = {"arten": {n: len(v) for n, v in daten.items() if isinstance(v, list) and v}
                 if isinstance(daten, dict) else {}}
        ps = liste("pumpSettings")
        if ps:
            extra["einstellungen"] = einstellungen_aus(ps[-1])
        aend = []
        for x in liste("deviceParametersChanges"):
            for q in (x.get("params") or []):
                if not isinstance(q, dict) or not q.get("name"):
                    continue
                t = None
                if isinstance(q.get("epoch"), (int, float)):
                    t = datetime.datetime.fromtimestamp(q["epoch"] / 1000.0, tz=UTC)
                t = t or _zeit(x)
                if t is None:
                    continue
                aend.append({"zeit": _iso(t), "name": str(q["name"]), "alt": q.get("previousValue"),
                             "neu": q.get("value"), "einheit": str(q.get("unit") or "")})
        if aend:
            extra["aenderungen"] = aend
        return {"neu": neu, "extra": extra}

    def einstellungen_aus(eintrag):
        p = eintrag.get("payload") if isinstance(eintrag.get("payload"), dict) else {}
        par = []
        for x in p.get("parameters") or []:
            if isinstance(x, dict) and x.get("name"):
                par.append({"name": str(x["name"]), "wert": x.get("value"), "einheit": str(x.get("unit") or "").strip(),
                            "seit": x.get("effectiveDate"), "stufe": x.get("level")})
        sb = []
        for r in ((p.get("securityBasals") or {}).get("rates") or []) if isinstance(p.get("securityBasals"), dict) else []:
            if isinstance(r, dict) and _zahl(r.get("rate")) is not None and _zahl(r.get("start")) is not None:
                sb.append([int(_zahl(r["start"])), round(_zahl(r["rate"]), 3)])
        sb.sort()
        hist = []
        roh = p.get("history")
        gruppen = roh.get("parameters") if isinstance(roh, dict) else (roh if isinstance(roh, list) else [])
        for g in gruppen or []:
            if not isinstance(g, dict):
                continue
            for q in g.get("parameters") or []:
                if isinstance(q, dict) and q.get("name"):
                    t = _p(q.get("effectiveDate")) or _p(g.get("changeDate"))
                    if t is not None:
                        hist.append({"zeit": _iso(t), "name": str(q["name"]), "alt": q.get("previousValue"),
                                     "neu": q.get("value"), "einheit": str(q.get("unit") or "")})
        cgm = p.get("cgm") if isinstance(p.get("cgm"), dict) else {}
        pumpe = p.get("pump") if isinstance(p.get("pump"), dict) else {}
        dev = p.get("device") if isinstance(p.get("device"), dict) else {}
        werte = {x["name"]: ((str(x["wert"]) if x["wert"] is not None else "") +
                             (" " + x["einheit"] if x["einheit"] else "")).strip() for x in par}
        # Seriennummern und IMEI werden bewusst nicht übernommen (die Transmitter-ID schon – für die Anzeige)
        return {"parameter": par, "sicherheitsbasal": sb, "historie": hist,
                "stand": _iso(_zeit(eintrag)) if _zeit(eintrag) else None,
                "info": {"pumpe": {"hersteller": pumpe.get("manufacturer") or None, "modell": pumpe.get("product") or None,
                                   "firmware": pumpe.get("swVersion") or None},
                         "cgm": {"hersteller": cgm.get("manufacturer") or None, "modell": cgm.get("name") or None,
                                 "transmitter_firmware": cgm.get("swVersionTransmitter") or None,
                                 "api": cgm.get("apiVersion") or None, "sensor_ende": cgm.get("expirationDate") or None,
                                 "transmitter_ende": cgm.get("endOfLifeTransmitterDate") or None,
                                 "transmitter_id": str(cgm.get("transmitterId") or "").strip() or None},
                         "software": {"name": dev.get("name") or None, "version": dev.get("swVersion") or None}},
                "geraet": {"system": " ".join([x for x in (dev.get("name"), dev.get("swVersion")) if x]),
                           "pumpe": " ".join([x for x in (pumpe.get("manufacturer"), pumpe.get("product")) if x]),
                           "cgm": " ".join([x for x in (cgm.get("manufacturer"), cgm.get("name")) if x]),
                           "sensor_ende": cgm.get("expirationDate") or None,
                           "transmitter_ende": cgm.get("endOfLifeTransmitterDate") or None,
                           "zielwert": werte.get("PATIENT_GLYCEMIA_TARGET"),
                           "grenze_hypo": werte.get("PATIENT_GLY_HYPO_LIMIT"),
                           "grenze_hyper": werte.get("PATIENT_GLY_HYPER_LIMIT"),
                           "insulin_24h_einstellung": werte.get("TOTAL_INSULIN_FOR_24H"),
                           "aggressivitaet_bolus": werte.get("BOLUS_AGGRESSIVENESS_FACTOR"),
                           "aggressivitaet_basal": werte.get("PATIENT_BASAL_AGGRESSIVENESS_FACTOR_LEVEL_IN_EUGLYCAEMIA")}}

    # ----- Rechnen über Einträge ---------------------------------------------------------------------------
    def schneiden(basal):
        """Basal-Abschnitte enden spätestens beim nächsten Abschnitt (die API liefert überlappende Dauern)."""
        for i, e in enumerate(basal):
            ende = _t(e) + datetime.timedelta(milliseconds=e.get("ms") or 0)
            if i + 1 < len(basal):
                ende = min(ende, _t(basal[i + 1]))
            e["_ende"] = ende

    def verknuepfen(sp):
        """Mahlzeit ↔ Bolus auch über verschiedene Abrufe; zweigeteilte Boli (biphasic) gehören zusammen."""
        bip_kh = {}
        for e in sp.values():
            if e["k"] == "mahlzeit":
                for bid in e.get("ids") or []:
                    b = sp.get("bolus-" + bid)
                    if b is not None and not b.get("kh"):
                        b["kh"] = e["kh"]
        for e in sp.values():
            if e["k"] == "bolus" and e.get("kh") and e.get("bip"):
                bip_kh[e["bip"]] = e["kh"]
        for e in sp.values():
            if e["k"] == "bolus" and not e.get("kh") and e.get("bip") in bip_kh:
                e["kh"] = bip_kh[e["bip"]]

    def tag(eintraege, start, ende):
        """Tageswert (oder Teil eines Tages) aus sortierten Einträgen; Basal braucht vorher schneiden()."""
        n = 0
        s = 0.0
        q = 0.0
        b = [0, 0, 0, 0, 0]
        vmin = None
        vmax = None
        bas = loop_min = sich_min = 0.0
        bol = bol_auto = bol_mahl = bol_hand = 0.0
        n_bol = n_mahl = n_x = 0
        kh = kh_x = 0.0
        al = hypo = hyper = ger = warn = 0
        for e in eintraege:
            k = e["k"]
            te = _t(e)
            if k == "basal":
                ee = e.get("_ende") or (te + datetime.timedelta(milliseconds=e.get("ms") or 0))
                a0 = max(te, start)
                b0 = min(ee, ende)
                if b0 > a0:
                    m = (b0 - a0).total_seconds() / 60.0
                    bas += e["rate"] * m / 60.0
                    if e.get("art") == "automated":
                        loop_min += m
                    else:
                        sich_min += m
                continue
            if te < start or te >= ende:
                continue
            if k == "cbg":
                v = e["v"]
                n += 1
                s += v
                q += v * v
                b[0 if v < 54 else (1 if v < 70 else (2 if v <= 180 else (3 if v <= 250 else 4)))] += 1
                vmin = v if vmin is None else min(vmin, v)
                vmax = v if vmax is None else max(vmax, v)
            elif k == "bolus" and e["ie"] > 0:
                bol += e["ie"]
                n_bol += 1
                if e.get("kh"):
                    bol_mahl += e["ie"]
                elif e.get("art") == "auto":
                    bol_auto += e["ie"]
                else:
                    bol_hand += e["ie"]
            elif k == "mahlzeit":
                kh += e["kh"]
                n_mahl += 1
            elif k == "kh_extra":
                kh_x += e["kh"]
                n_x += 1
            elif k == "alarm":
                al += 1
                art = _alarmart(e)
                if art == "hypo":
                    hypo += 1
                elif art == "hyper":
                    hyper += 1
                else:
                    ger += 1
                if e.get("stufe") == "alert":
                    warn += 1
        return {"n": n, "s": round(s, 1), "q": round(q, 1), "b": b, "min": vmin, "max": vmax,
                "erw": round((ende - start).total_seconds() / 300.0, 1),
                "ins": round(bas + bol, 3), "bas": round(bas, 3), "bol": round(bol, 3), "bol_auto": round(bol_auto, 3),
                "bol_mahl": round(bol_mahl, 3), "bol_hand": round(bol_hand, 3), "n_bol": n_bol,
                "kh": round(kh, 1), "n_mahl": n_mahl, "kh_extra": round(kh_x, 1), "n_extra": n_x,
                "loop_min": round(loop_min, 1), "sich_min": round(sich_min, 1),
                "alarme": al, "hypo": hypo, "hyper": hyper, "geraet": ger, "warnungen": warn}

    def kennzahlen(aggs):
        """Kennzahlen über einen oder mehrere Tageswerte (Glukose gepoolt, Insulin/KH je Tag mit Daten)."""
        k = {}
        n = sum([x.get("n") or 0 for x in aggs])
        if n:
            s = sum([x.get("s") or 0 for x in aggs])
            q = sum([x.get("q") or 0 for x in aggs])
            b = [sum([(x.get("b") or [0, 0, 0, 0, 0])[i] for x in aggs]) for i in range(5)]
            mittel = s / n
            sd = math.sqrt(max(q / n - mittel * mittel, 0.0))
            mins = [x["min"] for x in aggs if x.get("min") is not None]
            maxs = [x["max"] for x in aggs if x.get("max") is not None]
            k.update({"werte": n, "zeit_im_ziel": _r(b[2] * 100.0 / n), "zeit_unter_70": _r((b[0] + b[1]) * 100.0 / n),
                      "zeit_unter_54": _r(b[0] * 100.0 / n), "zeit_54_69": _r(b[1] * 100.0 / n),
                      "zeit_ueber_180": _r((b[3] + b[4]) * 100.0 / n), "zeit_181_250": _r(b[3] * 100.0 / n),
                      "zeit_ueber_250": _r(b[4] * 100.0 / n), "glukose_mittel": int(round(mittel)),
                      "glukose_sd": _r(sd), "glukose_cv": _r(sd * 100.0 / mittel) if mittel else None,
                      "gmi": _r(3.31 + 0.02392 * mittel), "glukose_min": min(mins) if mins else None,
                      "glukose_max": max(maxs) if maxs else None})
        erw = sum([x.get("erw") or 0 for x in aggs])
        if erw:
            k["sensornutzung"] = _r(min(n * 100.0 / erw, 100.0))
            k["erwartet"] = int(round(erw))
        lm = sum([x.get("loop_min") or 0 for x in aggs])
        sm = sum([x.get("sich_min") or 0 for x in aggs])
        if lm + sm > 0:
            k["loop_anteil"] = _r(lm * 100.0 / (lm + sm))
            k["loop_stunden"] = _r(lm / 60.0)
            k["sicherheitsbasal_stunden"] = _r(sm / 60.0)
        mit = [x for x in aggs if (x.get("n") or 0) > 0 or (x.get("ins") or 0) > 0]
        nt = len(mit)
        if nt:
            ins = sum([x.get("ins") or 0 for x in mit])
            bas = sum([x.get("bas") or 0 for x in mit])

            def je(feld, stellen=1):
                return _r(sum([x.get(feld) or 0 for x in mit]) / nt, stellen)

            k.update({"tage_mit_daten": nt, "insulin": _r(ins / nt), "basal": _r(bas / nt), "bolus": je("bol"),
                      "bolus_auto": je("bol_auto"), "bolus_mahlzeit": je("bol_mahl"), "bolus_hand": je("bol_hand"),
                      "boli": je("n_bol"), "kh": je("kh", 0), "extra_kh": je("kh_extra", 0), "mahlzeiten": je("n_mahl"),
                      "alarme": je("alarme"), "hypo_alarme": je("hypo"), "hyper_alarme": je("hyper"),
                      "geraete_alarme": je("geraet")})
            if ins > 0:
                k["basal_anteil"] = _r(bas * 100.0 / ins)
        return k

    def stat_werte(p, aggs, zeitraum, soll=None):
        k = kennzahlen(aggs)
        basis = {"zeitraum": zeitraum}
        if soll:
            basis["tage"] = len(aggs)
            basis["tage_soll"] = soll
        w = {"zeit_im_ziel_" + p: dict(basis, wert=k.get("zeit_im_ziel"), sehr_niedrig=k.get("zeit_unter_54"),
                                       niedrig=k.get("zeit_54_69"), ziel=k.get("zeit_im_ziel"), hoch=k.get("zeit_181_250"),
                                       sehr_hoch=k.get("zeit_ueber_250"), werte=k.get("werte")),
             "zeit_unter_70_" + p: dict(basis, wert=k.get("zeit_unter_70"), davon_unter_54=k.get("zeit_unter_54")),
             "zeit_ueber_180_" + p: dict(basis, wert=k.get("zeit_ueber_180"), davon_ueber_250=k.get("zeit_ueber_250")),
             "glukose_mittel_" + p: dict(basis, wert=k.get("glukose_mittel"), standardabweichung=k.get("glukose_sd"),
                                         minimum=k.get("glukose_min"), maximum=k.get("glukose_max")),
             "glukose_cv_" + p: dict(basis, wert=k.get("glukose_cv"), standardabweichung=k.get("glukose_sd")),
             "sensornutzung_" + p: dict(basis, wert=k.get("sensornutzung"), werte=k.get("werte"),
                                        erwartet=k.get("erwartet")),
             "loop_anteil_" + p: dict(basis, wert=k.get("loop_anteil"), loop_stunden=k.get("loop_stunden"),
                                      sicherheitsbasal_stunden=k.get("sicherheitsbasal_stunden")),
             "basal_anteil_" + p: dict(basis, wert=k.get("basal_anteil"), basal_ie=k.get("basal"),
                                       bolus_ie=k.get("bolus"))}
        if p != "heute":
            w["gmi_" + p] = dict(basis, wert=k.get("gmi"), glukose_mittel=k.get("glukose_mittel"))
            w["insulin_pro_tag_" + p] = dict(basis, wert=k.get("insulin"), basal=k.get("basal"), bolus=k.get("bolus"),
                                             bolus_automatisch=k.get("bolus_auto"), bolus_mahlzeit=k.get("bolus_mahlzeit"),
                                             bolus_von_hand=k.get("bolus_hand"), boli=k.get("boli"),
                                             tage_mit_daten=k.get("tage_mit_daten"))
            w["kh_pro_tag_" + p] = dict(basis, wert=k.get("kh"), extra_kh=k.get("extra_kh"),
                                        mahlzeiten=k.get("mahlzeiten"))
            w["alarme_pro_tag_" + p] = dict(basis, wert=k.get("alarme"), hypo=k.get("hypo_alarme"),
                                            hyper=k.get("hyper_alarme"), geraet=k.get("geraete_alarme"))
        return w

    def trend(r):
        if r > 3:
            return "steigt sehr schnell", "⇈"
        if r > 2:
            return "steigt schnell", "↑"
        if r > 1:
            return "steigt", "↗"
        if r >= -1:
            return "stabil", "→"
        if r >= -2:
            return "fällt", "↘"
        if r >= -3:
            return "fällt schnell", "↓"
        return "fällt sehr schnell", "⇊"

    def glukose(eintraege):
        cbg = [e for e in eintraege if e["k"] == "cbg"]
        if not cbg:
            return None
        e = cbg[-1]
        t = _t(e)

        def bei(minuten, toleranz):
            ziel = t - datetime.timedelta(minutes=minuten)
            best = None
            for x in reversed(cbg[:-1]):
                tx = _t(x)
                d = abs((tx - ziel).total_seconds()) / 60.0
                if d <= toleranz and (best is None or d < best[0]):
                    best = (d, x, tx)
                if tx < ziel - datetime.timedelta(minutes=toleranz):
                    break
            return best

        w = {"wert": e["v"], "zeit": e["t"]}
        b5 = bei(5, 2.5)
        if b5:
            w["delta"] = e["v"] - b5[1]["v"]
        b15 = bei(15, 5) or b5
        if b15:
            minuten = (t - b15[2]).total_seconds() / 60.0
            if minuten > 0:
                rate = (e["v"] - b15[1]["v"]) / minuten
                w["aenderung_pro_min"] = round(rate, 2)
                w["trend"], w["pfeil"] = trend(rate)
        return w

    def letzte(alle):
        """Jüngstes Ereignis je Art (für Werte, die länger als der 50-h-Speicher gelten)."""
        ev = {}
        for key, e in alle:
            k = e["k"]
            name = {"reservoir": "reservoir", "warmup": "sensorstart", "aktivitaet": "sport", "bz": "bz",
                    "spuelung": "spuelung", "mahlzeit": "mahlzeit", "kh_extra": "extra_kh", "alarm": "alarm"}.get(k)
            if k == "prime":
                name = "katheter" if e.get("ziel") == "cannula" else "schlauch"
            elif k == "modus":
                name = "modus_" + str(e.get("art") or "")
            if name:
                d = {x: y for x, y in e.items() if not x.startswith("_")}
                d["key"] = key
                ev[name] = d
        return ev

    def mischen(alt, neu):
        erg = dict(alt or {})
        for name, e in (neu or {}).items():
            if isinstance(e, dict) and e.get("t") and (name not in erg or str(e["t"]) >= str(erg[name].get("t") or "")):
                erg[name] = e
        return erg

    def ns_doc(e):
        k = e["k"]
        d = None
        if k == "bolus" and e["ie"] > 0:
            notiz = ("Mahlzeitenbolus (%g g KH)" % e["kh"]) if e.get("kh") else (
                "Automatischer Bolus" if e.get("art") == "auto" else "Bolus von Hand")
            if e.get("bip") and e.get("teil"):
                notiz += ", Teil " + e["teil"]
            if e.get("soll") is not None:
                notiz += ", nur %g von %g IE abgegeben" % (e["ie"], e["soll"])
            d = {"eventType": "Correction Bolus", "insulin": e["ie"], "notes": notiz}
        elif k == "mahlzeit":
            d = {"eventType": "Meal Bolus", "carbs": e["kh"], "insulin": 0, "notes": "Mahlzeit (DBLG1)"}
        elif k == "kh_extra":
            d = {"eventType": "Carb Correction", "carbs": e["kh"], "notes": "Zusätzliche KH (DBLG1)"}
        elif k == "basal" and e.get("ms", 0) > 0 and e.get("_ende"):
            dauer = (e["_ende"] - _t(e)).total_seconds() / 60.0
            if dauer > 0:
                d = {"eventType": "Temp Basal", "absolute": e["rate"], "rate": e["rate"],
                     "duration": round(dauer, 2), "notes": "Basal DBLG1"}
        elif k == "alarm":
            d = {"eventType": "Note",
                 "notes": "DBLG1-Alarm: " + e["text"] + (" (" + e["code"] + ")" if e.get("code") else "")}
        elif k == "aktivitaet":
            d = {"eventType": "Exercise", "notes": ("Aktivität " + STUFE.get(e.get("stufe"), e.get("stufe") or "")).strip()}
            if e.get("min"):
                d["duration"] = e["min"]
        elif k == "bz":
            d = {"eventType": "BG Check", "glucose": e["wert"], "glucoseType": "Finger", "units": "mg/dl"}
        elif k == "reservoir":
            d = {"eventType": "Insulin Change", "notes": "Reservoir gewechselt (DBLG1)"}
        elif k == "prime" and e.get("ziel") == "cannula":
            d = {"eventType": "Site Change", "notes": "Katheter befüllt (DBLG1)" +
                 ((", %g IE" % e["vol"]) if e.get("vol") is not None else "")}
        elif k == "warmup":
            d = {"eventType": "Sensor Start", "notes": ("Sensorstart " + (e.get("modell") or "")).strip() + " (DBLG1)"}
        return d

    # ----- Reservoir-Füllstand (geschätzt) -----------------------------------------------------------------
    def verbrauch(eintraege, von, bis):
        """Insulin aus dem Reservoir in [von, bis): Basal (zugeschnitten, braucht schneiden()), Boli, Befüllen."""
        bas = bol = bef = 0.0
        if von is None or bis is None or bis <= von:
            return 0.0, 0.0, 0.0
        for e in eintraege:
            k = e["k"]
            if k == "basal":
                te = _t(e)
                ee = e.get("_ende") or (te + datetime.timedelta(milliseconds=e.get("ms") or 0))
                a0 = max(te, von)
                b0 = min(ee, bis)
                if b0 > a0:
                    bas += (e.get("rate") or 0.0) * (b0 - a0).total_seconds() / 3600.0
            elif k in ("bolus", "prime", "spuelung"):
                te = _t(e)
                if von <= te < bis:
                    if k == "bolus":
                        bol += max(e.get("ie") or 0.0, 0.0)
                    else:
                        bef += e.get("vol") or 0.0
        return bas, bol, bef

    def reservoir_wechsel(eintraege, ev, bis):
        """Jüngster Reservoirwechsel bis zur Zeit bis (Speicher und ereignisse.json)."""
        zeiten = [_t(e) for e in eintraege if e["k"] == "reservoir"]
        t_ev = _p(((ev or {}).get("reservoir") or {}).get("t"))
        if t_ev is not None:
            zeiten.append(t_ev)
        zeiten = [t for t in zeiten if t is not None and t <= bis]
        return max(zeiten) if zeiten else None

    def tagesinsulin(tage, jetzt, tz):
        """Ø Insulin pro Tag der letzten 7 vollständigen Tage (für die Prognose)."""
        heute = jetzt.astimezone(tz).date().isoformat()
        werte = [v.get("ins") for k, v in sorted((tage or {}).items())
                 if k < heute and isinstance(v, dict) and (v.get("ins") or 0) > 0][-7:]
        return sum(werte) / len(werte) if werte else None

    def reservoir_werte(eintraege, ev, konf, jetzt, tz, tage, stand=None):
        """Geschätzter Füllstand des aktuellen Reservoirs (braucht schneiden()) → (Sensorwerte, Wechsel, Basis).

        Basis ist der zuletzt eingetragene Pumpenwert (danach Abgegebenes abgezogen), sonst die Füllmenge: eingetragen
        oder – ohne Eintrag – die des vorigen Reservoirs. Basis-Zeit = ab wann die Abgaben vollständig da sein müssen.
        """
        s = {"reservoir_fuellstand": {"wert": None}, "reservoir_leer": {"wert": None},
             "reservoir_korrektur": {"wert": None}, "reservoir_fuellmenge": {"wert": None}}
        w = reservoir_wechsel(eintraege, ev, jetzt)
        if w is None:
            s["reservoir_fuellstand"]["hinweis"] = "noch kein Reservoirwechsel bekannt"
            return s, None, None
        wk = _iso(w)
        eingaben = (konf or {}).get("eingaben") or {}
        eing = eingaben.get(wk) if isinstance(eingaben.get(wk), dict) else {}
        vorige = None
        for key in sorted(eingaben.keys(), reverse=True):
            m = _zahl((eingaben[key] or {}).get("menge"))
            if key < wk and m:
                vorige = m
                break
        bas, bol, bef = verbrauch(eintraege, w, jetzt)
        kz = _p(eing.get("zeit"))
        pumpe = _zahl(eing.get("pumpe"))
        menge = _zahl(eing.get("menge"))
        basis = w
        if pumpe is not None and kz is not None and w <= kz <= jetzt + datetime.timedelta(minutes=5):
            b2, o2, f2 = verbrauch(eintraege, kz, jetzt)
            wert = pumpe - (b2 + o2 + f2)
            basis = kz
            quelle = "Pumpenwert %s IE vom %s" % (_zahltext(pumpe), kz.astimezone(tz).strftime("%d.%m. %H:%M"))
        elif menge:
            wert = menge - (bas + bol + bef)
            quelle = "eingetragene Füllmenge %s IE" % _zahltext(menge)
        elif vorige:
            menge = vorige
            wert = menge - (bas + bol + bef)
            quelle = "Füllmenge vom vorigen Reservoir (%s IE)" % _zahltext(round(menge))
        else:
            wert = None
            quelle = "Füllmenge unbekannt – Pumpenwert eintragen"
        tdd = tagesinsulin(tage, jetzt, tz)
        stunden = (jetzt - w).total_seconds() / 3600.0
        if tdd is None and stunden >= 6:
            tdd = (bas + bol) * 24.0 / stunden
        s["reservoir_fuellstand"] = {
            "wert": None, "gewechselt": wk, "fuellmenge": _r(menge), "verbraucht": _r(bas + bol + bef),
            "davon_basal": _r(bas), "davon_bolus": _r(bol), "davon_befuellen": _r(bef), "quelle": quelle,
            "pumpenwert": pumpe, "pumpenwert_zeit": eing.get("zeit") if pumpe is not None else None,
            "abweichung_beim_eintrag": eing.get("abweichung") if pumpe is not None else None,
            "verbrauch_pro_tag": _r(tdd), "reicht_noch_stunden": None, "daten_bis": stand}
        if menge:
            s["reservoir_fuellmenge"] = {"wert": int(round(min(max(menge, 20.0), 300.0))), "gewechselt": wk,
                                         "ermittelt": "aus Pumpenwert" if pumpe is not None else (
                                             "eingetragen" if eing.get("menge") else "vom vorigen Reservoir")}
        if wert is None:
            return s, w, basis
        if wert < 0:
            s["reservoir_fuellstand"]["hinweis"] = "Rechnung unter 0 – die Füllmenge war wohl größer; Pumpenwert eintragen"
        wert = max(wert, 0.0)
        s["reservoir_fuellstand"]["wert"] = round(wert, 1)
        if menge:
            s["reservoir_fuellstand"]["prozent"] = int(round(min(wert * 100.0 / menge, 100.0)))
        s["reservoir_korrektur"] = {"wert": int(round(min(wert, 300.0))), "geschaetzt": round(wert, 1)}
        if tdd and tdd > 0:
            h = wert * 24.0 / tdd
            s["reservoir_fuellstand"]["reicht_noch_stunden"] = round(h, 1)
            leer = (jetzt + datetime.timedelta(hours=h)).replace(second=0, microsecond=0)
            s["reservoir_leer"] = {"wert": _iso(leer), "reicht_noch_stunden": round(h, 1),
                                   "verbrauch_pro_tag": round(tdd, 1), "fuellstand": round(wert, 1)}
        return s, w, basis

    def vor_basis(eintraege, basis):
        """Liegen Abgaben vor der Basis-Zeit im Speicher (also lückenlos seit dem Wechsel)?"""
        return any([e["k"] in RES_ARTEN and e["k"] != "reservoir" and _t(e) < basis for e in eintraege])

    def reservoir_unbekannt(rs, hinweis):
        rs["reservoir_fuellstand"].update({"wert": None, "hinweis": hinweis, "prozent": None, "reicht_noch_stunden": None})
        rs["reservoir_leer"] = {"wert": None}
        rs["reservoir_korrektur"] = {"wert": None}

    # ----- Aktionen ----------------------------------------------------------------------------------------
    def verarbeiten():
        jetzt = _p(a["jetzt"])
        tz = ZoneInfo(a["zone"])
        k = kompakt(a.get("daten") or {})
        neu = k["neu"]
        # Zeitraum, den die Antwort vollständig abdeckt (Basal ist an der UTC-Tagesgrenze zugeschnitten)
        starts = [_t(e) for e in neu.values() if e["k"] == "basal"] or [_t(e) for e in neu.values() if e["k"] == "cbg"]
        abdeckung = min(starts) if starts else None
        grenze = jetzt - datetime.timedelta(hours=50)
        # Insulinabgaben bleiben bis 6 h vor dem letzten Reservoirwechsel (Füllstand), höchstens 7 Tage
        wr = reservoir_wechsel([x for x in (a.get("speicher") or {}).values() if _t(x)] + list(neu.values()),
                               a.get("ereignisse"), jetzt)
        grenze_res = grenze
        if wr is not None:
            grenze_res = max(min(grenze, wr - datetime.timedelta(hours=6)), jetzt - datetime.timedelta(days=7))

        def behalten(e, te):
            return te >= (grenze_res if e["k"] in RES_ARTEN else grenze)

        sp = {}
        for key, e in (a.get("speicher") or {}).items():
            te = _t(e)
            if te is None or not behalten(e, te):
                continue
            if abdeckung is not None and te >= abdeckung and key not in neu:
                continue  # nicht mehr geliefert → weg
            sp[key] = e
        for key, e in neu.items():
            if behalten(e, _t(e)):
                sp[key] = e
        verknuepfen(sp)
        alle = sorted(sp.items(), key=lambda kv: kv[1]["t"])
        eintraege = [e for _, e in alle]
        basal = [e for e in eintraege if e["k"] == "basal"]
        schneiden(basal)
        ev = mischen(a.get("ereignisse"), letzte(alle))
        heute0 = _mitternacht(jetzt.astimezone(tz).date(), tz)
        h = tag(eintraege, heute0, jetzt)
        s = {"insulin_heute": {"wert": round(h["ins"], 2), "bolus": round(h["bol"], 2), "basal": round(h["bas"], 2),
                               "anzahl_boli": h["n_bol"], "mahlzeitenboli": round(h["bol_mahl"], 2)},
             "bolus_heute": {"wert": round(h["bol"], 2), "anzahl": h["n_bol"], "automatisch": round(h["bol_auto"], 2),
                             "mahlzeit": round(h["bol_mahl"], 2), "von_hand": round(h["bol_hand"], 2)},
             "basal_heute": {"wert": round(h["bas"], 2)},
             "kh_heute": {"wert": round(h["kh"] + h["kh_extra"], 1), "mahlzeiten": h["n_mahl"],
                          "extra_kh": round(h["kh_extra"], 1)},
             "extra_kh_heute": {"wert": round(h["kh_extra"], 1), "anzahl": h["n_extra"]},
             "alarme_heute": {"wert": h["alarme"], "hypo": h["hypo"], "hyper": h["hyper"], "geraet": h["geraet"],
                              "warnungen": h["warnungen"], "alarme": h["alarme"] - h["warnungen"]},
             "hypo_alarme_heute": {"wert": h["hypo"]}, "hyper_alarme_heute": {"wert": h["hyper"]}}
        s.update(stat_werte("heute", [h], "heute"))
        g = glukose(eintraege)
        if g:
            s["glukose"] = g
        boli = [e for e in eintraege if e["k"] == "bolus" and e["ie"] > 0]
        if boli:
            b = boli[-1]
            s["letzter_bolus"] = {"wert": b["ie"], "zeit": b["t"],
                                  "art": "Mahlzeit" if b.get("kh") else ("Automatisch" if b.get("art") == "auto" else "Von Hand"),
                                  "insulin_aktiv_dabei": b.get("iob")}
            if b.get("soll") is not None:
                s["letzter_bolus"]["geplant"] = b["soll"]
            if b.get("bip") and b.get("teil"):
                s["letzter_bolus"]["teil"] = b["teil"]
        mit_iob = [e for e in eintraege if e["k"] == "bolus" and e.get("iob") is not None]
        if mit_iob:
            s["insulin_aktiv"] = {"wert": mit_iob[-1]["iob"], "zeit": mit_iob[-1]["t"]}
        lauf = [e for e in basal if _t(e) <= jetzt]
        if lauf:
            e = lauf[-1]
            modus = {"automated": "Automatik (Regelkreis)", "scheduled": "Sicherheitsbasal",
                     "temp": "Temporär"}.get(e.get("art"), e.get("art"))
            s["basal"] = {"wert": e["rate"], "seit": e["t"], "laeuft": e["_ende"] >= jetzt, "modus": modus}
            seit = e["t"]
            for x in reversed(lauf[:-1]):
                if x.get("art") != e.get("art"):
                    break
                seit = x["t"]
            s["loop_aktiv"] = {"wert": "ON" if e.get("art") == "automated" else "OFF", "modus": modus, "seit": seit,
                               "daten_aktuell": e["_ende"] >= jetzt}
        mahl = [e for e in eintraege if e["k"] in ("mahlzeit", "kh_extra")]
        if mahl:
            m = mahl[-1]
            s["letzte_kh"] = {"wert": m["kh"], "zeit": m["t"], "art": "Mahlzeit" if m["k"] == "mahlzeit" else "Extra-KH"}
        m = ev.get("mahlzeit")
        if m:
            w = {"wert": m["kh"], "zeit": m["t"], "fettreich": m.get("fett"), "empfohlen_ie": m.get("empf")}
            gefunden = [sp.get("bolus-" + i) for i in (m.get("ids") or []) if sp.get("bolus-" + i)]
            if gefunden:
                bips = set([x.get("bip") for x in gefunden if x.get("bip")])
                teile = {id(x): x for x in gefunden}
                for x in sp.values():
                    if x["k"] == "bolus" and x.get("bip") and x.get("bip") in bips:
                        teile[id(x)] = x
                w["abgegeben_ie"] = round(sum([x["ie"] for x in teile.values()]), 2)
                w["bolus"] = "zweigeteilt" if bips else "einmal"
            s["letzte_mahlzeit"] = w
        x = ev.get("extra_kh")
        if x:
            s["letzte_extra_kh"] = {"wert": x["kh"], "zeit": x["t"], "vom_system_empfohlen": x.get("art") == "auto"}
        alarme = [e for e in eintraege if e["k"] == "alarm"]
        al = alarme[-1] if alarme else ev.get("alarm")
        if al:
            s["letzter_alarm"] = {"wert": al.get("text"), "zeit": al["t"], "code": al.get("code"),
                                  "stufe": {"alert": "Warnung", "alarm": "Alarm"}.get(al.get("stufe"), al.get("stufe")),
                                  "quittiert": {"acknowledged": "ja"}.get(al.get("quittiert"), al.get("quittiert") or "nein"),
                                  "art": {"hypo": "Hypo", "hyper": "Hyper", "geraet": "Gerät"}[_alarmart(al)],
                                  "heute": h["alarme"]}
        if ev.get("reservoir"):
            s["reservoir_gewechselt"] = {"wert": ev["reservoir"]["t"]}
        if ev.get("katheter"):
            s["katheter_gewechselt"] = {"wert": ev["katheter"]["t"], "volumen_ie": ev["katheter"].get("vol"),
                                        "schlauch_befuellt": (ev.get("schlauch") or {}).get("t")}
        if ev.get("sensorstart"):
            s["sensor_gestartet"] = {"wert": ev["sensorstart"]["t"], "aufwaermen_bis": ev["sensorstart"].get("ende"),
                                     "modell": ev["sensorstart"].get("modell") or None}
        if ev.get("sport"):
            sp_e = ev["sport"]
            s["letzte_sportankuendigung"] = {"wert": sp_e["t"], "intensitaet": STUFE.get(sp_e.get("stufe"), sp_e.get("stufe")),
                                             "dauer_min": sp_e.get("min"), "bis": sp_e.get("ende")}
        if ev.get("bz"):
            s["letzte_bz_messung"] = {"wert": ev["bz"]["wert"], "zeit": ev["bz"]["t"]}
        if ev.get("spuelung"):
            s["letzte_spuelung"] = {"wert": ev["spuelung"]["t"], "volumen_ie": ev["spuelung"].get("vol")}
        zeiten = [e["t"] for e in eintraege]
        if zeiten:
            s["letzte_daten"] = max(zeiten)
        # Reservoir-Füllstand; fehlen Abgaben seit dem Wechsel im Speicher → beim nächsten Abruf einmal nachladen
        rs, wr, basis = reservoir_werte(eintraege, ev, a.get("reservoir"), jetzt, tz, a.get("tage"),
                                        max(zeiten) if zeiten else None)
        nachladen = None
        if wr is not None:
            if wr < jetzt - datetime.timedelta(days=7):
                reservoir_unbekannt(rs, "letzter Reservoirwechsel vor über 7 Tagen – Pumpenwert eintragen")
            elif not vor_basis(eintraege, basis):
                if a.get("nachgeladen_fuer") != _iso(wr):
                    nachladen = {"ab": _iso(max(basis - datetime.timedelta(hours=6), jetzt - datetime.timedelta(days=7))),
                                 "fuer": _iso(wr)}
                    reservoir_unbekannt(rs, "Abgaben seit dem Reservoirwechsel werden nachgeladen")
                else:
                    rs["reservoir_fuellstand"]["hinweis"] = "Abgaben seit dem Reservoirwechsel nicht ganz vollständig"
        s.update(rs)

        # Nightscout-Behandlungen: neu oder geändert (Signatur), ab ns_ab; dazu der jüngste Reservoir-,
        # Katheter- und Sensorwechsel, auch wenn er älter ist (für die Altersanzeige in Nightscout)
        ns_ab = _p(a["ns_ab"])
        hochgeladen = a.get("hochgeladen") or {}
        docs = []
        erledigt = set()
        kandidaten = [(key, e) for key, e in alle if _t(e) >= ns_ab]
        schon = set([key for key, e in kandidaten])
        for name in ("reservoir", "katheter", "sensorstart"):
            e = ev.get(name)
            if e and e.get("key") and e["key"] not in schon:
                kandidaten.append((e["key"], e))
        for key, e in kandidaten:
            if key in erledigt:
                continue
            erledigt.add(key)
            d = ns_doc(e)
            if not d:
                continue
            d.update({"created_at": e["t"], "enteredBy": "YourLoops", "yl_id": key})
            sig = json.dumps(d, sort_keys=True)
            if hochgeladen.get(key) != sig:
                docs.append({"key": key, "sig": sig, "doc": d})
        for e in basal:
            e.pop("_ende", None)
        # Hochgeladen-Liste: Einträge älter als 8 Tage vergessen (außer den jüngsten Wechseln)
        grenze_ns = _iso(jetzt - datetime.timedelta(days=8))
        behalten = set([e.get("key") for e in ev.values() if isinstance(e, dict)])
        hoch = {}
        for key, sig in hochgeladen.items():
            try:
                if key in behalten or json.loads(sig).get("created_at", "") >= grenze_ns:
                    hoch[key] = sig
            except Exception:
                pass
        ein = k["extra"].get("einstellungen")
        return {"speicher": sp, "sensoren": s, "ns": docs, "arten": k["extra"]["arten"],
                "geraet": ein["geraet"] if ein else None, "einstellungen": ein,
                "aenderungen": k["extra"].get("aenderungen"), "hochgeladen": hoch,
                "abdeckung": _iso(abdeckung) if abdeckung else None, "ereignisse": ev, "nachladen": nachladen}

    def tage_plan():
        tz = ZoneInfo(a["zone"])
        jetzt = _p(a["jetzt"])
        heute = jetzt.astimezone(tz).date()
        tage = a.get("tage") or {}
        beginn = _p(a.get("beginn"))
        erster = beginn.astimezone(tz).date() if beginn else heute - datetime.timedelta(days=14)
        erster = max(erster, heute - datetime.timedelta(days=int(a.get("max_tage") or 400)))
        noetig = []
        d = heute - TAG
        while d >= erster:
            agg = tage.get(d.isoformat())
            if a.get("erzwingen") or not agg or agg.get("f") != a.get("format"):
                noetig.append(d)
            else:
                berechnet = _p(agg.get("berechnet"))
                ende = _mitternacht(d + TAG, tz)
                if berechnet is None or (berechnet < ende + datetime.timedelta(hours=6)
                                         and jetzt - berechnet >= datetime.timedelta(minutes=55)):
                    noetig.append(d)
            d -= TAG
        bloecke = []
        for d in noetig:  # neueste zuerst
            if bloecke and (bloecke[-1][-1] - d).days == 1 and len(bloecke[-1]) < int(a.get("block") or 7):
                bloecke[-1].append(d)
            else:
                bloecke.append([d])
        aus = []
        for bl in bloecke:
            aus.append({"tage": [x.isoformat() for x in sorted(bl)], "start": _iso(_mitternacht(min(bl), tz)),
                        "ende": _iso(_mitternacht(max(bl) + TAG, tz))})
        return {"bloecke": aus, "anzahl_tage": len(noetig), "erster": erster.isoformat()}

    def tage_berechnen():
        tz = ZoneInfo(a["zone"])
        jetzt = _p(a["jetzt"])
        k = kompakt(a.get("daten") or {})
        sp = k["neu"]
        verknuepfen(sp)
        alle = sorted(sp.items(), key=lambda kv: kv[1]["t"])
        eintraege = [e for _, e in alle]
        schneiden([e for e in eintraege if e["k"] == "basal"])
        erg = {}
        for key in a.get("tage") or []:
            d = datetime.date.fromisoformat(key)
            start = _mitternacht(d, tz)
            ende = _mitternacht(d + TAG, tz)
            if ende > jetzt:
                continue
            agg = tag(eintraege, start, ende)
            agg["f"] = a.get("format")
            agg["berechnet"] = _iso(jetzt)
            erg[key] = agg
        ev = letzte(alle)
        for e in eintraege:
            e.pop("_ende", None)
        zeiten = [[_iso(_mitternacht(datetime.date.fromisoformat(d), tz)),
                   _iso(_mitternacht(datetime.date.fromisoformat(d) + TAG, tz))] for d in erg]
        return {"tage": erg, "ereignisse": ev, "aenderungen": k["extra"].get("aenderungen"),
                "eintraege": {key: e for key, e in alle if e["k"] not in ("cbg", "basal", "bolus", "iob")},
                "zeiten": zeiten}

    def zeitraeume():
        tz = ZoneInfo(a["zone"])
        jetzt = _p(a["jetzt"])
        heute = jetzt.astimezone(tz).date()
        tage = a.get("tage") or {}
        w = {}
        for p, n in (("7_tage", 7), ("14_tage", 14)):
            liste = [(heute - datetime.timedelta(days=i)).isoformat() for i in range(1, n + 1)]
            aggs = [tage[x] for x in liste if x in tage]
            text = (heute - datetime.timedelta(days=n)).strftime("%d.%m.") + "–" + (heute - TAG).strftime("%d.%m.%Y")
            w.update(stat_werte(p, aggs, text, n))
        return w

    def lz_zeilen():
        tz = ZoneInfo(a["zone"])
        tage = a.get("tage") or {}
        importiert = a.get("importiert") or {}
        signaturen = {}
        zeilen = {m[0]: [] for m in LZ}
        for key in sorted(tage.keys()):
            k = kennzahlen([tage[key]])
            werte = {m[0]: k.get(m[0]) for m in LZ}
            sig = json.dumps(werte, sort_keys=True)
            signaturen[key] = sig
            if importiert.get(key) == sig:
                continue
            start = _mitternacht(datetime.date.fromisoformat(key), tz).isoformat()
            for m in LZ:
                if werte[m[0]] is not None:
                    zeilen[m[0]].append([start, werte[m[0]]])
        metriken = [{"id": m[0], "name": "YourLoops " + m[1] + " (Tag)", "einheit": m[2], "zeilen": zeilen[m[0]]}
                    for m in LZ if zeilen[m[0]]]
        return {"metriken": metriken, "signaturen": signaturen}

    def zeitwerte():
        jetzt = _p(a["jetzt"])
        tz = ZoneInfo(a["zone"])
        ev = a.get("ereignisse") or {}
        w = {}

        def aktiv(e):
            if not e:
                return False
            t0 = _p(e.get("t"))
            t1 = _p(e.get("ende"))
            return bool(t0 and t1 and t0 <= jetzt < t1)

        for art, key in (("zen", "zen_modus"), ("vertraulich", "vertraulicher_modus"), ("nacht", "nachtmodus"),
                         ("energiesparen", "energiesparmodus"), ("gleich_essen", "gleich_essen")):
            e = ev.get("modus_" + art)
            w[key] = {"wert": "ON" if aktiv(e) else "OFF", "zuletzt": e.get("t") if e else None,
                      "bis": e.get("ende") if e else None}
        e = ev.get("sport")
        w["sport_angekuendigt"] = {"wert": "ON" if aktiv(e) else "OFF", "zuletzt": e.get("t") if e else None,
                                   "bis": e.get("ende") if e else None,
                                   "intensitaet": STUFE.get(e.get("stufe"), e.get("stufe")) if e else None}
        e = ev.get("sensorstart")
        w["sensor_waermt_auf"] = {"wert": "ON" if aktiv(e) else "OFF", "seit": e.get("t") if e else None,
                                  "bis": e.get("ende") if e else None}
        sb = (a.get("einstellungen") or {}).get("sicherheitsbasal") or []
        if sb:
            lokal = jetzt.astimezone(tz)
            minute = lokal.hour * 60 + lokal.minute
            rate = sb[-1][1]
            for x in sb:
                if x[0] <= minute:
                    rate = x[1]
            summe = 0.0
            for i, x in enumerate(sb):
                bis = sb[i + 1][0] if i + 1 < len(sb) else 1440
                summe += x[1] * (bis - x[0]) / 60.0
            w["sicherheitsbasal"] = {"wert": rate, "summe_24h": round(summe, 2),
                                     "profil": {"%02d:%02d" % (x[0] // 60, x[0] % 60): x[1] for x in sb}}
        return w

    def info():
        tz = ZoneInfo(a["zone"])
        ein = a.get("einstellungen") or {}
        namen = a.get("parameter_namen") or {}
        profil = a.get("profil") or {}
        w = {}
        entdecken = []
        roh = list(ein.get("historie") or []) + list(a.get("aenderungen") or [])
        aend = []
        for h in sorted(roh, key=lambda x: str(x.get("zeit") or ""), reverse=True):
            if not h.get("name"):
                continue
            # dieselbe Änderung kommt aus zwei Quellen mit wenigen Minuten Abstand → nur einmal zählen
            t = _p(h.get("zeit"))
            doppelt = False
            for h2 in aend:
                if (h2["name"] == h["name"] and _zahltext(h2.get("alt")) == _zahltext(h.get("alt"))
                        and _zahltext(h2.get("neu")) == _zahltext(h.get("neu"))):
                    t2 = _p(h2.get("zeit"))
                    if t is None or t2 is None or abs((t2 - t).total_seconds()) <= 900:
                        doppelt = True
                        break
            if not doppelt:
                aend.append(h)
        letzte_je = {}
        for h in aend:
            letzte_je.setdefault(h["name"], h)

        def anzeigename(name):
            return (namen.get(name) or {}).get("name") or name

        def einheit(roh_einheit, name=None):
            m = namen.get(name) or {}
            if m.get("einheit"):
                return m["einheit"]
            e = str(roh_einheit or "").strip()
            return EINHEIT.get(e, e) or None

        for p in ein.get("parameter") or []:
            name = p.get("name")
            m = namen.get(name) or {}
            schl = m.get("key") or re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")
            v = _zahl(p.get("wert"))
            wert = p.get("wert") if v is None else (int(round(v)) if abs(v - round(v)) < 1e-9 else round(v, 3))
            attr = {"parameter": name, "seit": p.get("seit")}
            h = letzte_je.get(name)
            if h:
                attr["vorher"] = _zahltext(h.get("alt"))
                attr["geaendert"] = h.get("zeit")
            w["einst_" + schl] = dict(attr, wert=wert)
            entdecken.append({"key": "einst_" + schl, "name": anzeigename(name), "einheit": einheit(p.get("einheit"), name),
                              "dc": m.get("dc"), "icon": m.get("icon") or "mdi:tune-variant"})
        if aend:
            def text(h):
                t = _p(h.get("zeit"))
                eh = einheit(h.get("einheit"), h.get("name"))
                return "%s %s: %s → %s%s" % (t.astimezone(tz).strftime("%d.%m.%Y %H:%M") if t else "?",
                                             anzeigename(h["name"]), _zahltext(h.get("alt")), _zahltext(h.get("neu")),
                                             (" " + eh) if eh else "")
            h = aend[0]
            t = _p(h.get("zeit"))
            w["letzte_einstellungsaenderung"] = {"wert": _iso(t) if t else None, "parameter": anzeigename(h["name"]),
                                                 "alt": _zahltext(h.get("alt")), "neu": _zahltext(h.get("neu")),
                                                 "einheit": einheit(h.get("einheit"), h.get("name")),
                                                 "verlauf": [text(x) for x in aend[:20]], "anzahl": len(aend)}
        inf = ein.get("info") or {}
        pu = inf.get("pumpe") or {}
        if pu.get("modell") or pu.get("hersteller"):
            w["pumpe"] = {"wert": " ".join([x for x in (pu.get("hersteller"), pu.get("modell")) if x]),
                          "firmware": pu.get("firmware")}
        cg = inf.get("cgm") or {}
        if cg.get("modell") or cg.get("hersteller"):
            w["cgm"] = {"wert": " ".join([x for x in (cg.get("hersteller"), cg.get("modell")) if x]),
                        "transmitter_firmware": cg.get("transmitter_firmware"), "api_version": cg.get("api"),
                        "sensor_ende": cg.get("sensor_ende"), "transmitter_ende": cg.get("transmitter_ende"),
                        "transmitter_id": cg.get("transmitter_id")}
        sw = inf.get("software") or {}
        if sw.get("version"):
            teile = str(sw["version"]).split("-", 1)
            w["software"] = {"wert": teile[0], "variante": teile[1] if len(teile) > 1 else None, "system": sw.get("name")}
        a1c = profil.get("a1c") if isinstance(profil.get("a1c"), dict) else {}
        if _zahl(a1c.get("value")) is not None:
            w["hba1c"] = {"wert": _zahl(a1c.get("value")), "datum": a1c.get("date")}
        mon = profil.get("ueberwachung") if isinstance(profil.get("ueberwachung"), dict) else {}
        if mon:
            faktor = 18.0182 if str(mon.get("bgUnit") or "").lower().startswith("mmol") else 1.0

            def mg(feld):
                v = _zahl(mon.get(feld))
                return int(round(v * faktor)) if v is not None else None

            def pz(feld):
                v = _zahl(mon.get(feld))
                return None if v is None else (int(v) if v == int(v) else v)

            teile = []
            for feld, txt in (("hypoThreshold", "Hypo"), ("hyperThreshold", "Hyper"),
                              ("outOfRangeThreshold", "außerhalb"), ("nonDataTxThreshold", "Datenlücken")):
                if pz(feld) is not None:
                    teile.append("%s > %s %%" % (txt, pz(feld)))
            w["fernueberwachung"] = {"wert": " · ".join(teile) or "eingerichtet", "sehr_niedrig": mg("veryLowBg"),
                                     "niedrig": mg("lowBg"), "hoch": mg("highBg"), "sehr_hoch": mg("veryHighBg"),
                                     "warnung_zeit_unter_bereich_prozent": pz("hypoThreshold"),
                                     "warnung_zeit_ueber_bereich_prozent": pz("hyperThreshold"),
                                     "warnung_zeit_ausserhalb_prozent": pz("outOfRangeThreshold"),
                                     "warnung_datenluecken_prozent": pz("nonDataTxThreshold")}
        if _p(profil.get("daten_seit")):
            w["daten_seit"] = {"wert": _iso(_p(profil["daten_seit"]))}
        return {"werte": w, "entdecken": entdecken}

    def reservoir():
        """Pumpenwert (fuellstand) oder Füllmenge (fuellmenge) für das Reservoir eintragen, das zur Zeit lief."""
        jetzt = _p(a["jetzt"])
        tz = ZoneInfo(a["zone"])
        eintraege = [x for _, x in sorted((a.get("speicher") or {}).items(), key=lambda kv: kv[1]["t"])]
        schneiden([x for x in eintraege if x["k"] == "basal"])
        ev = a.get("ereignisse") or {}
        konf = json.loads(json.dumps(a.get("reservoir") or {}))
        stand = max([x["t"] for x in eintraege]) if eintraege else None

        def antwort(ok, text, **extra):
            s, _w, _b = reservoir_werte(eintraege, ev, konf, jetzt, tz, a.get("tage"), stand)
            for x in eintraege:
                x.pop("_ende", None)
            return dict(extra, ok=ok, text=text, sensoren=s, reservoir=konf)

        zeit = jetzt
        roh = a.get("zeit")
        if roh not in (None, ""):
            try:
                zeit = datetime.datetime.fromisoformat(str(roh).strip().replace("Z", "+00:00"))
            except ValueError:
                return antwort(False, "Zeit nicht lesbar – Beispiel: 2026-11-25 06:59")
            zeit = (zeit if zeit.tzinfo else zeit.replace(tzinfo=tz)).astimezone(UTC)
            if zeit > jetzt + datetime.timedelta(minutes=5):
                return antwort(False, "Die Zeit liegt in der Zukunft")
        pumpe = _zahl(str(a.get("fuellstand")).replace(",", ".")) if a.get("fuellstand") not in (None, "") else None
        menge = _zahl(str(a.get("fuellmenge")).replace(",", ".")) if a.get("fuellmenge") not in (None, "") else None
        if pumpe is None and menge is None:
            return antwort(False, "Bitte fuellstand (Wert von der Pumpe) oder fuellmenge angeben (Zahl in IE)")
        w = reservoir_wechsel(eintraege, ev, zeit)
        if w is None:
            return antwort(False, "Noch kein Reservoirwechsel bekannt")
        if w < jetzt - datetime.timedelta(days=7):
            return antwort(False, "Der Reservoirwechsel liegt mehr als 7 Tage zurück")
        wk = _iso(w)
        vorher, _w, _b = reservoir_werte(eintraege, ev, konf, zeit, tz, a.get("tage"), stand)
        geschaetzt = vorher["reservoir_fuellstand"].get("wert")
        eintrag = {"eingetragen": _iso(jetzt)}
        lokal = zeit.astimezone(tz).strftime("%d.%m. %H:%M")
        if pumpe is not None:
            if not 0 <= pumpe <= 400:
                return antwort(False, "Pumpenwert muss zwischen 0 und 400 IE liegen")
            bas, bol, bef = verbrauch(eintraege, w, zeit)
            eintrag.update({"pumpe": round(pumpe, 1), "zeit": _iso(zeit),
                            "menge": round(pumpe + bas + bol + bef, 1) if vor_basis(eintraege, w) else None})
            if geschaetzt is not None:
                eintrag["abweichung"] = round(pumpe - geschaetzt, 1)
            text = "Pumpenwert %s IE (%s) übernommen" % (_zahltext(round(pumpe, 1)), lokal)
            if eintrag["menge"] is not None:
                text += ", Füllmenge beim Wechsel am %s also etwa %s IE" % (
                    w.astimezone(tz).strftime("%d.%m. %H:%M"), _zahltext(round(eintrag["menge"])))
            if geschaetzt is not None:
                text += "; geschätzt waren %s IE" % _zahltext(round(geschaetzt))
        else:
            if not 20 <= menge <= 400:
                return antwort(False, "Füllmenge muss zwischen 20 und 400 IE liegen")
            eintrag["menge"] = round(menge, 1)
            text = "Füllmenge %s IE für das Reservoir vom %s übernommen" % (
                _zahltext(round(menge, 1)), w.astimezone(tz).strftime("%d.%m. %H:%M"))
        konf.setdefault("eingaben", {})[wk] = eintrag
        for key in sorted(konf["eingaben"].keys())[:-10]:
            del konf["eingaben"][key]
        return antwort(True, text + ".", eintrag=dict(eintrag, gewechselt=wk))

    aktionen = {"verarbeiten": verarbeiten, "tage_plan": tage_plan, "tage_berechnen": tage_berechnen,
                "zeitraeume": zeitraeume, "lz_zeilen": lz_zeilen, "zeitwerte": zeitwerte, "info": info,
                "reservoir": reservoir}
    return aktionen[aktion]()

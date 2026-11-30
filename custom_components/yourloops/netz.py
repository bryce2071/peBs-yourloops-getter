"""Zugriff auf YourLoops (Anmeldung bei Auth0, Daten) und Nightscout – aus der Pyscript-Fassung 2.2.0 übernommen.

Blockierende Funktionen mit ``requests``; laufen im Executor. Fehlertexte enthalten weder Passwort noch Token.
"""

# ruff: noqa
from __future__ import annotations


def auth(aktion: str, a: dict, k: dict) -> dict:  # noqa: C901, PLR0911, PLR0915
    """Anmeldung bei Auth0 (auth.diabeloop.com) – läuft im Executor.

    aktion "start":    authorize mit gespeicherten Geräte-Cookies → ggf. Passwort → ggf. E-Mail-Code-Seite.
    aktion "code":     E-Mail-Code für eine offene Anmeldung absenden („Gerät merken“ angehakt).
    aktion "erneuern": Access-Token per Refresh-Token erneuern.
    Gibt nie das Passwort zurück; Fehlertexte enthalten keine URLs mit Geheimnissen.
    """
    import base64
    import hashlib
    import html as htmlmod
    import re
    import secrets
    import time
    import urllib.parse
    import requests

    AUTH, CLIENT_ID, AUDIENCE, REDIRECT, UA = k["AUTH"], k["CLIENT_ID"], k["AUDIENCE"], k["REDIRECT"], k["UA"]
    UMLEITUNG = (301, 302, 303, 307, 308)

    def _session(cookies):
        s = requests.Session()
        s.headers.update({"User-Agent": UA, "Accept-Language": "de-DE,de;q=0.9,en;q=0.8"})
        for c in cookies or []:
            try:
                s.cookies.set(c["name"], c["value"], domain=c.get("domain") or "", path=c.get("path") or "/")
            except Exception:
                pass
        return s

    def _cookies(s):
        aus = []
        for c in s.cookies:
            aus.append({"name": c.name, "value": c.value, "domain": c.domain, "path": c.path, "expires": c.expires})
        return aus

    def _pfad(url):
        return urllib.parse.urlparse(url).path

    def _fehlertext(seite):
        for muster in (r'id="error-element-[^"]*"[^>]*>(.*?)</', r'class="[^"]*ulp-input-error-message[^"]*"[^>]*>(.*?)</',
                       r'class="[^"]*ulp-error-info[^"]*"[^>]*>(.*?)</', r'id="prompt-alert"[^>]*>(.*?)</div>',
                       r'<h1[^>]*>(.*?)</h1>'):
            m = re.search(muster, seite or "", re.S | re.I)
            if m:
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", htmlmod.unescape(m.group(1)))).strip()
                if t:
                    return t[:200]
        return ""

    def _formular(seite):
        """Felder des Hauptformulars (data-form-primary) als dict, dazu Namen von Code- und Merken-Feld."""
        formen = re.findall(r"<form([^>]*)>(.*?)</form>", seite, re.S | re.I)
        inhalt = ""
        for kopf, koerper in formen:
            if "data-form-primary" in kopf:
                inhalt = koerper
                break
        if not inhalt and formen:
            inhalt = formen[0][1]
        felder = {}
        code_feld = None
        merken_feld = None
        for tag in re.findall(r"<input[^>]*>", inhalt, re.I):
            m = re.search(r'name="([^"]+)"', tag)
            if not m:
                continue
            name = htmlmod.unescape(m.group(1))
            typ = (re.search(r'type="([^"]+)"', tag) or [None, "text"])[1].lower()
            wert = re.search(r'value="([^"]*)"', tag)
            wert = htmlmod.unescape(wert.group(1)) if wert else ""
            if typ == "checkbox":
                if re.search(r"remember", name, re.I):
                    merken_feld = name
                continue
            if typ in ("text", "tel", "number") and re.search(r"code|otp", name, re.I):
                code_feld = name
                continue
            if typ == "hidden":
                felder[name] = wert
        return felder, code_feld, merken_feld

    def _weiter(s, url):
        for _ in range(10):
            if url.startswith(REDIRECT):
                return "ziel", url, None
            r = s.get(url, allow_redirects=False, timeout=30)
            if r.status_code in UMLEITUNG and r.headers.get("Location"):
                url = urllib.parse.urljoin(url, r.headers["Location"])
                continue
            return "seite", url, r
        return "schleife", url, None

    def _tauschen(s, url, zustand, verifier):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "error" in q:
            return {"ergebnis": "abgelehnt", "text": (q.get("error_description") or q["error"])[0][:200]}
        if q.get("state", [""])[0] != zustand or not q.get("code"):
            return {"ergebnis": "fehler", "text": "Antwort ohne gültigen Code"}
        r = requests.post(AUTH + "/oauth/token", timeout=30,
                          headers={"User-Agent": UA, "Origin": REDIRECT, "Content-Type": "application/json"},
                          json={"grant_type": "authorization_code", "client_id": CLIENT_ID, "code_verifier": verifier,
                                "code": q["code"][0], "redirect_uri": REDIRECT})
        if r.status_code != 200:
            return {"ergebnis": "fehler", "text": "Token: HTTP " + str(r.status_code) + " " + r.text[:150]}
        t = r.json()
        return {"ergebnis": "ok", "geraet": _cookies(s),
                "token": {"access_token": t.get("access_token"), "refresh_token": t.get("refresh_token"),
                          "ablauf": time.time() + int(t.get("expires_in") or 3600) - 120,
                          "laufzeit_s": int(t.get("expires_in") or 0), "scope": t.get("scope"),
                          "erneuert": time.time()}}

    def _seite_auswerten(s, art, url, r, zustand, verifier):
        if art == "ziel":
            return _tauschen(s, url, zustand, verifier)
        if art != "seite":
            return {"ergebnis": "unerwartet", "text": "Zu viele Weiterleitungen"}
        pfad = _pfad(url)
        if pfad.startswith("/u/mfa"):
            felder, code_feld, merken_feld = _formular(r.text)
            if not code_feld:
                return {"ergebnis": "unerwartet", "text": "Code-Seite ohne Eingabefeld (" + pfad + ")"}
            return {"ergebnis": "code_noetig", "offen": {
                "cookies": _cookies(s), "url": url, "felder": felder, "code_feld": code_feld,
                "merken_feld": merken_feld, "verifier": verifier, "zustand": zustand, "seit": time.time(),
                "versuche": 0, "seite": pfad, "hinweis": _fehlertext(r.text)}}
        return {"ergebnis": "unerwartet", "text": "Zwischenseite " + pfad + " (" +
                (_fehlertext(r.text) or "HTTP " + str(r.status_code)) + ")"}

    try:
        if aktion == "erneuern":
            r = requests.post(AUTH + "/oauth/token", timeout=30,
                              headers={"User-Agent": UA, "Origin": REDIRECT, "Content-Type": "application/json"},
                              json={"grant_type": "refresh_token", "client_id": CLIENT_ID,
                                    "refresh_token": a["refresh_token"]})
            if r.status_code == 200:
                t = r.json()
                return {"ergebnis": "ok", "token": {
                    "access_token": t.get("access_token"), "refresh_token": t.get("refresh_token") or a["refresh_token"],
                    "ablauf": time.time() + int(t.get("expires_in") or 3600) - 120,
                    "laufzeit_s": int(t.get("expires_in") or 0), "scope": t.get("scope"), "erneuert": time.time()}}
            if r.status_code in (400, 401, 403):
                return {"ergebnis": "abgelaufen", "text": r.text[:200]}
            return {"ergebnis": "fehler", "text": "Refresh: HTTP " + str(r.status_code)}

        if aktion == "start":
            verifier = secrets.token_urlsafe(64)
            challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
            zustand = secrets.token_urlsafe(24)
            params = {"client_id": CLIENT_ID, "redirect_uri": REDIRECT, "audience": AUDIENCE,
                      "scope": "openid profile email offline_access", "response_type": "code",
                      "response_mode": "query", "state": zustand, "nonce": secrets.token_urlsafe(16),
                      "code_challenge": challenge, "code_challenge_method": "S256"}
            s = _session(a.get("geraet"))
            art, url, r = _weiter(s, AUTH + "/authorize?" + urllib.parse.urlencode(params))
            if art == "seite" and _pfad(url).startswith("/u/login"):
                seite = r.text
                if r.status_code != 200 or 'name="password"' not in seite:
                    return {"ergebnis": "unerwartet", "text": "Login-Formular ohne Passwortfeld (HTTP " +
                            str(r.status_code) + ")"}
                if re.search(r'name="captcha"', seite):
                    return {"ergebnis": "captcha", "text": "YourLoops verlangt ein Captcha"}
                felder, _c, _m = _formular(seite)
                daten = dict(felder)
                daten.update({"username": a["email"], "password": a["passwort"], "action": "default"})
                r2 = s.post(url, data=daten, allow_redirects=False, timeout=30)
                if r2.status_code not in UMLEITUNG:
                    text = _fehlertext(r2.text)
                    if re.search(r'name="captcha"', r2.text):
                        return {"ergebnis": "captcha", "text": text or "YourLoops verlangt ein Captcha"}
                    if re.search(r"(gesperrt|blocked|too many|zu viele)", text, re.I):
                        return {"ergebnis": "gesperrt", "text": text}
                    return {"ergebnis": "abgelehnt", "text": text or ("Anmeldung abgelehnt (HTTP " +
                                                                       str(r2.status_code) + ")")}
                art, url, r = _weiter(s, urllib.parse.urljoin(url, r2.headers.get("Location", "")))
            return _seite_auswerten(s, art, url, r, zustand, verifier)

        if aktion == "code":
            o = a["offen"]
            s = _session(o.get("cookies"))
            daten = dict(o.get("felder") or {})
            daten[o["code_feld"]] = re.sub(r"\s+", "", str(a.get("code") or ""))
            if o.get("merken_feld"):
                daten[o["merken_feld"]] = "true"
            daten["action"] = "default"
            r = s.post(o["url"], data=daten, allow_redirects=False, timeout=30)
            if r.status_code not in UMLEITUNG:
                felder, code_feld, merken_feld = _formular(r.text)
                neu = dict(o)
                neu.update({"cookies": _cookies(s), "felder": felder or o.get("felder"),
                            "code_feld": code_feld or o["code_feld"], "merken_feld": merken_feld or o.get("merken_feld")})
                return {"ergebnis": "code_falsch", "text": _fehlertext(r.text) or "Code nicht angenommen",
                        "offen": neu}
            art, url, r = _weiter(s, urllib.parse.urljoin(o["url"], r.headers.get("Location", "")))
            return _seite_auswerten(s, art, url, r, o["zustand"], o["verifier"])

        return {"ergebnis": "fehler", "text": "unbekannte Aktion"}
    except requests.RequestException as err:
        return {"ergebnis": "netz", "text": type(err).__name__}


def api_get(token: str, pfad: str, params: dict | None, spur: str, k: dict) -> dict:
    import requests
    try:
        r = requests.get(k["API"] + pfad, params=params, timeout=90,
                         headers={"Authorization": "Bearer " + token, "x-tidepool-trace-session": spur,
                                  "Accept": "application/json", "User-Agent": k["UA"], "Origin": k["REDIRECT"]})
    except requests.RequestException as err:
        return {"status": 0, "text": type(err).__name__}
    if r.status_code == 200:
        try:
            return {"status": 200, "daten": r.json()}
        except Exception:
            return {"status": 200, "daten": None, "text": r.text[:300]}
    return {"status": r.status_code, "text": r.text[:300]}


def ns(basis: str, token: str, methode: str, pfad: str, daten: object = None) -> dict:
    """Nightscout-Anfrage mit Zugangstoken. Fehlertexte ohne URL (die enthält den Token)."""
    import requests
    try:
        r = requests.request(methode, basis.rstrip("/") + pfad, params={"token": token}, json=daten, timeout=60,
                             allow_redirects=False, headers={"Accept": "application/json"})
    except requests.RequestException as err:
        return {"status": 0, "text": type(err).__name__}
    try:
        inhalt = r.json()
    except Exception:
        inhalt = None
    return {"status": r.status_code, "daten": inhalt, "text": "" if inhalt is not None else r.text[:200]}

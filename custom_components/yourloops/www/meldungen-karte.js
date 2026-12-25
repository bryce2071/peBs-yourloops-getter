/* peBs YourLoops Meldungen – Liste, Auswertung und Diagramme aus yourloops.meldungen
 * type: custom:pebs-yourloops-meldungen-karte
 */
(() => {
  const TAG = "pebs-yourloops-meldungen-karte";
  if (customElements.get(TAG)) return;
  const STD = 3600e3, TAGMS = 24 * STD;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const zahl = (v, n = 0) => (v == null || !isFinite(v) ? "–" : v.toLocaleString("de-DE", { minimumFractionDigits: n, maximumFractionDigits: n }));
  const WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  const GRUPPEN = {
    hypo: ["Unterzucker", "mdi:arrow-down-bold-circle-outline"],
    hyper: ["Hoher Zucker", "mdi:arrow-up-bold-circle-outline"],
    geraet: ["Gerät", "mdi:alert-circle-outline"],
    wechsel: ["Wechsel", "mdi:swap-horizontal-circle-outline"],
    kh: ["Notfall-KH", "mdi:candy-outline"],
    modus: ["Modus", "mdi:tune-variant"],
    einstellung: ["Einstellung", "mdi:cog-outline"],
    sonst: ["Sonstiges", "mdi:dots-horizontal-circle-outline"],
  };
  const REIHEN = [["hypo", "Unterzucker", "--s1"], ["hyper", "Hoher Zucker", "--s2"], ["geraet", "Gerät", "--s3"]];
  const MODI = { zen: "Zen-Modus", vertraulich: "Vertraulicher Modus", nacht: "Nachtmodus", energiesparen: "Energiesparmodus", gleich_essen: "Gleich essen" };
  const STUFE = { low: "niedrig", medium: "mittel", high: "hoch" };

  const CSS = `
  :host{display:block;--s1:#257de0;--s2:#f47230;--s3:#00b894;--s0:#8d939b;--rand:var(--divider-color,#ddd);--t2:var(--secondary-text-color,#666);--fl:var(--ha-card-background,var(--card-background-color,#fff));
    color:var(--primary-text-color);-webkit-user-select:text;user-select:text}
  :host([dunkel]){--s1:#338ced;--s2:#e76624;--s3:#00a888}
  *{box-sizing:border-box}
  .alles{max-width:1500px;margin:0 auto;padding:12px;display:grid;gap:14px;overflow-anchor:none}
  .kopf{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
  h1{font-size:1.35rem;font-weight:500;margin:0;flex:1 1 220px} h2{font-size:1.05rem;font-weight:500;margin:0 0 8px}
  h3{font-size:.95rem;font-weight:500;margin:0 0 2px} .unter{color:var(--t2);font-size:.8rem;margin:0 0 6px}
  button{font:inherit;color:inherit;cursor:pointer;background:none;border:1px solid var(--rand);border-radius:18px;padding:6px 12px;min-height:36px}
  button[aria-pressed=true]{background:var(--primary-color);border-color:var(--primary-color);color:var(--text-primary-color,#fff)}
  button:focus-visible,input:focus-visible,summary:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
  .chips{display:flex;flex-wrap:wrap;gap:6px}
  .rund{border-radius:50%;width:40px;height:40px;padding:0;display:grid;place-items:center}
  .laedt ha-icon{animation:dreh 1s linear infinite}@keyframes dreh{to{transform:rotate(360deg)}}
  @media (prefers-reduced-motion:reduce){.laedt ha-icon{animation-duration:3s}}
  .karte{background:var(--fl);border:1px solid var(--rand);border-radius:var(--ha-card-border-radius,12px);padding:14px;min-width:0}
  .raster{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}
  .dia{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr))}
  .gruppe{margin-bottom:14px}.gruppe>summary{font-size:1.05rem;font-weight:500;padding:8px 2px;min-height:44px;display:flex;align-items:center;gap:8px;list-style:none}.gruppe>summary::-webkit-details-marker{display:none}.gruppe>summary::before{content:"▸";color:var(--primary-color);transition:transform .15s}.gruppe[open]>summary::before{transform:rotate(90deg)}
  .k .n{color:var(--t2);font-size:.85rem;display:flex;gap:6px;align-items:center}.k .w{font-size:1.5rem;font-weight:500;line-height:1.3}
  .k .z{font-size:.85rem;color:var(--t2);line-height:1.45}
  ul{margin:0;padding-left:20px;line-height:1.6}
  svg{display:block;width:100%;height:auto;overflow:visible} svg text{fill:var(--t2);font-size:11px;font-family:inherit} svg text.wert{fill:var(--primary-text-color)}
  .gitter{stroke:var(--rand);stroke-width:1}.mittel{stroke:var(--primary-text-color);stroke-width:1.5;stroke-dasharray:5 4}
  .treff{fill:transparent}.treff:hover,.treff.an{fill:var(--primary-text-color);fill-opacity:.07}
  .leg{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:.8rem;color:var(--t2);margin-bottom:4px}.leg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}
  .tip{position:fixed;z-index:9;background:var(--fl);border:1px solid var(--rand);border-radius:8px;padding:7px 10px;font-size:.85rem;line-height:1.4;box-shadow:0 3px 12px rgba(0,0,0,.3);pointer-events:none;max-width:260px}
  .such{position:relative;flex:1 1 220px}.such input{width:100%;font:inherit;color:inherit;background:transparent;border:1px solid var(--rand);border-radius:18px;padding:8px 40px 8px 14px;min-height:40px}
  .such button{position:absolute;right:2px;top:2px;border:0;width:36px;height:36px;padding:0;min-height:0}
  .werk{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px}
  .liste{min-height:85vh}.ansicht{min-height:85vh;display:grid;gap:14px;align-content:start}[hidden]{display:none!important}.reiter{display:flex;gap:6px}.reiter button{border-radius:10px;min-height:42px;padding:6px 16px}
  table{width:100%;color:inherit;border-collapse:collapse;font-size:.92rem}th{text-align:left;padding:0;border-bottom:1px solid var(--rand)}
  th button{border:0;border-radius:4px;padding:6px 8px;font-weight:500;width:100%;text-align:left}
  td{padding:8px;border-bottom:1px solid var(--rand);vertical-align:top;overflow-wrap:anywhere}td.zt{white-space:nowrap;font-variant-numeric:tabular-nums}
  td .det{color:var(--t2);font-size:.85rem}.art{display:inline-flex;gap:5px;align-items:center;white-space:nowrap}.art ha-icon,.k ha-icon{--mdc-icon-size:18px;color:var(--t2)}
  details summary{cursor:pointer;padding:4px 0}.hin{color:var(--t2);font-size:.88rem}.fehler{border-color:var(--error-color,#c00)}
  h2{display:flex;align-items:center;gap:8px;--mdc-icon-size:22px}h2 ha-icon,.gruppe>summary ha-icon{color:var(--primary-color)}
  .k{--f:var(--primary-color);border-radius:16px}.k .n{gap:10px;color:var(--primary-text-color);font-weight:500}
  .bi{flex:none;width:38px;height:38px;border-radius:12px;display:grid;place-items:center;background:color-mix(in srgb,var(--f) 17%,transparent)}.k .bi ha-icon,.art.bunt ha-icon{--mdc-icon-size:22px;color:var(--f)}
  .k .w{font-weight:600;margin-top:6px}.vor{display:inline-block;font-size:.82rem;font-weight:500;padding:2px 9px;border-radius:99px;background:color-mix(in srgb,var(--f) 14%,transparent)}
  .bar{height:9px;border-radius:5px;background:color-mix(in srgb,var(--primary-text-color) 8%,transparent);overflow:hidden;margin:10px 0 4px}.bar i{display:block;height:100%;border-radius:5px;background:var(--f)}
  .bu{display:flex;justify-content:space-between;gap:6px;font-size:.78rem;color:var(--t2)}
  .mc{display:flex;flex-wrap:wrap;gap:5px;margin-top:8px}.mc span{font-size:.8rem;line-height:1.35;padding:3px 9px;border-radius:99px;background:color-mix(in srgb,var(--f) 13%,transparent)}
  .held{position:relative;overflow:hidden;border-radius:18px;color:#fff;padding:18px;background:linear-gradient(120deg,#1b3d6e,#2b6f9e);margin-bottom:10px}
  .held>.deko{position:absolute;right:-10px;top:-16px;--mdc-icon-size:150px;opacity:.13}.held>div{position:relative}.held>.deko{position:absolute}
  .hz{display:flex;flex-wrap:wrap;align-items:flex-end;gap:4px 18px}.hz b{font-size:2.9rem;line-height:1.05}.hz span{font-size:1rem}.hz em{font-style:normal;font-size:.85rem;padding:4px 11px;border-radius:99px;background:rgba(255,255,255,.18);display:inline-flex;gap:5px;align-items:center;--mdc-icon-size:17px}
  .hs{display:flex;gap:2px;height:16px;border-radius:8px;overflow:hidden;margin:14px 0 7px}.hs i{min-width:3px}.hl{display:flex;flex-wrap:wrap;gap:3px 16px;font-size:.85rem}.hl i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;box-shadow:0 0 0 1px rgba(255,255,255,.5)}
  .zwei{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));margin-bottom:10px}
  .uhr{display:flex;align-items:flex-end;gap:4px;height:76px;margin-top:12px}.uhr div{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;text-align:center;font-size:.74rem;color:var(--t2)}.uhr i{display:block;border-radius:4px 4px 0 0;background:color-mix(in srgb,var(--f) 40%,transparent);min-height:2px}.uhr .m i{background:var(--f)}.uhr .m{color:var(--primary-text-color);font-weight:700}
  .ut{display:flex;gap:4px;font-size:.7rem;color:var(--t2);margin-top:3px}.ut span{flex:1;text-align:center}
  .merk{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr))}.merk>div{display:flex;gap:12px;align-items:flex-start;padding:12px;border-radius:14px;background:color-mix(in srgb,var(--f) 9%,var(--fl));line-height:1.45;font-size:.92rem}.merk h3{margin:0}
  .merk .bi{background:var(--f)}.merk .bi ha-icon{color:#fff;--mdc-icon-size:22px}
  .reiter button{display:inline-flex;align-items:center;justify-content:center;gap:7px;--mdc-icon-size:19px}
  @media (max-width:600px){.k .n{font-size:.8rem;gap:7px}.bi{width:32px;height:32px}.reiter button{padding:6px 8px;min-width:0}.alles{padding:8px}.raster{grid-template-columns:repeat(2,minmax(0,1fr))}.k .w{font-size:1.2rem}.karte{padding:10px}
    th,td{padding-left:2px;padding-right:2px}td.zt{width:104px}.reiter button{flex:1 1 0}th.ar,td.ar{display:none}}
  @media (min-width:601px){.nurklein{display:none}}`;

  class Karte extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._zeitraum = "90"; this._gruppe = "alle"; this._ansicht = "ueber"; this._zu = new Set(); this._suche = ""; this._sort = ["t", -1]; this._anzahl = 50;
    }
    setConfig(c) { this._config = c || {}; if (c?.zeitraum) this._zeitraum = String(c.zeitraum); }
    get _breite() { return Math.max(300, Math.min(460, (this.clientWidth || 460) - 40)); }
    static getStubConfig() { return {}; }
    getCardSize() { return 20; }
    set hass(h) {
      this._hass = h;
      this.toggleAttribute("dunkel", !!h.themes?.darkMode);
      const stand = h.states["sensor.yourloops_letzte_daten"]?.state;
      if (!this._gebaut) { this._bauen(); this._stand = stand; this._laden(); }
      else if (stand !== this._stand && !["unavailable", "unknown", undefined].includes(stand)) { this._stand = stand; this._laden(); }
    }
    $(s) { return this.shadowRoot.querySelector(s); }

    _bauen() {
      this._gebaut = true;
      this.shadowRoot.innerHTML = `<style>${CSS}</style><div class="alles">
        <div class="kopf"><h1>Meldungen und Wechsel</h1><div class="chips" id="zr" role="group" aria-label="Zeitraum"></div>
          <button class="rund" id="neu" title="Aktualisieren" aria-label="Aktualisieren"><ha-icon icon="mdi:refresh"></ha-icon></button></div>
        <div class="reiter" id="rt" role="group" aria-label="Ansicht"></div>
        <div id="info" class="hin">Daten werden geladen …</div>
        <div class="ansicht" data-a="ueber"><section><h2><ha-icon icon="mdi:swap-horizontal-circle-outline"></ha-icon>Zuletzt gewechselt</h2><div class="raster" id="wechsel"></div></section>
        <section><h2><ha-icon icon="mdi:bell-badge-outline"></ha-icon>Zusammenfassung</h2><div id="held"></div><div class="zwei" id="zwei"></div><div class="raster" id="kenn"></div></section>
        <section><h2><ha-icon icon="mdi:lightbulb-on-outline"></ha-icon>Das fällt auf</h2><div id="text"></div></section></div>
        <section class="ansicht" data-a="dia" hidden><div id="dia"></div></section>
        <section class="karte liste" data-a="liste" hidden><div class="werk"><div class="such"><input id="such" type="text" placeholder="Suchen, z. B. Verschluss oder 51001" aria-label="Meldungen durchsuchen"><button id="weg" hidden aria-label="Suche löschen">✕</button></div></div>
          <div class="chips" id="gr" role="group" aria-label="Art" style="margin-bottom:8px"></div><div class="hin" id="treffer"></div>
          <table><thead><tr><th><button data-s="t"></button></th><th class="ar"><button data-s="g"></button></th><th><button data-s="titel"></button></th></tr></thead><tbody id="zeilen"></tbody></table>
          <div style="text-align:center;padding:12px"><button id="mehr" hidden>Mehr anzeigen</button></div></section>
        <details class="karte"><summary>Erklärung: Was zählt hier wie?</summary><ul class="hin">
          <li><b>Bildansicht (neu in 3.4):</b> Unter „Zuletzt gewechselt“ zeigt der Balken, wie weit der übliche Abstand (Schnitt im Zeitraum) schon erreicht ist – orange heißt: länger als sonst. Beim Transmitter läuft er bis zum Ablaufdatum. Die kleinen Säulen bei Unterzucker und hohem Zucker zeigen die Tageszeit, die häufigste ist kräftig. Farben wie in den Diagrammen: Blau = Unterzucker, Orange = hoher Zucker, Grün = Gerät.</li>
          <li><b>Zeitraum:</b> Die Auswahl oben gilt für Zusammenfassung, Diagramme und Liste. „Zuletzt gewechselt“ zeigt immer den neuesten Stand, die Durchschnitte darin gelten für den Zeitraum.</li>
          <li><b>Durchschnitt beim Wechsel:</b> mittlerer Abstand zwischen zwei Wechseln. Mehrere Einträge innerhalb einer Stunde zählen als ein Wechsel, beim Sensor innerhalb von drei Stunden.</li>
          <li><b>Pumpenbatterie:</b> YourLoops meldet nur „Pumpenbatterie leer“, nicht den Wechsel und nicht den Ladestand.</li>
          <li><b>Transmitter:</b> YourLoops nennt Kennung und Ablaufdatum. Der erste bekannte Start ist daraus zurückgerechnet, spätere Wechsel werden erkannt.</li>
          <li><b>KH-Empfehlungen:</b> gezählt werden Empfehlungen, die am DBLG1 bestätigt wurden (auch mit geänderter Menge). Ignorierte Empfehlungen überträgt YourLoops nicht.</li>
          <li><b>Meldungen je Sensortag und Reservoir-Alter:</b> geteilt durch die Zeit, die Sensor oder Reservoir so alt waren. So sind auch selten erreichte Tage vergleichbar; unter einem Tag Tragezeit bleibt die Säule leer.</li>
          <li><b>Nach Notfall-KH:</b> gezählt werden Meldungen in den 3 Stunden danach, erneuter Unterzucker erst ab 30 Minuten. Das zeigt eine zeitliche Abfolge, keine Ursache.</li>
          <li><b>Zielbereich nach Wochentag:</b> aus den Tageswerten der Integration, jeder Tag zählt gleich.</li>
          <li><b>Diagramme:</b> Antippen zeigt die genauen Zahlen, die Überschriften klappen Gruppen auf und zu.</li>
          <li><b>Nicht enthalten:</b> reine Hinweise am Gerät wie 20101 „Mahlzeiten-Bolus empfohlen“ oder 10004 „Sensor läuft bald ab“. YourLoops überträgt sie nicht.</li>
          <li>Nur zur Übersicht, keine Grundlage für Therapieentscheidungen.</li></ul><div class="hin" id="ver"></div></details>
        </div><div class="tip" hidden></div>`;
      const w = this.shadowRoot;
      this._chips("#zr", this._zeitraeume(), () => this._zeitraum, (v) => { this._zeitraum = v; this._anzahl = 50; this._alles(); });
      this._chips("#rt", [["ueber", "Übersicht", "mdi:view-dashboard-outline"], ["dia", "Diagramme", "mdi:chart-bar"], ["liste", "Liste", "mdi:format-list-bulleted"]], () => this._ansicht, (v) => { this._ansicht = v; this._tipWeg(); w.querySelectorAll("[data-a]").forEach((x) => (x.hidden = x.dataset.a !== v)); });
      this._chips("#gr", [["alle", "Alle"], ...Object.entries(GRUPPEN).map(([k, v]) => [k, v[0]])], () => this._gruppe, (v) => { this._gruppe = v; this._anzahl = 50; this._tabelle(); });
      this.$("#neu").onclick = () => this._laden();
      const such = this.$("#such"), weg = this.$("#weg");
      such.oninput = () => { this._suche = such.value.trim().toLowerCase(); weg.hidden = !such.value; this._anzahl = 50; this._tabelle(); };
      weg.onclick = () => { such.value = ""; such.oninput(); such.focus(); };
      this.$("#mehr").onclick = () => { this._anzahl += 100; this._tabelle(); };
      w.querySelectorAll("th button").forEach((b) => (b.onclick = () => {
        const s = b.dataset.s; this._sort = this._sort[0] === s ? [s, -this._sort[1]] : [s, s === "t" ? -1 : 1]; this._tabelle();
      }));
      const zeig = (e) => this._tip(e);
      this.$("#dia").addEventListener("pointermove", zeig); this.$("#dia").addEventListener("pointerdown", zeig);
      this.$("#dia").addEventListener("pointerleave", () => this._tipWeg());
      this.$("#dia").addEventListener("toggle", (e) => { const n = e.target.dataset?.g; if (n) this._zu[e.target.open ? "delete" : "add"](n); }, true);
      window.addEventListener("scroll", () => this._tipWeg(), { passive: true, capture: true });
    }
    _chips(sel, werte, akt, setzen) {
      const el = this.$(sel);
      el.innerHTML = werte.map(([k, n, i]) => `<button data-v="${k}" aria-pressed="${akt() === k}">${i ? `<ha-icon icon="${i}"></ha-icon>` : ""}${esc(n)}</button>`).join("");
      el.onclick = (e) => { const b = e.target.closest("button"); if (!b) return; setzen(b.dataset.v); el.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x.dataset.v === akt())); };
    }
    _tip(e) {
      const t = e.composedPath()[0], tip = this.$(".tip");
      this.shadowRoot.querySelectorAll(".treff.an").forEach((x) => x.classList.remove("an"));
      if (!t?.dataset?.tip) return this._tipWeg();
      t.classList.add("an"); tip.innerHTML = t.dataset.tip; tip.hidden = false;
      const b = tip.getBoundingClientRect();
      tip.style.left = Math.max(6, Math.min(innerWidth - b.width - 6, e.clientX - b.width / 2)) + "px";
      tip.style.top = Math.max(6, e.clientY - b.height - 16) + "px";
    }
    _tipWeg() { const t = this.$(".tip"); if (t) t.hidden = true; }

    // ---------------------------------------------------------------- Daten
    async _laden() {
      if (this._laeuft) return;
      this._laeuft = true; const knopf = this.$("#neu"); knopf.classList.add("laedt");
      try {
        const [r, stat] = await Promise.all([
          this._hass.callWS({ type: "call_service", domain: "yourloops", service: "meldungen", service_data: {}, return_response: true }),
          this._hass.callWS({ type: "recorder/statistics_during_period", start_time: "2020-01-01T00:00:00Z", period: "day", types: ["mean"], statistic_ids: ["yourloops:zeit_im_ziel", "yourloops:zeit_unter_70"] }).catch(() => null),
          new Promise((ok) => setTimeout(ok, 600)),
        ]);
        this._daten = r.response; this._stat = stat; this._aufbereiten(); this.$("#info").classList.remove("karte", "fehler"); this._alles();
      } catch (err) {
        const i = this.$("#info"); i.classList.add("karte", "fehler");
        i.textContent = "Die Meldungen konnten nicht geladen werden: " + (err?.message || err) + (this._e ? " – angezeigt wird der letzte Stand." : "");
      } finally { this._laeuft = false; knopf.classList.remove("laedt"); }
    }
    _lokal(ms) {
      this._fmt ??= new Intl.DateTimeFormat("en-CA", { timeZone: this._daten.zone, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
      const p = Object.fromEntries(this._fmt.formatToParts(ms).map((x) => [x.type, +x.value]));
      const tag = Math.round(Date.UTC(p.year, p.month - 1, p.day) / TAGMS);
      return { ...p, tag, wt: (tag + 3) % 7 };
    }
    _dat(ms, zeit = true) { const l = this._lokal(ms), z = (n) => String(n).padStart(2, "0"); return `${z(l.day)}.${z(l.month)}.${l.year}` + (zeit ? ` ${z(l.hour)}:${z(l.minute)}` : ""); }
    _tagDat(tag) { const d = new Date(tag * TAGMS); return `${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}.`; }
    _aufbereiten() {
      const codes = this._daten.codes || {};
      this._e = this._daten.eintraege.map((e) => {
        const ms = Date.parse(e.t), x = { ...e, ms, l: this._lokal(ms), g: "sonst", titel: "", det: "" };
        if (e.k === "alarm") {
          const c = codes[e.code];
          x.g = e.typ === "Hypoglycemia" ? "hypo" : e.typ === "Hyperglycemia" ? "hyper" : "geraet";
          x.titel = c?.titel || e.text;
          x.det = [c?.text, `${e.stufe === "alarm" ? "Alarm" : e.stufe === "alert" ? "Warnung" : "Meldung"} ${e.code}`, e.quittiert === "acknowledged" ? "bestätigt" : "nicht bestätigt"].filter(Boolean).join(" · ");
        } else if (e.k === "reservoir") { x.g = "wechsel"; x.titel = "Reservoir gewechselt"; }
        else if (e.k === "prime") { x.g = "wechsel"; x.titel = e.ziel === "cannula" ? "Katheter gewechselt" : "Schlauch befüllt"; x.det = e.vol != null ? `${zahl(e.vol, 1)} IE befüllt` : ""; }
        else if (e.k === "warmup") { x.g = "wechsel"; x.titel = "Sensor gestartet"; x.det = e.modell ? "Dexcom " + e.modell : ""; }
        else if (e.k === "transmitter") { x.g = "wechsel"; x.titel = "Transmitter gewechselt"; x.det = `${e.kennung || ""}${e.geschaetzt ? " · Zeitpunkt geschätzt" : ""}`; }
        else if (e.k === "kh_extra") {
          x.g = "kh"; x.empf = e.art === "auto" || e.art === "hybrid"; x.titel = `${zahl(e.kh)} g Notfall-KH`;
          x.det = e.art === "auto" ? "vom System empfohlen und bestätigt" : e.art === "hybrid" ? `vom System empfohlen${e.empf != null ? `: ${zahl(e.empf)} g` : ""}, Menge geändert` : "selbst eingetragen";
        } else if (e.k === "modus") { x.g = "modus"; x.titel = MODI[e.art] || e.art; const m = e.ende ? Math.round((Date.parse(e.ende) - ms) / 6e4) : null; x.det = m == null ? "" : m < 1 ? "unter 1 Minute" : m < 90 ? `${m} Minuten` : `${zahl(m / 60, 1)} Stunden`; }
        else if (e.k === "einstellung") { x.g = "einstellung"; x.titel = `${e.name}: ${e.alt} → ${e.neu}${e.einheit ? " " + e.einheit : ""}`; }
        else if (e.k === "aktivitaet") { x.titel = "Sport angekündigt"; x.det = [STUFE[e.stufe], e.min ? `${e.min} Minuten` : ""].filter(Boolean).join(" · "); }
        else if (e.k === "bz") { x.titel = `Blutzucker gemessen: ${e.wert} mg/dL`; }
        else if (e.k === "spuelung") { x.titel = "Schlauch gespült"; x.det = e.vol != null ? `${zahl(e.vol, 1)} IE` : ""; }
        x.text = `${this._dat(ms)} ${GRUPPEN[x.g][0]} ${x.titel} ${x.det} ${e.code || ""}`.toLowerCase();
        return x;
      });
      const ab = (f, h) => { const a = []; [...this._e].reverse().filter(f).forEach((e) => { if (!a.length || e.ms - a[a.length - 1].ms > h * STD) a.push(e); }); return a; };
      this._w = {
        reservoir: ab((e) => e.k === "reservoir", 1), katheter: ab((e) => e.k === "prime" && e.ziel === "cannula", 1),
        sensor: ab((e) => e.k === "warmup", 3), transmitter: ab((e) => e.k === "transmitter", 0), batterie: ab((e) => e.code === "51001", 12),
      };
      // Datenbeginn laut YourLoops, aber nicht vor dem ersten echten Eintrag (davor war das System nicht in Betrieb)
      const erster = this._e.filter((e) => e.k !== "einstellung").at(-1)?.ms ?? Date.now();
      this._beginn = Math.max(Date.parse(this._daten.daten_seit || "") || 0, erster);
    }
    _zeitraeume() {
      const d = new Date(), q = Math.floor(d.getMonth() / 3), v = (q + 3) % 4;
      return [["30", "30 Tage"], ["90", "90 Tage"], ["q0", `Q${q + 1} (laufend)`], ["q1", `Q${v + 1}${q ? "" : " " + (d.getFullYear() - 1)} (letztes)`], ["alle", "Alles"]];
    }
    _grenzen() {
      const j = Date.now(), d = new Date(), q = new Date(d.getFullYear(), Math.floor(d.getMonth() / 3) * 3, 1);
      const z = this._zeitraum;
      let von = 0, bis = j;
      if (z === "q0") von = +q;
      else if (z === "q1") { von = +new Date(q.getFullYear(), q.getMonth() - 3, 1); bis = +q; }
      else if (z !== "alle") von = j - Number(z) * TAGMS;
      const soll = von; von = Math.max(von, this._beginn);
      return { von, bis: Math.max(bis, von), luecke: z !== "alle" && this._beginn - soll > TAGMS };
    }
    _abstaende(liste, z) {
      const a = [];
      for (let i = 1; i < liste.length; i++) if (liste[i].ms >= z.von && liste[i].ms < z.bis) a.push({ e: liste[i], tage: (liste[i].ms - liste[i - 1].ms) / TAGMS });
      return { n: liste.filter((e) => e.ms >= z.von && e.ms < z.bis).length, a, mittel: a.length ? a.reduce((s, x) => s + x.tage, 0) / a.length : null };
    }

    // ---------------------------------------------------------------- Anzeige
    _alles() {
      if (!this._e) return;
      const z = (this._z = this._grenzen()), tage = Math.max((z.bis - z.von) / TAGMS, 1 / 24);
      const im = (this._im = this._e.filter((e) => e.ms >= z.von && e.ms < z.bis));
      const offen = this._daten.tage_offen;
      this.$("#info").innerHTML = z.bis - z.von < STD ? `Für diesen Zeitraum gibt es keine Daten (Einträge gibt es ab ${this._dat(this._beginn, false)}).`
        : `${this._dat(z.von, false)} bis ${this._dat(z.bis - 1, false)}, ${zahl(tage)} Tage.` + (z.luecke ? ` <b>Der Zeitraum ist nicht vollständig</b>, Einträge gibt es erst ab ${this._dat(this._beginn, false)}.` : "") + (offen ? ` Ältere Tage werden noch nachgeladen (${offen} offen).` : "");
      this.$("#ver").textContent = `Version ${this._daten.version} · ${this._e.length} Einträge · letzte Daten ${this._daten.letzte_daten ? this._dat(Date.parse(this._daten.letzte_daten)) : "–"}`;
      this._wechsel(z); this._kennzahlen(im, z, tage); this._diagramme(im, z, tage); this._tabelle();
    }
    _vor(ms) { const h = (Date.now() - ms) / STD; return h < 1 ? "gerade eben" : h < 48 ? `vor ${Math.round(h)} Std.` : `vor ${Math.floor(h / 24)} Tagen`; }
    _wechsel(z) {
      const k = (icon, name, liste, o = {}) => {
        const l = liste[liste.length - 1], s = this._abstaende(liste, z), einh = o.einh || ["Wechsel", "Wechsel"], her = l ? (Date.now() - l.ms) / TAGMS : 0;
        const voll = o.ende ? (o.ende - l?.ms) / TAGMS : s.mittel, ueber = !o.ende && s.mittel && her > s.mittel * 1.1;
        const bar = l && voll > 0 ? `<div class="bar"><i style="width:${Math.min(100, (her / voll) * 100).toFixed(1)}%"></i></div><div class="bu"><span>${zahl(her, 1)} Tage</span><span>${o.ende ? "bis " + this._dat(o.ende, false) : `Ø alle ${zahl(s.mittel, 1)} Tage`}</span></div>` : "";
        const mc = [`${s.n} ${einh[s.n === 1 ? 0 : 1]} im Zeitraum`, ...(o.chips || [])].map((x) => `<span>${x}</span>`).join("");
        return `<div class="karte k" style="--f:${ueber ? "var(--s2)" : o.farbe || "#1c8f86"}"><div class="n"><span class="bi"><ha-icon icon="${icon}"></ha-icon></span>${name}</div><div class="w">${l ? (l.geschaetzt ? "ca. " : "") + this._dat(l.ms, false) : "–"}</div><div class="z">${l ? `<span class="vor">${this._vor(l.ms)}</span>${l.geschaetzt ? "" : ` ${this._dat(l.ms).slice(11)} Uhr`}` : "noch keine Daten"}</div>${bar}<div class="mc">${mc}</div></div>`;
      };
      const t = this._w.transmitter[this._w.transmitter.length - 1];
      const ende = Date.parse(this._hass.states["sensor.yourloops_transmitter_ende"]?.state || "") || Date.parse(t?.ende || "") || 0;
      this.$("#wechsel").innerHTML = k("mdi:cup-water", "Reservoir", this._w.reservoir) + k("mdi:needle", "Katheter", this._w.katheter) + k("mdi:access-point", "Dexcom-Sensor", this._w.sensor)
        + k("mdi:radio-tower", "Transmitter", this._w.transmitter, { ende, chips: t?.kennung ? [esc(t.kennung)] : [] })
        + k("mdi:battery-alert-variant-outline", "Pumpenbatterie leer gemeldet", this._w.batterie, { farbe: "#8e63c7", einh: ["Meldung", "Meldungen"], chips: ["Wechsel wird nicht gemeldet"] });
    }
    _kennzahlen(im, z, tage) {
      const g = (n) => im.filter((e) => e.g === n), alarme = im.filter((e) => e.k === "alarm"), kh = g("kh"), empf = kh.filter((e) => e.empf);
      const hypo = g("hypo"), hyper = g("hyper"), geraet = g("geraet");
      const code = (c) => alarme.filter((e) => e.code === c).length, sum = (a) => a.reduce((s, e) => s + e.kh, 0);
      const k = (icon, farbe, n, w, chips, mehr = "") => `<div class="karte k" style="--f:${farbe}"><div class="n"><span class="bi"><ha-icon icon="${icon}"></ha-icon></span>${n}</div><div class="w">${w}</div>${mehr}<div class="mc">${chips.filter(Boolean).map((x) => `<span>${x}</span>`).join("")}</div></div>`;
      const mal = (n, t) => (n ? `${n}× ${t}` : "");
      const mitTag = new Set(alarme.map((e) => e.l.tag)), ersterT = this._lokal(z.von).tag, letzterT = this._lokal(z.bis - 1).tag;
      let frei = 0, serie = 0, max = 0; for (let t = ersterT; t <= letzterT; t++) { if (mitTag.has(t)) serie = 0; else { frei++; max = Math.max(max, ++serie); } }
      const nacht = hypo.filter((e) => e.l.hour < 6).length;
      const uhr = (a) => { const c = Array(8).fill(0); a.forEach((e) => c[Math.floor(e.l.hour / 3)]++); const m = Math.max(1, ...c); return `<div class="uhr" role="img" aria-label="Verteilung über den Tag">${c.map((n) => `<div class="${n === m && a.length ? "m" : ""}">${n || ""}<i style="height:${((n / m) * 52).toFixed(0)}px"></i></div>`).join("")}</div><div class="ut">${c.map((_, i) => `<span>${i * 3}–${i * 3 + 3}</span>`).join("")}</div>`; };

      // Vergleich mit dem gleich langen Zeitraum davor
      const lang = z.bis - z.von, vv = z.von - lang; let vergleich = "";
      if (vv >= this._beginn) { const v = this._e.filter((e) => e.k === "alarm" && e.ms >= vv && e.ms < z.von).length, d = alarme.length - v; vergleich = `<em><ha-icon icon="${d > 0 ? "mdi:trending-up" : d < 0 ? "mdi:trending-down" : "mdi:trending-neutral"}"></ha-icon>${d === 0 ? "gleich viele wie" : `${Math.abs(d)} ${d > 0 ? "mehr" : "weniger"} als`} in den ${zahl(tage)} Tagen davor (${v})</em>`; }
      const teile = [["--s1", "Unterzucker", hypo.length], ["--s2", "Hoher Zucker", hyper.length], ["--s3", "Gerät", geraet.length]].filter((t) => t[2]);
      this.$("#held").innerHTML = `<div class="held"><div class="deko"><ha-icon icon="mdi:bell-ring-outline"></ha-icon></div><div class="hz"><div><b>${alarme.length}</b> <span>Alarme und Warnungen</span></div><em><ha-icon icon="mdi:calendar-today"></ha-icon>${zahl(alarme.length / tage, 1)} pro Tag</em>${vergleich}</div>`
        + (teile.length ? `<div class="hs">${teile.map((t) => `<i style="flex:${t[2]} 0 0;background:var(${t[0]})"></i>`).join("")}</div><div class="hl">${teile.map((t) => `<span><i style="background:var(${t[0]})"></i>${t[1]} <b>${t[2]}</b></span>`).join("")}</div>` : "") + "</div>";
      this.$("#zwei").innerHTML = k("mdi:arrow-down-bold", "var(--s1)", "Unterzucker", hypo.length, [mal(code("12000") + code("24000"), "„akut“ oder „lange niedrig“"), mal(nacht, "zwischen 0 und 6 Uhr")], uhr(hypo))
        + k("mdi:arrow-up-bold", "var(--s2)", "Hoher Zucker", hyper.length, [mal(code("20102"), "rascher Anstieg"), mal(code("15000"), "lange sehr hoch")], uhr(hyper));
      this.$("#kenn").innerHTML = k("mdi:cellphone-cog", "var(--s3)", "Gerätemeldungen", geraet.length, [mal(code("51004"), "Verschluss"), mal(code("51002"), "Reservoir leer"), mal(code("51001"), "Batterie leer")])
        + k("mdi:candy-outline", "#d0568f", "KH bei Unterzucker empfohlen", empf.length, [`${zahl(sum(empf))} g bestätigt`, empf.length ? `Ø ${zahl(sum(empf) / empf.length)} g` : "", mal(empf.filter((e) => e.art === "hybrid").length, "Menge geändert")])
        + k("mdi:hand-back-right-outline", "#8e63c7", "KH selbst eingetragen", kh.length - empf.length, [`${zahl(sum(kh) - sum(empf))} g ohne Empfehlung`])
        + k("mdi:star-outline", "#c79200", "Tage ohne Meldung", frei, [`längste Serie: ${max} ${max === 1 ? "Tag" : "Tage"}`]);

      const s = [], meist = (a, f, n) => { const c = Array(n).fill(0); a.forEach((e) => c[f(e)]++); const m = Math.max(...c); return m > 1 ? [c.indexOf(m), m] : null; };
      const m = (icon, farbe, titel, text) => s.push(`<div style="--f:${farbe}"><span class="bi"><ha-icon icon="${icon}"></ha-icon></span><div><h3>${titel}</h3>${text}</div></div>`);
      const r = this._abstaende(this._w.reservoir, z), se = this._abstaende(this._w.sensor, z);
      const hh = meist(hypo, (e) => Math.floor(e.l.hour / 3), 8); if (hh) m("mdi:clock-alert-outline", "var(--s1)", `Unterzucker oft ${hh[0] * 3}–${hh[0] * 3 + 3} Uhr`, `Dort kamen die meisten Meldungen: <b>${hh[1]} von ${hypo.length}</b>.`);
      const yh = meist(hyper, (e) => Math.floor(e.l.hour / 3), 8); if (yh) m("mdi:clock-alert-outline", "var(--s2)", `Hoher Zucker oft ${yh[0] * 3}–${yh[0] * 3 + 3} Uhr`, `Dort kamen die meisten Meldungen: <b>${yh[1]} von ${hyper.length}</b>.`);
      if (empf.length) m("mdi:candy-outline", "#d0568f", `KH-Empfehlung etwa alle ${zahl(tage / empf.length, 1)} Tage`, `Das System hat bei Unterzucker <b>${empf.length}-mal</b> KH empfohlen.`);
      if (r.mittel) m("mdi:cup-water", "#1c8f86", `Reservoir alle ${zahl(r.mittel, 1)} Tage`, `<b>${r.n}-mal</b> gewechselt, kürzester Abstand ${zahl(Math.min(...r.a.map((x) => x.tage)), 1)}, längster ${zahl(Math.max(...r.a.map((x) => x.tage)), 1)} Tage.`);
      if (se.n) { const kurz = se.a.filter((x) => x.tage < 9.5).length; m("mdi:access-point", "#1c8f86", se.mittel ? `Sensor alle ${zahl(se.mittel, 1)} Tage` : "Dexcom-Sensor", `<b>${se.n} ${se.n === 1 ? "Sensor" : "Sensoren"}</b> gestartet${kurz ? `. Bei ${kurz} ${kurz === 1 ? "Wechsel" : "Wechseln"} lief der vorige weniger als 9,5 Tage` : ""}.`); }
      this.$("#text").innerHTML = s.length ? `<div class="merk">${s.join("")}</div>` : `<span class="hin">Für diesen Zeitraum gibt es nichts zusammenzufassen.</span>`;
    }

    // ---------------------------------------------------------------- Diagramme
    _saeulen(gruppen, reihen, o = {}) {
      const B = this._breite, H = 200, L = 30, U = 22, O = 12, bw = (B - L) / gruppen.length, dicke = Math.min(28, Math.max(2, bw - 2));
      const max = Math.max(o.max || (o.min < 1 ? o.min : 1), o.linie || 0, ...gruppen.map((g) => g.w.reduce((a, b) => a + b, 0)));
      const roh = max / 4, p10 = 10 ** Math.floor(Math.log10(roh)), schritt = Math.max(o.min || 1, [1, 2, 5, 10].find((x) => x * p10 >= roh) * p10), top = Math.ceil(max / schritt - 1e-9) * schritt;
      const y = (v) => O + (H - O - U) * (1 - v / top);
      let s = "";
      for (let v = 0; v <= top + 1e-9; v += schritt) s += `<line class="gitter" x1="${L}" x2="${B}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${zahl(v, schritt < 1 ? 1 : 0)}</text>`;
      const jede = Math.ceil(gruppen.length / (o.marken || (B < 420 ? 6 : 8)));
      gruppen.forEach((g, i) => {
        const x = L + i * bw + (bw - dicke) / 2; let u = 0; const oben = g.w.reduce((m, v, j) => (v > 0 ? j : m), -1);
        g.w.forEach((v, j) => {
          if (!v) return;
          const y1 = y(u + v), y0 = y(u) - (u ? 2 : 0), h = Math.max(1, y0 - y1), r = j === oben ? Math.min(4, dicke / 2, h) : 0; u += v;
          s += `<path fill="var(${reihen[j][2]})" d="M${x} ${y1 + h}V${y1 + r}q0 ${-r} ${r} ${-r}H${x + dicke - r}q${r} 0 ${r} ${r}V${y1 + h}z"/>`;
        });
        if (i % jede === 0) s += `<text x="${L + i * bw + bw / 2}" y="${H - 6}" text-anchor="middle">${esc(g.n)}</text>`;
      });
      if (o.linie) s += `<line class="mittel" x1="${L}" x2="${B}" y1="${y(o.linie)}" y2="${y(o.linie)}"/>`;
      gruppen.forEach((g, i) => { const tip = `<b>${esc(g.lang || g.n)}</b><br>` + (g.tip || reihen.map((r, j) => `${esc(r[1])}: ${zahl(g.w[j])}`).join("<br>")); s += `<rect class="treff" x="${L + i * bw}" y="${O}" width="${bw}" height="${H - O - U}" data-tip="${esc(tip)}"/>`; });
      return `<svg viewBox="0 0 ${B} ${H}" role="img" aria-label="${esc(o.name || "")}">${s}</svg>`;
    }
    _balken(werte) {
      const Z = 26, B = this._breite, L = 165, max = Math.max(1, ...werte.map((w) => w[1]));
      return `<svg viewBox="0 0 ${B} ${werte.length * Z}" role="img" aria-label="Häufigste Meldungen">` + werte.map(([n, v, tip, farbe], i) => {
        const b = Math.max(4, ((B - L - 34) * v) / max), y = i * Z + 5;
        return `<text x="${L - 8}" y="${y + 12}" text-anchor="end">${esc(n)}</text><path fill="var(${farbe})" d="M${L} ${y}h${b - 4}q4 0 4 4v8q0 4 -4 4h${-(b - 4)}z"/><text class="wert" x="${L + b + 6}" y="${y + 12}">${v}</text><rect class="treff" x="0" y="${i * Z}" width="${B}" height="${Z}" data-tip="${esc(tip)}"/>`;
      }).join("") + "</svg>";
    }
    _raster(liste, farbe, name) {
      const B = this._breite, L = 26, Z = 26, sp = (B - L) / 8, w = WT.map(() => Array(8).fill(0));
      liste.forEach((e) => w[e.l.wt][Math.floor(e.l.hour / 3)]++);
      const max = Math.max(1, ...w.flat());
      let s = "";
      w.forEach((zeile, i) => {
        s += `<text x="0" y="${i * Z + 17}">${WT[i]}</text>`;
        zeile.forEach((v, j) => {
          const x = L + j * sp;
          s += `<rect x="${x + 1}" y="${i * Z + 1}" width="${sp - 2}" height="${Z - 2}" rx="4" fill="var(${farbe})" fill-opacity="${v ? 0.12 + (0.6 * v) / max : 0.04}"/>` + (v ? `<text class="wert" x="${x + sp / 2}" y="${i * Z + 17}" text-anchor="middle">${v}</text>` : "")
            + `<rect class="treff" x="${x}" y="${i * Z}" width="${sp}" height="${Z}" data-tip="${esc(`<b>${WT[i]}, ${j * 3}–${j * 3 + 3} Uhr</b><br>${v} ${v === 1 ? "Meldung" : "Meldungen"}`)}"/>`;
        });
      });
      for (let j = 0; j < 8; j++) s += `<text x="${L + j * sp + sp / 2}" y="${7 * Z + 14}" text-anchor="middle">${j * 3}–${j * 3 + 3}</text>`;
      return `<svg viewBox="0 0 ${B} ${7 * Z + 20}" role="img" aria-label="${esc(name)}">${s}</svg>`;
    }
    /* Meldungen je Tag Tragezeit, aufgeteilt nach dem Alter von Sensor oder Reservoir (Stufen in Tagen) */
    _alter(starts, alarme, z, breite, anzahl, idx, namen) {
      const g = namen.map((n) => ({ ...n, w: [0, 0, 0], zeit: 0, c: [0, 0, 0] })), j = Date.now();
      starts.forEach((s, i) => {
        const ende = starts[i + 1]?.ms ?? j;
        for (let n = 0; n < anzahl; n++) {
          const a = Math.max(s.ms + n * breite * TAGMS, z.von), b = Math.min(s.ms + (n + 1) * breite * TAGMS, ende, z.bis);
          if (b > a) g[n].zeit += (b - a) / TAGMS;
        }
      });
      alarme.forEach((e) => {
        const s = starts.filter((x) => x.ms <= e.ms).at(-1); if (!s) return;
        const n = Math.floor((e.ms - s.ms) / TAGMS / breite); if (n < anzahl) g[n].c[idx(e)]++;
      });
      return g.map((x) => {
        const genug = x.zeit >= 1, w = x.c.map((c) => (genug ? c / x.zeit : 0));
        return { n: x.n, lang: x.lang, w, tip: genug ? REIHEN.map((r, i) => `${r[1]}: ${zahl(w[i], 1)} pro Tag (${x.c[i]}×)`).join("<br>") + `<br>aus ${zahl(x.zeit, 1)} Tagen` : "zu wenig Daten" };
      });
    }
    _diagramme(im, z, tage) {
      const leg = (r) => (r.length < 2 ? "" : `<div class="leg">${r.map((x) => `<span><i style="background:var(${x[2]})"></i>${x[1]}</span>`).join("")}</div>`);
      const karte = (t, u, r, svg, leer) => `<div class="karte"><h3>${t}</h3><p class="unter">${u}</p>${leer ? '<span class="hin">Keine Einträge im Zeitraum.</span>' : leg(r) + svg}</div>`;
      const al = im.filter((e) => e.k === "alarm"), kh = im.filter((e) => e.g === "kh");
      const t0 = this._lokal(z.von).tag, t1 = this._lokal(z.bis - 1).tag, woche = tage > 35, start = woche ? t0 - ((t0 + 3) % 7) : t0, br = woche ? 7 : 1;
      const zeit = (liste, reihen, f) => { const g = []; for (let t = start; t <= t1; t += br) g.push({ n: this._tagDat(t), lang: woche ? `Woche ${this._tagDat(t)}–${this._tagDat(t + 6)}` : this._tagDat(t), w: reihen.map(() => 0) }); liste.forEach((e) => { const i = g[Math.floor((e.l.tag - start) / br)], j = f(e); if (i && j >= 0) i.w[j]++; }); return g; };
      const idx = (e) => REIHEN.findIndex((r) => r[0] === e.g);
      const std = [...Array(24)].map((_, h) => ({ n: String(h), lang: `${h}–${h + 1} Uhr`, w: [0, 0, 0] })); al.forEach((e) => std[e.l.hour].w[idx(e)]++);
      const wt = WT.map((n) => ({ n, w: [0, 0, 0] })); al.forEach((e) => wt[e.l.wt].w[idx(e)]++);
      const arten = {}; al.forEach((e) => { (arten[e.titel] ??= { n: 0, e }).n++; });
      const hf = Object.entries(arten).sort((a, b) => b[1].n - a[1].n).map(([t, a]) => [t, a.n, `<b>${esc(t)}</b> (${esc(a.e.code)})<br>${a.n}×`, REIHEN[idx(a.e)][2]]);
      const KH = [["e", "empfohlen", "--s1"], ["s", "selbst eingetragen", "--s2"]];
      const lauf = (liste, name) => { const s = this._abstaende(liste, z), r = [["t", "Tage", "--s1"]]; return [s, this._saeulen(s.a.map((x) => ({ n: this._tagDat(x.e.l.tag), w: [x.tage], lang: `Wechsel am ${this._dat(x.e.ms)}`, tip: `nach ${zahl(x.tage, 1)} Tagen` })), r, { linie: s.mittel, name })]; };
      const [rs, rsvg] = lauf(this._w.reservoir, "Abstand der Reservoirwechsel"), [ss, ssvg] = lauf(this._w.sensor, "Abstand der Sensorwechsel");
      const je = woche ? "pro Woche" : "pro Tag";

      // Monate: immer alle Daten, als Schnitt pro Tag
      const monate = new Map(), jetzt = Date.now();
      for (let t = this._lokal(this._beginn).tag; t <= this._lokal(jetzt).tag; t++) {
        const d = new Date(t * TAGMS), n = d.getUTCFullYear() * 12 + d.getUTCMonth(); monate.set(n, (monate.get(n) || 0) + 1);
      }
      const MN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
      const mon = [...monate].map(([n, tg]) => {
        const c = [0, 0, 0]; this._e.forEach((e) => { if (e.k === "alarm" && e.l.year * 12 + e.l.month - 1 === n) c[idx(e)]++; });
        return { n: MN[n % 12], lang: `${MN[n % 12]} ${Math.floor(n / 12)} (${tg} ${tg === 1 ? "Tag" : "Tage"})`, w: c.map((x) => x / tg), tip: REIHEN.map((r, i) => `${r[1]}: ${zahl(c[i] / tg, 1)} pro Tag (${c[i]}×)`).join("<br>") };
      });
      // Alter von Sensor und Reservoir
      const sTage = this._alter(this._w.sensor, al, z, 1, 10, idx, [...Array(10)].map((_, i) => ({ n: String(i + 1), lang: `Sensortag ${i + 1}` })));
      const rAlter = this._alter(this._w.reservoir, al, z, 0.5, 7, idx, [...Array(7)].map((_, i) => ({ n: `${i * 12}–${i * 12 + 12}`, lang: `${i * 12}–${i * 12 + 12} Std. nach dem Wechsel` })));
      const EIN = [["n", "Anzahl", "--s1"]], je24 = (liste, w) => { const g = [...Array(24)].map((_, h) => ({ n: String(h), lang: `${h}–${h + 1} Uhr`, w: [0], tip: "" })); liste.forEach((e) => g[e.l.hour].w[0]++); g.forEach((x) => (x.tip = `${x.w[0]} ${x.w[0] === 1 ? w[0] : w[1]}`)); return g; };
      const inZ = (l) => l.filter((e) => e.ms >= z.von && e.ms < z.bis), empf = kh.filter((e) => e.empf), rw = inZ(this._w.reservoir);
      // Verschluss: Alter des Katheters
      const vs = al.filter((e) => e.code === "51004").reverse().map((e) => ({ e, k: this._w.katheter.filter((x) => x.ms <= e.ms).at(-1) })).filter((x) => x.k)
        .map(({ e, k }) => ({ n: this._tagDat(e.l.tag), w: [(e.ms - k.ms) / TAGMS], lang: `Verschluss am ${this._dat(e.ms)}`, tip: `Katheter war ${zahl((e.ms - k.ms) / STD)} Std. alt` }));
      // KH-Mengen
      const mg = new Map(); empf.forEach((e) => mg.set(e.kh, (mg.get(e.kh) || 0) + 1));
      const mengen = [...mg].sort((a, b) => a[0] - b[0]).map(([g, n]) => ({ n: `${zahl(g)} g`, w: [n], tip: `${n}× ${zahl(g)} g` }));
      // Was kam in den 3 Stunden nach Notfall-KH? (KH innerhalb einer Stunde = ein Ereignis)
      const kpl = []; [...kh].reverse().forEach((e) => { if (e.ms + 3 * STD <= Math.min(z.bis, jetzt) && (!kpl.length || e.ms - kpl.at(-1).ms > STD)) kpl.push(e); });
      const danach = (e, g, ab) => this._e.some((x) => x.k === "alarm" && x.g === g && x.ms > e.ms + ab && x.ms <= e.ms + 3 * STD);
      const nk = kpl.map((e) => [danach(e, "hyper", 0), danach(e, "hypo", STD / 2)]), pz = (n) => `${n} von ${kpl.length} (${zahl((100 * n) / Math.max(1, kpl.length))} %)`;
      const nb = [["Hoher Zucker / Anstieg", nk.filter((x) => x[0]).length, "--s2"], ["Erneut Unterzucker", nk.filter((x) => x[1]).length, "--s1"], ["Keine solche Meldung", nk.filter((x) => !x[0] && !x[1]).length, "--s0"]].map(([n, v, c]) => [n, v, `<b>${n}</b><br>${pz(v)}`, c]);
      // Zielbereich je Wochentag aus den Tageswerten
      const ZB = [["u", "unter 70", "--s1"], ["z", "70–180", "--s0"], ["h", "über 180", "--s2"]], zt = WT.map(() => [0, 0, 0]);
      const tief = new Map((this._stat?.["yourloops:zeit_unter_70"] || []).map((x) => [+new Date(x.start), x.mean]));
      (this._stat?.["yourloops:zeit_im_ziel"] || []).forEach((x) => { const ms = +new Date(x.start), u = tief.get(ms); if (ms < z.von - TAGMS || ms >= z.bis || u == null || x.mean == null) return; const t = zt[this._lokal(ms + 12 * STD).wt]; t[0] += u; t[1] += x.mean; t[2]++; });
      const zb = zt.map((t, i) => { const u = t[0] / (t[2] || 1), m = t[1] / (t[2] || 1), h = t[2] ? Math.max(0, 100 - u - m) : 0; return { n: WT[i], w: [u, m, h], tip: t[2] ? `unter 70: ${zahl(u, 1)} %<br>70–180: ${zahl(m, 1)} %<br>über 180: ${zahl(h, 1)} %<br>aus ${t[2]} Tagen` : "keine Tageswerte" }; });

      const hypo = al.filter((e) => e.g === "hypo"), hyper = al.filter((e) => e.g === "hyper"), S = (g, reihen, o) => this._saeulen(g, reihen, o);
      const gruppen = [
        ["verlauf", "Verlauf", karte("Alarme und Warnungen", je, REIHEN, S(zeit(al, REIHEN, idx), REIHEN, { name: "Alarme " + je }), !al.length)
          + karte("Monate im Vergleich", "Meldungen pro Tag, immer alle Daten", REIHEN, S(mon, REIHEN, { min: 0.5, name: "Alarme pro Tag je Monat", marken: 12 }), !mon.length)
          + karte("Häufigste Meldungen", "Anzahl im Zeitraum", REIHEN, this._balken(hf), !al.length)],
        ["zeit", "Tageszeit und Wochentag", karte("Nach Uhrzeit", "Anzahl je Stunde des Tages", REIHEN, S(std, REIHEN, { name: "Alarme nach Uhrzeit" }), !al.length)
          + karte("Nach Wochentag", "Anzahl im Zeitraum", REIHEN, S(wt, REIHEN, { name: "Alarme nach Wochentag", marken: 7 }), !al.length)
          + karte("Unterzucker: Wochentag und Uhrzeit", "je kräftiger, desto mehr Meldungen", [], this._raster(hypo, "--s1", "Unterzucker nach Wochentag und Uhrzeit"), !hypo.length)
          + karte("Hoher Zucker: Wochentag und Uhrzeit", "je kräftiger, desto mehr Meldungen", [], this._raster(hyper, "--s2", "Hoher Zucker nach Wochentag und Uhrzeit"), !hyper.length)
          + karte("Zielbereich nach Wochentag", "Schnitt der Tageswerte in Prozent", ZB, S(zb, ZB, { max: 100, name: "Zielbereich nach Wochentag", marken: 7 }), !zt.some((t) => t[2]))],
        ["kh", "Notfall-KH", karte("Notfall-KH bei Unterzucker", `Einträge ${je}`, KH, S(zeit(kh, KH, (e) => (e.empf ? 0 : 1)), KH, { name: "Notfall-KH " + je }), !kh.length)
          + karte("KH-Empfehlungen nach Uhrzeit", "Anzahl je Stunde des Tages", [], S(je24(empf, ["Empfehlung", "Empfehlungen"]), EIN, { name: "KH-Empfehlungen nach Uhrzeit" }), !empf.length)
          + karte("Bestätigte Menge", "wie oft welche Menge nach einer Empfehlung", [], S(mengen, EIN, { name: "KH-Mengen", marken: 12 }), !empf.length)
          + karte("In den 3 Stunden nach Notfall-KH", `${kpl.length} Ereignisse, beides zusammen ist möglich`, [], this._balken(nb), !kpl.length)],
        ["technik", "Sensor, Reservoir und Katheter", karte("Meldungen je Sensortag", "pro Tag, nach Alter des Dexcom-Sensors", REIHEN, S(sTage, REIHEN, { min: 0.5, name: "Meldungen je Sensortag", marken: 10 }), !al.length)
          + karte("Meldungen nach Alter des Reservoirs", "pro Tag, Stunden seit dem Wechsel", REIHEN, S(rAlter, REIHEN, { min: 0.5, name: "Meldungen nach Reservoir-Alter", marken: 7 }), !al.length)
          + karte("Verschluss: Alter des Katheters", "Tage seit dem letzten Katheterwechsel", [], S(vs, EIN, { min: 0.5, name: "Katheteralter bei Verschluss" }), !vs.length)
          + karte("Reservoir: Tage bis zum Wechsel", `gestrichelt: Schnitt ${zahl(rs.mittel, 1)} Tage`, [], rsvg, !rs.a.length)
          + karte("Reservoirwechsel nach Uhrzeit", "Anzahl je Stunde des Tages", [], S(je24(rw, ["Wechsel", "Wechsel"]), EIN, { name: "Reservoirwechsel nach Uhrzeit" }), !rw.length)
          + karte("Dexcom-Sensor: Tage bis zum Wechsel", `gestrichelt: Schnitt ${zahl(ss.mittel, 1)} Tage`, [], ssvg, !ss.a.length)],
      ];
      this.$("#dia").innerHTML = gruppen.map(([k, n, h]) => `<details class="gruppe" data-g="${k}" ${this._zu.has(k) ? "" : "open"}><summary><ha-icon icon="${{ verlauf: "mdi:chart-line", zeit: "mdi:clock-outline", kh: "mdi:candy-outline", technik: "mdi:cellphone-cog" }[k]}"></ha-icon>${n}</summary><div class="dia">${h}</div></details>`).join("");
    }

    // ---------------------------------------------------------------- Liste
    _tabelle() {
      if (!this._im) return;
      const [s, r] = this._sort, worte = this._suche.split(/\s+/).filter(Boolean);
      const l = this._im.filter((e) => (this._gruppe === "alle" || e.g === this._gruppe) && worte.every((w) => e.text.includes(w)));
      const w = (e) => (s === "g" ? GRUPPEN[e.g][0] : e.titel);
      l.sort((a, b) => (s === "t" ? r * (a.ms - b.ms) : r * w(a).localeCompare(w(b), "de") || b.ms - a.ms));
      const namen = { t: "Zeit", g: "Art", titel: "Meldung" };
      this.shadowRoot.querySelectorAll("th button").forEach((b) => { const an = b.dataset.s === s; b.textContent = namen[b.dataset.s] + (an ? (r > 0 ? " ▲" : " ▼") : ""); b.parentElement.setAttribute("aria-sort", an ? (r > 0 ? "ascending" : "descending") : "none"); });
      this.$("#treffer").textContent = l.length ? `${l.length} ${l.length === 1 ? "Eintrag" : "Einträge"}` : "Nichts gefunden. Anderen Begriff, eine andere Art oder einen längeren Zeitraum wählen.";
      this.$("#zeilen").innerHTML = l.slice(0, this._anzahl).map((e) => {
        const f = { hypo: "--s1", hyper: "--s2", geraet: "--s3" }[e.g] || "--t2", a = `<span class="art bunt" style="--f:var(${f})"><ha-icon icon="${GRUPPEN[e.g][1]}"></ha-icon>${GRUPPEN[e.g][0]}</span>`, d = this._dat(e.ms);
        return `<tr><td class="zt">${WT[e.l.wt]} ${d.slice(0, 10)}<br>${d.slice(11)}</td><td class="ar">${a}</td><td>${esc(e.titel)}<div class="det"><span class="nurklein">${GRUPPEN[e.g][0]}${e.det ? " · " : ""}</span>${esc(e.det)}</div></td></tr>`;
      }).join("");
      this.$("#mehr").hidden = l.length <= this._anzahl;
    }
  }
  customElements.define(TAG, Karte);
  (window.customCards ||= []).push({ type: TAG, name: "peBs YourLoops Meldungen", description: "Alle DBLG1-Meldungen mit Suche, Wechseln, Statistik und Diagrammen", preview: false });
})();

/* peBs YourLoops Daten – aktuelle Werte, heute, Statistik und Technik als Bilder, Balken und Kacheln
 * type: custom:pebs-yourloops-daten-karte
 * bereich: jetzt        # jetzt | heute | statistik | technik
 */
(() => {
  const TAG = "pebs-yourloops-daten-karte";
  if (customElements.get(TAG)) return;
  const P = "sensor.yourloops_", B = "binary_sensor.yourloops_", STD = 3600e3, TAGMS = 24 * STD;
  const NS_IOB = "sensor.peter_pitsbz_nightscout_insulin_on_board", NS_COB = "sensor.peter_pitsbz_nightscout_carbs_on_board";
  const BEREICHE = ["jetzt", "heute", "statistik", "technik"];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const da = (v) => v !== null && v !== undefined && v !== "" && Number.isFinite(Number(v));
  const zahl = (v, n = 0) => (da(v) ? Number(v).toLocaleString("de-DE", { minimumFractionDigits: 0, maximumFractionDigits: n }) : "–");
  const icon = (i) => `<ha-icon icon="${i}"></ha-icon>`;
  const stufe = (v) => (!da(v) ? "grau" : v < 70 ? "rot" : v <= 180 ? "gruen" : v <= 250 ? "orange" : "dunkel");
  const klemme = (v, a, b) => Math.max(a, Math.min(b, v));

  const HILFE = {
    jetzt: ["Der große Kasten zeigt den letzten Wert aus YourLoops: grün = 70–180, orange = über 180, dunkelorange = über 250, rot = unter 70. Der Punkt auf dem Balken zeigt, wo der Wert im Bereich liegt. Grau heißt: Der Wert ist älter als 20 Minuten.",
      "<b>Loop:</b> grün = läuft, orange = nicht in Betrieb (dann läuft die Sicherheitsbasalrate) mit der Zeit seit dem Umschalten.",
      "<b>Insulin aktiv (DBLG1)</b> ist der Stand beim letzten Bolus und kann deshalb älter sein; Nightscout rechnet laufend selbst.",
      "<b>Reservoir</b> ist geschätzt: Füllmenge minus abgegebenes Insulin."],
    heute: ["Alles seit Mitternacht. Der Ring zeigt die Zeit im Zielbereich, der Balken darunter die Verteilung.",
      "Bei Insulin, KH und Alarmen zeigt der Balken, wie viel vom Tagesschnitt der letzten 7 Tage heute schon erreicht ist."],
    statistik: ["7 und 14 Tage sind vollständige Tage bis gestern, „heute“ läuft noch.",
      "Haken und Ausrufezeichen beziehen sich auf die Ziele des internationalen Konsens: über 70 % im Zielbereich, unter 4 % unter 70, unter 25 % über 180, Schwankung höchstens 36 %."],
    technik: ["Die Balken zeigen, wie viel der Laufzeit schon vorbei ist: beim Sensor bis zum Ablauf, beim Reservoir bis zur Prognose, wann es leer ist.",
      "Der Verlauf der Sicherheitsbasalrate kommt aus den Einstellungen des DBLG1; der farbige Balken ist die aktuelle Stunde."],
  };
  const ALLE = "<b>Neu in 3.4:</b> Bildansicht statt Text und Tabellen. Antippen einer Kachel öffnet den Verlauf des Werts. Texte und Zahlen lassen sich markieren und kopieren. Nur zur Übersicht, keine Grundlage für Therapieentscheidungen.";

  const CSS = `
  :host{display:block;color:var(--primary-text-color);-webkit-user-select:text;user-select:text;container-type:inline-size;line-height:1.4;
    --gruen:#2e9e4f;--orange:#ef6c00;--dunkel:#d84315;--rot:#d32f2f;--blau:#4269d0;--lila:#8e63c7;--tuerkis:#1c8f86;--grau:#7b8188;--t2:var(--secondary-text-color,#666);
    --fl:var(--ha-card-background,var(--card-background-color,#fff));--rand:var(--divider-color,#ddd);--leise:color-mix(in srgb,var(--primary-text-color) 6%,transparent)}
  *{box-sizing:border-box}
  .alles{display:grid;gap:12px}
  .raster{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr))}
  .breit{grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr))}
  .k{position:relative;min-width:0;background:var(--fl);border:1px solid var(--rand);border-radius:16px;padding:14px;--f:var(--blau)}
  .k[data-e]{cursor:pointer}.k[data-e]:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
  .f-gruen{--f:var(--gruen)}.f-orange{--f:var(--orange)}.f-dunkel{--f:var(--dunkel)}.f-rot{--f:var(--rot)}.f-lila{--f:var(--lila)}.f-tuerkis{--f:var(--tuerkis)}.f-grau{--f:var(--grau)}
  .n{display:flex;align-items:center;gap:10px;font-size:14px;font-weight:500}
  .n i{flex:none;width:36px;height:36px;border-radius:11px;display:grid;place-items:center;background:color-mix(in srgb,var(--f) 17%,transparent);color:var(--f);--mdc-icon-size:21px}
  .n small{margin-left:auto;font-size:12px;font-weight:400;color:var(--t2);text-align:right}
  .w{font-size:26px;font-weight:600;line-height:34px;margin-top:8px}.w small{font-size:14px;font-weight:400;color:var(--t2)}
  .z{font-size:13px;color:var(--t2);line-height:18px}
  .chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.chips span{display:inline-flex;align-items:center;gap:5px;font-size:12.5px;line-height:17px;padding:3px 9px;border-radius:99px;background:color-mix(in srgb,var(--f) 13%,transparent);--mdc-icon-size:15px}
  .chips span.aus{background:var(--leise);color:var(--t2)}
  .bar{position:relative;height:10px;border-radius:5px;background:var(--leise);overflow:hidden;margin:10px 0 5px}.bar i{display:block;height:100%;border-radius:5px;background:var(--f)}
  .unter{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--t2)}
  .stapel{display:flex;gap:2px;height:18px;border-radius:9px;overflow:hidden;margin-top:10px}.stapel i{min-width:3px}
  .leg{display:flex;flex-wrap:wrap;gap:3px 14px;font-size:12.5px;margin-top:7px}.leg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}
  .b1{background:#a31515}.b2{background:#e57373}.b3{background:#43a047}.b4{background:#ffb74d}.b5{background:#ef6c00}.i1{background:var(--blau)}.i2{background:var(--lila)}
  /* Glukose */
  .held{color:#fff;border:0;overflow:hidden;background:linear-gradient(125deg,#1b7a3d,#35a85c)}
  .held.f-orange{background:linear-gradient(125deg,#b34700,#e2761b)}.held.f-dunkel{background:linear-gradient(125deg,#8f2408,#cf471a)}.held.f-rot{background:linear-gradient(125deg,#8e1515,#cf3636)}.held.f-grau{background:linear-gradient(125deg,#4a5058,#6d747c)}
  .held .deko{position:absolute;right:-18px;top:-14px;--mdc-icon-size:130px;opacity:.13}.held>*{position:relative}.held>.deko{position:absolute}
  .held .z,.held .n small{color:#fff}.gross{display:flex;align-items:baseline;gap:10px;margin:4px 0 2px;text-shadow:0 1px 3px rgba(0,0,0,.35)}.gross b{font-size:54px;line-height:60px;font-weight:700}.gross span{font-size:32px}.gross em{font-style:normal;font-size:14px}
  .skala{position:relative;height:12px;border-radius:6px;margin:14px 0 4px;background:linear-gradient(90deg,#ff8a80 0 10.7%,#b9f6ca 10.7% 50%,#ffd180 50% 75%,#ff8f5c 75%)}
  .skala i{position:absolute;top:50%;width:20px;height:20px;margin:-10px;border-radius:50%;background:#fff;border:4px solid #222;box-shadow:0 1px 4px rgba(0,0,0,.5)}
  .marken{position:relative;height:16px;font-size:11px}.marken span{position:absolute;transform:translateX(-50%)}
  .warn{background:color-mix(in srgb,var(--orange) 14%,var(--fl));border-color:color-mix(in srgb,var(--orange) 55%,transparent)}
  .ok{background:color-mix(in srgb,var(--gruen) 9%,var(--fl))}
  /* Reservoir als Behälter */
  .tank{display:flex;gap:14px;align-items:center;margin-top:8px}.behaelter{position:relative;flex:none;width:52px;height:74px;border:3px solid var(--f);border-top-width:5px;border-radius:6px 6px 14px 14px;overflow:hidden}
  .behaelter i{position:absolute;left:0;right:0;bottom:0;background:color-mix(in srgb,var(--f) 55%,transparent)}.behaelter b{position:absolute;inset:0;display:grid;place-items:center;font-size:13px}
  /* Ring */
  .ringzeile{display:flex;align-items:center;gap:16px;margin-top:4px}.ring{position:relative;flex:none;width:104px;height:104px}.ring svg{width:100%;height:100%}.ring circle{fill:none;stroke-width:9}
  .ring .s{stroke:var(--leise)}.ring .b{stroke:var(--f);stroke-linecap:round}.ring div{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}.ring b{font-size:24px;line-height:28px}.ring span{font-size:12px;color:var(--t2)}
  /* Statistik */
  .zeile{display:grid;grid-template-columns:64px 1fr 62px;align-items:center;gap:10px;margin-top:10px;font-size:14px}.zeile .stapel{margin:0;height:24px}.zeile b{font-size:18px;text-align:right}
  .drei{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-top:12px}.drei div{background:var(--leise);border-radius:10px;padding:6px 4px;text-align:center;min-width:0}.drei b{display:block;font-size:16px;line-height:22px}.drei span{font-size:11.5px;color:var(--t2)}
  .drei .haupt{background:color-mix(in srgb,var(--f) 14%,transparent)}
  .urteil{display:flex;align-items:center;gap:6px;margin-top:9px;font-size:12.5px;--mdc-icon-size:17px;color:var(--t2)}.urteil.ja ha-icon{color:var(--gruen)}.urteil.nein ha-icon{color:var(--orange)}
  /* Technik */
  h3{display:flex;align-items:center;gap:8px;font-size:16px;font-weight:600;margin:0 0 10px;--mdc-icon-size:21px}h3 ha-icon{color:var(--primary-color)}
  .essen{display:grid;gap:10px}.essen>div{display:grid;grid-template-columns:34px minmax(82px,1fr) repeat(3,auto);align-items:center;gap:8px;--mdc-icon-size:22px;font-size:14px}.essen ha-icon{color:var(--orange)}
  .essen span{display:inline-grid;justify-items:center;min-width:52px;padding:4px 6px;border-radius:10px;background:color-mix(in srgb,var(--orange) var(--a),transparent);font-weight:600}.essen small{font-size:11px;font-weight:400;color:var(--t2);display:block}
  .saeulen{display:flex;align-items:flex-end;gap:2px;height:84px}.saeulen i{flex:1;border-radius:3px 3px 0 0;background:color-mix(in srgb,var(--blau) 42%,transparent)}.saeulen i.jetzt{background:var(--orange)}
  .liste{display:grid;gap:8px}.liste>div{display:flex;align-items:center;gap:10px;font-size:14px}.liste small{flex:none;width:78px;color:var(--t2);font-size:12px}.liste b{margin-left:auto;white-space:nowrap}
  details>summary{cursor:pointer;color:var(--primary-color);display:flex;align-items:center;gap:7px;list-style:none;min-height:32px;font-size:13px;--mdc-icon-size:18px}details>summary::-webkit-details-marker{display:none}summary:focus-visible{outline:2px solid var(--primary-color);border-radius:6px}
  .hilfe{border:1px dashed var(--rand);border-radius:12px;padding:2px 12px}.hilfe ul{margin:2px 0 10px;padding-left:18px;font-size:13px;line-height:1.5}.hilfe li{margin-bottom:5px}
  .klein{font-size:12px;color:var(--t2)}
  @container (max-width:600px){.jetztk{grid-template-columns:repeat(2,minmax(0,1fr))}.jetztk .k{padding:11px}.jetztk .n{font-size:13px;flex-wrap:wrap;gap:8px}.jetztk .n small{margin-left:0;flex-basis:100%;text-align:left}.jetztk .w{font-size:21px;line-height:28px}.essen span{min-width:44px}.jetztk .drei{gap:3px}.jetztk .drei div{padding:5px 1px}.jetztk .drei b{font-size:14px}.jetztk .drei span{font-size:10.5px}.jetztk .urteil{font-size:11.5px}.jetztk .unter{flex-wrap:wrap}}`;

  class Karte extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._offen = new Set();
      const w = this.shadowRoot;
      const zeig = (ev) => {
        const k = ev.target.closest?.("[data-e]");
        if (!k || String(w.getSelection?.() || document.getSelection() || "").length) return;
        this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: k.dataset.e }, bubbles: true, composed: true }));
      };
      w.addEventListener("click", zeig);
      w.addEventListener("keydown", (ev) => { if ((ev.key === "Enter" || ev.key === " ") && ev.target.dataset?.e) { ev.preventDefault(); zeig(ev); } });
      w.addEventListener("toggle", (ev) => { const d = ev.target.dataset?.d; if (d) this._offen[ev.target.open ? "add" : "delete"](d); }, true);
    }
    setConfig(c) {
      const b = (c && c.bereich) || "jetzt";
      if (!BEREICHE.includes(b)) throw new Error("bereich: " + BEREICHE.join(", "));
      this._c = { ...c, bereich: b }; this._vorher = null;
      if (this._h) this._zeichnen();
    }
    static getStubConfig() { return { bereich: "jetzt" }; }
    getCardSize() { return 6; }
    getGridOptions() { return { columns: "full", rows: "auto" }; }
    connectedCallback() { this._uhr = setInterval(() => { this._vorher = null; this._zeichnen(); }, 60000); }
    disconnectedCallback() { clearInterval(this._uhr); }
    set hass(h) { this._h = h; this._zeichnen(); }

    // ---------------------------------------------------------------- Werte
    _s(id) { const s = this._h.states[id]; this._gelesen.set(id, s); return s; }
    _v(id) { const s = this._s(id)?.state; return ["unknown", "unavailable", "None", undefined, ""].includes(s) ? null : s; }
    _a(id, name) { return this._s(id)?.attributes?.[name] ?? null; }
    _datum(t, opt) { const d = new Date(t || ""); return Number.isNaN(+d) ? "–" : new Intl.DateTimeFormat("de-DE", { timeZone: this._h.config?.time_zone, ...opt }).format(d); }
    _uhrzeit(t) { return this._datum(t, { hour: "2-digit", minute: "2-digit" }); }
    _tag(t, jahr) { return this._datum(t, { day: "2-digit", month: "2-digit", ...(jahr ? { year: "numeric" } : {}) }); }
    _wann(t) {
      const ms = Date.now() - new Date(t || "");
      if (Number.isNaN(ms)) return "–";
      if (ms < 60e3) return "gerade eben";
      if (ms < STD) return `vor ${Math.floor(ms / 6e4)} Min.`;
      if (ms < TAGMS) return `vor ${Math.floor(ms / STD)} Std. ${Math.floor((ms % STD) / 6e4)} Min.`;
      if (ms < 2 * TAGMS) return `vor ${Math.floor(ms / STD)} Std.`;
      return `vor ${Math.floor(ms / TAGMS)} Tagen`;
    }
    _noch(t) {
      const ms = new Date(t || "") - Date.now();
      if (Number.isNaN(ms)) return "–";
      if (ms <= 0) return "abgelaufen";
      return ms < 2 * TAGMS ? `noch ${Math.round(ms / STD)} Std.` : `noch ${Math.floor(ms / TAGMS)} Tage`;
    }

    // ---------------------------------------------------------------- Bausteine
    _kachel(o) {
      return `<div class="k f-${o.f || "blau"} ${o.k || ""}"${o.e ? ` data-e="${o.e}" role="button" tabindex="0"` : ""}><div class="n"><i>${icon(o.i)}</i><span>${esc(o.n)}</span>${o.r ? `<small>${esc(o.r)}</small>` : ""}</div>`
        + (o.w !== undefined ? `<div class="w">${esc(o.w)}${o.u ? ` <small>${esc(o.u)}</small>` : ""}</div>` : "") + (o.t ? `<div class="z">${esc(o.t)}</div>` : "") + (o.x || "") + "</div>";
    }
    _bar(anteil, links = "", rechts = "") { return `<div class="bar"><i style="width:${klemme(anteil, 0, 100).toFixed(1)}%"></i></div>${links || rechts ? `<div class="unter"><span>${esc(links)}</span><span>${esc(rechts)}</span></div>` : ""}`; }
    _stapel(teile) { return `<div class="stapel">${teile.filter((t) => Number(t[2]) > 0.04).map((t) => `<i class="${t[0]}" style="flex:${Number(t[2])} 0 0" title="${esc(t[1])}"></i>`).join("")}</div>`; }
    _legende(teile, u, n = 1) { return `<div class="leg">${teile.filter((t) => Number(t[2]) > 0.04).map((t) => `<span><i class="${t[0]}"></i>${esc(t[1])} <b>${zahl(t[2], n)} ${u}</b></span>`).join("")}</div>`; }
    _bereiche(e) { const a = (n) => Number(this._a(e, n)) || 0; return [["b1", "unter 54", a("sehr_niedrig")], ["b2", "54–69", a("niedrig")], ["b3", "im Ziel", a("ziel")], ["b4", "181–250", a("hoch")], ["b5", "über 250", a("sehr_hoch")]]; }
    _chips(l) { const x = l.filter(Boolean); return x.length ? `<div class="chips">${x.map(([i, t, aus]) => `<span${aus ? ' class="aus"' : ""}>${icon(i)}${esc(t)}</span>`).join("")}</div>` : ""; }

    // ---------------------------------------------------------------- Jetzt
    _jetzt() {
      const g = P + "glukose", wert = this._v(g), zeit = this._a(g, "zeit"), alt = !da(wert) || Date.now() - new Date(zeit) > 20 * 6e4, d = this._a(g, "delta");
      const X = (v) => klemme(((v - 40) / 280) * 100, 2, 98);
      const held = `<div class="k held f-${alt ? "grau" : stufe(wert)}" data-e="${g}" role="button" tabindex="0"><div class="deko">${icon("mdi:water")}</div>
        <div class="n"><span>Glukose</span><small>${da(wert) ? `${this._uhrzeit(zeit)} Uhr · ${this._wann(zeit)}` : ""}</small></div>
        ${da(wert) ? `<div class="gross"><b>${zahl(wert)}</b><span>${esc(this._a(g, "pfeil") || "")}</span><em>mg/dL</em></div><div class="z">${[this._a(g, "trend"), da(d) ? `${d > 0 ? "+" : d < 0 ? "−" : "±"}${Math.abs(d)} in 5 Min.` : "", alt ? "Wert ist älter als 20 Minuten" : ""].filter(Boolean).map(esc).join(" · ")}</div>
        <div class="skala"><i style="left:${X(wert)}%"></i></div><div class="marken"><span style="left:10.7%">70</span><span style="left:50%">180</span><span style="left:75%">250</span></div>` : `<div class="gross"><b>–</b></div><div class="z">Keine aktuellen Werte</div>`}</div>`;
      const l = B + "loop_aktiv", an = this._v(l), seit = this._a(l, "seit"), frisch = this._a(l, "daten_aktuell") !== false, basal = P + "basalrate";
      const loop = this._kachel({ e: l, f: an === "on" ? "gruen" : an === "off" ? "orange" : "grau", k: an === "on" ? "ok" : an === "off" ? "warn" : "", i: an === "on" ? "mdi:sync-circle" : "mdi:sync-alert", n: "Loop",
        w: an === "on" ? "Läuft" : an === "off" ? "Nicht in Betrieb" : "Unbekannt", t: [an === "off" ? this._a(l, "modus") : "", seit ? `seit ${this._uhrzeit(seit)} Uhr (${this._wann(seit)})` : "", frisch ? "" : "Daten nicht aktuell"].filter(Boolean).join(" · "),
        x: this._chips([["mdi:chart-bell-curve-cumulative", `Basalrate ${zahl(this._v(basal), 2)} IE/h`], this._a(basal, "modus") && [this._a(basal, "modus") === "Sicherheitsbasal" ? "mdi:shield-half-full" : "mdi:autorenew", this._a(basal, "modus")]]) });
      const r = P + "reservoir_fuellstand", pr = Number(this._a(r, "prozent")), leer = this._v(P + "reservoir_leer"), stunden = Number(this._a(r, "reicht_noch_stunden"));
      const tank = this._kachel({ e: r, f: !da(this._v(r)) ? "grau" : da(this._a(r, "reicht_noch_stunden")) && stunden < 12 ? "orange" : "tuerkis", i: "mdi:cup-water", n: "Reservoir", r: "geschätzt",
        x: `<div class="tank"><div class="behaelter"><i style="height:${klemme(pr || 0, 0, 100)}%"></i><b>${da(this._a(r, "prozent")) ? zahl(pr) + " %" : "–"}</b></div><div><div class="w" style="margin:0">${zahl(this._v(r))} <small>IE</small></div><div class="z">${leer ? `reicht bis etwa ${esc(this._datum(leer, { weekday: "short" }))} ${this._tag(leer)}<br>${this._noch(leer)}` : ""}</div></div></div>` });
      const iob = P + "insulin_aktiv";
      const aktiv = this._kachel({ e: iob, f: "lila", i: "mdi:needle", n: "Insulin aktiv", w: zahl(this._v(iob), 1), u: "IE", t: `laut DBLG1 beim Bolus um ${this._uhrzeit(this._a(iob, "zeit"))} Uhr`,
        x: this._chips([this._v(NS_IOB) !== null && ["mdi:needle", `Nightscout ${zahl(this._v(NS_IOB), 1)} IE`], this._v(NS_COB) !== null && ["mdi:food-apple-outline", `KH aktiv ${zahl(this._v(NS_COB))} g`]]) });

      const b = P + "letzter_bolus", m = P + "letzte_mahlzeit", x = P + "letzte_extra_kh", a = P + "letzter_alarm", art = this._a(a, "art");
      const zul = this._kachel({ e: b, f: "lila", i: "mdi:needle", n: "Letzter Bolus", r: this._wann(this._a(b, "zeit")), w: zahl(this._v(b), 2), u: "IE", t: `${this._zeitpunkt(this._a(b, "zeit"))} · ${this._a(b, "art") || "–"}`, x: this._chips([da(this._a(b, "insulin_aktiv_dabei")) && ["mdi:water-percent", `${zahl(this._a(b, "insulin_aktiv_dabei"), 1)} IE aktiv`]]) })
        + this._kachel({ e: m, f: "tuerkis", i: "mdi:silverware-fork-knife", n: "Letzte Mahlzeit", r: this._wann(this._a(m, "zeit")), w: zahl(this._v(m)), u: "g KH", t: this._zeitpunkt(this._a(m, "zeit")),
          x: this._chips([da(this._a(m, "empfohlen_ie")) && ["mdi:thumb-up-outline", `empfohlen ${zahl(this._a(m, "empfohlen_ie"), 1)} IE`], da(this._a(m, "abgegeben_ie")) && ["mdi:needle", `abgegeben ${zahl(this._a(m, "abgegeben_ie"), 1)} IE${this._a(m, "bolus") ? ` (${this._a(m, "bolus")})` : ""}`], this._a(m, "fettreich") && ["mdi:cheese", "fettreich"]]) })
        + this._kachel({ e: x, f: "orange", i: "mdi:candy-outline", n: "Letzte Extra-KH", r: this._wann(this._a(x, "zeit")), w: zahl(this._v(x)), u: "g", t: this._zeitpunkt(this._a(x, "zeit")), x: this._chips([this._a(x, "vom_system_empfohlen") && ["mdi:robot-outline", "vom System empfohlen"]]) })
        + this._kachel({ e: a, f: art === "Hypo" ? "rot" : art === "Hyper" ? "orange" : "grau", i: art === "Hypo" ? "mdi:arrow-down-bold" : art === "Hyper" ? "mdi:arrow-up-bold" : "mdi:bell-outline", n: "Letzter Alarm", r: this._a(a, "zeit") ? this._wann(this._a(a, "zeit")) : "", w: this._v(a) || "keiner", t: this._a(a, "zeit") ? this._zeitpunkt(this._a(a, "zeit")) : "",
          x: this._chips([this._a(a, "code") && ["mdi:pound", `Code ${this._a(a, "code")}`], this._a(a, "quittiert") && ["mdi:check", this._a(a, "quittiert") === "ja" ? "bestätigt" : `bestätigt: ${this._a(a, "quittiert")}`]]) });
      const st = P + "status", ab = this._a(st, "tageswerte_ab");
      return `<div class="raster breit">${held}${loop}${tank}${aktiv}</div><div class="raster jetztk">${zul}</div>`
        + `<div class="klein">Daten ${this._wann(this._v(P + "letzte_daten"))} · Nightscout: ${esc(this._a(st, "nightscout") || "–")} · Tageswerte: ${zahl(this._a(st, "tageswerte") || 0)}${ab ? ` seit ${this._tag(ab, true)}` : ""}</div>`;
    }
    _zeitpunkt(t) {
      if (Number.isNaN(+new Date(t || ""))) return "–";
      const heute = this._tag(Date.now()), tag = this._tag(t);
      return `${tag === heute ? "heute" : tag === this._tag(Date.now() - TAGMS) ? "gestern" : `am ${tag}`} um ${this._uhrzeit(t)} Uhr`;
    }

    // ---------------------------------------------------------------- Heute
    _heute() {
      const z = P + "zeit_im_ziel_heute", tir = this._v(z), t = this._bereiche(z), u = 2 * Math.PI * 44, schnitt = this._v(P + "zeit_im_ziel_7_tage");
      const f = !da(tir) ? "grau" : tir > 70 ? "gruen" : tir >= 50 ? "orange" : "rot", diff = da(tir) && da(schnitt) ? Math.round(tir - schnitt) : null;
      const ring = `<div class="k f-${f}" data-e="${z}" role="button" tabindex="0"><div class="n"><i>${icon("mdi:bullseye-arrow")}</i><span>Im Zielbereich</span></div><div class="ringzeile"><div class="ring"><svg viewBox="0 0 104 104"><circle class="s" cx="52" cy="52" r="44"/>${da(tir) && tir > 0 ? `<circle class="b" cx="52" cy="52" r="44" stroke-dasharray="${(u * tir) / 100} ${u}" transform="rotate(-90 52 52)"/>` : ""}</svg><div><b>${da(tir) ? zahl(tir) + " %" : "–"}</b><span>heute</span></div></div>
        <div><b>${!da(tir) ? "Noch keine Werte" : tir > 70 ? "Bisher über 70 %" : "Ziel: über 70 %"}</b><div class="z">${diff === null ? "" : diff === 0 ? "wie der Schnitt der letzten 7 Tage" : `${Math.abs(diff)} Punkte ${diff > 0 ? "besser als der" : "unter dem"} Schnitt der letzten 7 Tage (${zahl(schnitt)} %)`}</div></div></div>${da(tir) ? this._stapel(t) + this._legende(t, "%") : ""}</div>`;
      const ins = P + "insulin_heute", ba = this._v(P + "basal_heute"), bo = this._v(P + "bolus_heute"), im = this._v(P + "insulin_pro_tag_7_tage"), teile = [["i1", "Basal", ba], ["i2", "Bolus", bo]];
      const vgl = (w, m, n, e) => (da(w) && Number(m) > 0 ? this._bar((w / m) * 100, `${zahl((w / m) * 100)} % vom Tagesschnitt`, `Ø ${zahl(m, n)}${e}`) : "");
      const insulin = this._kachel({ e: ins, f: "lila", i: "mdi:needle", n: "Insulin", w: zahl(this._v(ins), 1), u: "IE", x: this._stapel(teile) + this._legende(teile, "IE") + vgl(this._v(ins), im, 0, " IE") });
      const k = P + "kh_heute", mz = this._a(k, "mahlzeiten"), al = P + "alarme_heute", n = this._v(al), gm = P + "glukose_mittel_heute", cv = this._v(P + "glukose_cv_heute");
      return `<div class="raster breit">${ring}${insulin}</div><div class="raster jetztk">`
        + this._kachel({ e: gm, f: stufe(this._v(gm)), i: "mdi:chart-bell-curve", n: "Ø Glukose", w: zahl(this._v(gm)), u: "mg/dL", x: this._chips([da(cv) && ["mdi:sine-wave", `Schwankung ${zahl(cv, 1)} %`]]) })
        + this._kachel({ e: k, f: "tuerkis", i: "mdi:silverware-fork-knife", n: "Kohlenhydrate", w: zahl(this._v(k)), u: "g", t: da(mz) ? `${mz} ${Number(mz) === 1 ? "Mahlzeit" : "Mahlzeiten"} eingegeben` : "", x: vgl(this._v(k), this._v(P + "kh_pro_tag_7_tage"), 0, " g") })
        + this._kachel({ e: P + "extra_kh_heute", f: Number(this._v(P + "extra_kh_heute")) > 0 ? "orange" : "gruen", i: "mdi:candy-outline", n: "Extra-KH", w: zahl(this._v(P + "extra_kh_heute")), u: "g" })
        + this._kachel({ e: al, f: Number(n) > 0 ? "orange" : "gruen", i: "mdi:bell-outline", n: "Alarme", w: zahl(n), x: this._chips([Number(this._a(al, "hypo")) > 0 && ["mdi:arrow-down-bold", `${this._a(al, "hypo")}× niedrig`], Number(this._a(al, "hyper")) > 0 && ["mdi:arrow-up-bold", `${this._a(al, "hyper")}× hoch`], Number(this._a(al, "geraet")) > 0 && ["mdi:cellphone-cog", `${this._a(al, "geraet")}× Gerät`]]) + vgl(n, this._v(P + "alarme_pro_tag_7_tage"), 1, " pro Tag") })
        + "</div>";
    }

    // ---------------------------------------------------------------- Statistik
    _statistik() {
      const Z = [["heute", "heute"], ["7_tage", "7 Tage"], ["14_tage", "14 Tage"]];
      const tir = `<div class="k"><h3>${icon("mdi:bullseye-arrow")}Zeit in Bereichen</h3>${Z.map(([s, n]) => { const e = `${P}zeit_im_ziel_${s}`; return `<div class="zeile"><span>${n}</span>${da(this._v(e)) ? this._stapel(this._bereiche(e)) : "<span></span>"}<b style="color:var(--${Number(this._v(e)) > 70 ? "gruen" : "orange"})">${zahl(this._v(e))} %</b></div>`; }).join("")}${this._legende(this._bereiche(P + "zeit_im_ziel_14_tage"), "%")}<div class="klein" style="margin-top:4px">Zahlen in der Legende: 14 Tage. Rechts: Zeit im Zielbereich.</div></div>`;
      const k = (i, f, n, ids, st, u, ziel) => {
        const werte = Z.map(([s, name], j) => [name, ids[j] ? this._v(P + ids[j]) : null, ids[j]]), v = werte[2][1];
        const urteil = ziel && da(v) ? `<div class="urteil ${ziel[0](Number(v)) ? "ja" : "nein"}">${icon(ziel[0](Number(v)) ? "mdi:check-circle" : "mdi:alert-circle-outline")}${esc(ziel[1])}</div>` : "";
        return `<div class="k f-${f}" data-e="${P + ids[2]}" role="button" tabindex="0"><div class="n"><i>${icon(i)}</i><span>${esc(n)}</span>${u ? `<small>${esc(u)}</small>` : ""}</div><div class="drei">${werte.map(([name, w, id], j) => `<div${j === 1 ? ' class="haupt"' : ""}><b>${id ? zahl(w, st) : "–"}</b><span>${name}</span></div>`).join("")}</div>${urteil}</div>`;
      };
      const d = (x, erst) => [erst || `${x}_heute`, `${x}_7_tage`, `${x}_14_tage`], seit = this._v(P + "daten_seit");
      return tir + `<div class="raster jetztk">`
        + k("mdi:arrow-down-bold", "rot", "Unter 70", d("zeit_unter_70"), 1, "%", [(v) => v < 4, "14 Tage · Ziel unter 4 %"])
        + k("mdi:arrow-up-bold", "orange", "Über 180", d("zeit_ueber_180"), 0, "%", [(v) => v < 25, "14 Tage · Ziel unter 25 %"])
        + k("mdi:chart-bell-curve", "blau", "Ø Glukose", d("glukose_mittel"), 0, "mg/dL")
        + k("mdi:sine-wave", "lila", "Schwankung (CV)", d("glukose_cv"), 1, "%", [(v) => v <= 36, "14 Tage · Ziel höchstens 36 %"])
        + k("mdi:test-tube", "tuerkis", "GMI (geschätzter HbA1c)", [null, "gmi_7_tage", "gmi_14_tage"], 1, "%")
        + k("mdi:needle", "lila", "Insulin pro Tag", d("insulin_pro_tag", "insulin_heute"), 0, "IE")
        + k("mdi:chart-bell-curve-cumulative", "blau", "Basal-Anteil", d("basal_anteil"), 0, "%")
        + k("mdi:silverware-fork-knife", "tuerkis", "KH pro Tag", d("kh_pro_tag", "kh_heute"), 0, "g")
        + k("mdi:bell-outline", "orange", "Alarme pro Tag", d("alarme_pro_tag", "alarme_heute"), 1, "")
        + k("mdi:sync-circle", "gruen", "Loop-Anteil", d("loop_anteil"), 0, "%")
        + k("mdi:access-point", "gruen", "Sensornutzung", d("sensornutzung"), 0, "%")
        + `</div><div class="klein">7 und 14 Tage = vollständige Tage bis gestern (${esc(this._a(P + "zeit_im_ziel_14_tage", "zeitraum") || "–")}), heute = bisher. GMI aus dem Mittelwert (3,31 + 0,02392 × mg/dL). Langzeitverlauf unten ab ${seit ? this._tag(seit, true) : "–"}.</div>`;
    }

    // ---------------------------------------------------------------- Technik
    _technik() {
      const tag = (t) => `${this._datum(t, { weekday: "short" })} ${this._tag(t, true)}, ${this._uhrzeit(t)} Uhr`;
      const lauf = (von, bis) => { const a = +new Date(von || ""), e = +new Date(bis || ""); return e > a ? ((Date.now() - a) / (e - a)) * 100 : 0; };
      const r = P + "reservoir_gewechselt", c = P + "katheter_gewechselt", s = P + "sensor_gestartet", se = this._v(P + "sensor_ende"), te = P + "transmitter_ende", rl = this._v(P + "reservoir_leer"), h = P + "hba1c";
      const bald = (t, std) => (t && new Date(t) - Date.now() < std * STD ? "orange" : "tuerkis");
      const leben = this._kachel({ e: r, f: bald(rl, 12), i: "mdi:cup-water", n: "Reservoir", w: this._v(r) ? this._wann(this._v(r)) : "–", t: this._v(r) ? `gewechselt ${tag(this._v(r))}` : "", x: rl ? this._bar(lauf(this._v(r), rl), `${this._noch(rl)}`, `leer etwa ${this._tag(rl)}`) : "" })
        + this._kachel({ e: c, f: "tuerkis", i: "mdi:needle", n: "Katheter", w: this._v(c) ? this._wann(this._v(c)) : "–", t: this._v(c) ? `gewechselt ${tag(this._v(c))}` : "" })
        + this._kachel({ e: P + "sensor_ende", f: bald(se, 24), i: "mdi:access-point", n: "Dexcom-Sensor", w: this._noch(se), t: se ? `läuft bis ${tag(se)}` : "", x: this._v(s) && se ? this._bar(lauf(this._v(s), se), `gestartet ${this._tag(this._v(s))}`, `Ende ${this._tag(se)}`) : "" })
        + this._kachel({ e: te, f: bald(this._v(te), 14 * 24), i: "mdi:radio-tower", n: "Transmitter", w: this._noch(this._v(te)), t: this._v(te) ? `läuft bis ${tag(this._v(te))}` : "" })
        + this._kachel({ e: h, f: "blau", i: "mdi:test-tube", n: "HbA1c (Eintrag)", w: zahl(this._v(h), 1), u: "%", t: this._a(h, "datum") ? `vom ${this._tag(this._a(h, "datum"), true)}` : "" });
      const modi = [["sport_angekuendigt", "mdi:run", "Sport"], ["zen_modus", "mdi:meditation", "Zen-Modus"], ["vertraulicher_modus", "mdi:incognito", "Vertraulich"], ["nachtmodus", "mdi:weather-night", "Nachtmodus"], ["energiesparmodus", "mdi:leaf", "Energiesparen"], ["gleich_essen", "mdi:food", "Gleich essen"]];
      const sp = P + "letzte_sportankuendigung";
      const modus = `<div class="k f-gruen"><h3>${icon("mdi:tune-variant")}Modi</h3>${this._chips(modi.map(([k, i, n]) => { const an = this._v(B + k) === "on"; return [i, `${n}: ${an ? "an" : "aus"}`, !an]; }))}${this._v(sp) ? `<div class="z" style="margin-top:10px">Letzte Sport-Ankündigung: ${tag(this._v(sp))}${da(this._a(sp, "dauer_min")) ? ` · ${zahl(this._a(sp, "dauer_min"))} Min.` : ""}${this._a(sp, "intensitaet") ? ` · ${esc(this._a(sp, "intensitaet"))}` : ""}</div>` : ""}</div>`;
      const E = P + "einstellung_", essen = `<div class="k"><h3>${icon("mdi:silverware-fork-knife")}Mahlzeitgrößen</h3><div class="essen">${[["mdi:coffee", "Frühstück", "fruehstueck"], ["mdi:silverware-fork-knife", "Mittagessen", "mittag"], ["mdi:pasta", "Abendessen", "abend"]].map(([i, n, k]) => `<div>${icon(i)}<div>${n}<small>Faktor ${zahl(this._v(`${E}mahlzeitfaktor_${k}`))} %</small></div>${[["klein", 9], ["mittel", 17], ["gross", 27]].map(([g, a]) => `<span style="--a:${a}%">${zahl(this._v(`${E}${k}_${g}`))} g<small>${g === "gross" ? "groß" : g}</small></span>`).join("")}</div>`).join("")}</div></div>`;
      const sb = P + "sicherheitsbasal", profil = Object.entries(this._a(sb, "profil") || {}).sort((a, b) => a[0].localeCompare(b[0])), max = Math.max(0.1, ...profil.map((x) => Number(x[1]))), jetzt = this._uhrzeit(Date.now()).slice(0, 2);
      const aktuell = profil.filter((x) => x[0].slice(0, 2) <= jetzt).at(-1)?.[0];
      const basal = `<div class="k"><h3>${icon("mdi:shield-half-full")}Sicherheitsbasal</h3><div class="z">jetzt <b style="color:var(--orange)">${zahl(this._v(sb), 2)} IE/h</b> · ${zahl(this._a(sb, "summe_24h"), 1)} IE pro Tag · höchster Wert ${zahl(max, 2)}</div>${profil.length ? `<div class="saeulen" style="margin-top:10px">${profil.map(([t, v]) => `<i class="${t === aktuell ? "jetzt" : ""}" style="height:${((v / max) * 100).toFixed(1)}%" title="${esc(t)} Uhr: ${zahl(v, 2)} IE/h"></i>`).join("")}</div><div class="unter" style="margin-top:3px"><span>0 Uhr</span><span>6</span><span>12</span><span>18</span><span>24</span></div>
        <details data-d="basal"${this._offen.has("basal") ? " open" : ""}><summary>${icon("mdi:format-list-numbered")}Alle Stunden</summary><div class="z">${profil.map(([t, v]) => `${esc(t)} <b>${zahl(v, 2)}</b>`).join(" · ")}</div></details>` : ""}</div>`;
      const ae = P + "letzte_einstellungsaenderung", verlauf = (this._a(ae, "verlauf") || []).slice(0, 10).map((x) => /^(\S+)\s+(\S+)\s+(.+?):\s+(.+)$/.exec(x) || [x, "", "", x, ""]);
      const zeile = (m) => `<div><small>${esc(m[1])}<br>${esc(m[2])}</small><span>${esc(m[3])}</span><b>${esc(m[4])}</b></div>`;
      const aenderung = `<div class="k"><h3>${icon("mdi:history")}Einstellungsänderungen</h3>${verlauf.length ? `<div class="liste">${verlauf.slice(0, 4).map(zeile).join("")}</div>${verlauf.length > 4 ? `<details data-d="aend"${this._offen.has("aend") ? " open" : ""}><summary>${icon("mdi:chevron-down")}${verlauf.length - 4} weitere</summary><div class="liste">${verlauf.slice(4).map(zeile).join("")}</div></details>` : ""}` : `<div class="z">Keine Änderungen bekannt.</div>`}<div class="klein" style="margin-top:6px">${zahl(this._a(ae, "anzahl") || 0)} seit Datenbeginn</div></div>`;
      const fu = P + "fernueberwachung", fa = (n) => zahl(this._a(fu, n));
      const fern = `<div class="k"><h3>${icon("mdi:account-eye-outline")}Fernüberwachung durch das Team</h3><div class="z">Grenzen ${fa("sehr_niedrig")} / ${fa("niedrig")} / ${fa("hoch")} / ${fa("sehr_hoch")} mg/dL</div>${this._chips([["mdi:arrow-down-bold", `Warnung unter Bereich ab ${fa("warnung_zeit_unter_bereich_prozent")} %`], ["mdi:arrow-up-bold", `über Bereich ab ${fa("warnung_zeit_ueber_bereich_prozent")} %`], ["mdi:swap-vertical", `außerhalb ab ${fa("warnung_zeit_ausserhalb_prozent")} %`], ["mdi:access-point-off", `Datenlücken ab ${fa("warnung_datenluecken_prozent")} %`]])}</div>`;
      return `<div class="raster jetztk">${leben}</div><div class="raster breit">${modus}${essen}${basal}${aenderung}${fern}</div>`;
    }

    // ---------------------------------------------------------------- Zeichnen
    _zeichnen() {
      if (!this._c || !this._h) return;
      if (this._vorher && [...this._vorher].every(([id, s]) => this._h.states[id] === s)) return;
      const auswahl = this.shadowRoot.getSelection?.();
      if (auswahl && String(auswahl).length) return; // Markiertes nicht wegzeichnen – kommt mit dem nächsten Wert
      this._gelesen = new Map();
      const b = this._c.bereich, inhalt = this[`_${b}`]();
      this._vorher = this._gelesen;
      const hilfe = this._c.hilfe === false ? "" : `<details class="hilfe" data-d="hilfe"${this._offen.has("hilfe") ? " open" : ""}><summary>${icon("mdi:help-circle-outline")}So funktioniert's</summary><ul>${[...HILFE[b], ALLE].map((x) => `<li>${x}</li>`).join("")}</ul></details>`;
      const html = `<style>${CSS}</style><div class="alles">${inhalt}${hilfe}</div>`;
      if (html !== this._html) { this._html = html; this.shadowRoot.innerHTML = html; }
    }
  }
  customElements.define(TAG, Karte);
  (window.customCards ||= []).push({ type: TAG, name: "peBs YourLoops Daten", description: "Aktuelle Werte, heute, Statistik und Technik als Bilder, Balken und Kacheln", preview: false });
})();

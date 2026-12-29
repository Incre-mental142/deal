/* DEL Deal Radar — dashboard app (no frameworks) */
"use strict";

/* ---------------- destination coordinates [lon, lat] ---------------- */
const COORDS = {
  DEL: [77.10, 28.56], LON: [-0.12, 51.51], DXB: [55.36, 25.25], BKK: [100.75, 13.69],
  SIN: [103.99, 1.36], MLE: [73.53, 4.19], KTM: [85.36, 27.70], CMB: [79.88, 7.18],
  KUL: [101.71, 3.14], DPS: [115.17, -8.75], IST: [28.75, 41.26], PAR: [2.55, 49.01],
  TYO: [139.78, 35.56], AUH: [54.65, 24.43], DOH: [51.61, 25.27], MCT: [58.28, 23.60],
  ALA: [76.90, 43.24], TAS: [69.28, 41.26], GYD: [49.86, 40.47], TBS: [44.80, 41.70],
  EVN: [44.40, 40.15], CGK: [106.66, -6.13], SGN: [106.66, 10.82], HAN: [105.81, 21.22],
  HKG: [113.91, 22.31], SEL: [126.45, 37.46], HKT: [98.31, 8.11], CNX: [98.96, 18.77],
  FRA: [8.57, 50.03], AMS: [4.76, 52.31], ZRH: [8.55, 47.46], ROM: [12.25, 41.80],
  MIL: [8.72, 45.63], VIE: [16.57, 48.11], MAD: [-3.57, 40.49], ATH: [23.95, 37.94],
  CAI: [31.41, 30.12], AMM: [35.95, 31.72], NBO: [36.93, -1.32], MRU: [57.68, -20.43],
  SEZ: [55.52, -4.67], RUH: [46.73, 24.96], ADD: [38.80, 8.98], KGL: [30.14, -1.97],
  DAR: [39.21, -6.88], JNB: [28.24, -26.14], SVO: [37.41, 55.97], PEK: [116.60, 40.08],
  PVG: [121.80, 31.14], CAN: [113.30, 23.39], NYC: [-73.78, 40.64], ORD: [-87.90, 41.98],
  SFO: [-122.38, 37.62], YYZ: [-79.63, 43.68], SYD: [151.18, -33.95], MEL: [144.84, -37.67],
  MNL: [121.02, 14.51], TPE: [121.23, 25.08], BAH: [50.63, 26.27], WAW: [20.97, 52.17],
  FRU: [74.48, 43.06],
  // domestic India
  GOI: [73.81, 15.38], GOX: [73.86, 15.74], BOM: [72.87, 19.09], BLR: [77.71, 13.20],
  MAA: [80.17, 12.99], CCU: [88.45, 22.65], HYD: [78.43, 17.24], COK: [76.40, 10.15],
  PNQ: [73.92, 18.58], AMD: [72.63, 23.07], JAI: [75.81, 26.82], UDR: [73.90, 24.62],
  VNS: [82.86, 25.45], DED: [78.18, 30.19], ATQ: [74.80, 31.71], SXR: [74.77, 33.99],
  IXL: [77.55, 34.14], GAU: [91.59, 26.11], IXB: [88.32, 26.68], IXZ: [92.79, 11.64],
};

/* ---------------- discount bands ---------------- */
const BANDS = {
  EPIC: { emoji: "🔥", label: "EPIC", desc: "35%+ below usual" },
  GREAT: { emoji: "⚡", label: "GREAT", desc: "25–34% below usual" },
  GOOD: { emoji: "✅", label: "GOOD", desc: "15–24% below usual" },
};
const VISA_EASY = new Set(["visa_free", "voa", "eta"]);
const REGION_LABELS = {
  domestic: "India · domestic", south_asia: "South Asia", se_asia: "Southeast Asia",
  gulf: "Gulf & Middle East", central_asia: "Central Asia & Caucasus",
  east_asia: "East Asia", africa: "Africa", europe: "Europe",
  americas: "Americas", oceania: "Oceania",
};

/* ---------------- state ---------------- */
let DATA = null;
let MAP_READY = false;
const state = {
  q: "", epic: false, visa: false, direct: false, nearby: false,
  month: "", sort: "score", scope: "all",
};
let settings = loadSettings();
const idAssigned = new Set();

/* ---------------- tiny utils ---------------- */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => [...document.querySelectorAll(sel)];
const byId = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));
const nf = new Intl.NumberFormat("en-IN");
const fmtN = (x) => nf.format(Math.round(x || 0));

function fmtDay(iso) {
  return new Date(iso + "T00:00:00").toLocaleDateString("en-IN",
    { weekday: "short", day: "numeric", month: "short" });
}
function fmtMonth(key) {
  return new Date(key + "-01T00:00:00").toLocaleDateString("en-IN",
    { month: "short", year: "numeric" });
}
function siteUrl() { return location.origin + location.pathname; }
function ageHours(iso) {
  return iso ? (Date.now() - new Date(iso).getTime()) / 36e5 : 0;
}
function toast(msg) {
  const t = byId("toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast._h);
  toast._h = setTimeout(() => { t.hidden = true; }, 2400);
}
async function fetchJSON(url, bust) {
  const u = bust ? url + "?t=" + Date.now() : url;
  const r = await fetch(u);
  if (!r.ok) throw new Error(r.status + " " + url);
  return r.json();
}
function googleFlights(origin, iata, out, ret) {
  const q = `Flights from ${origin} to ${iata} on ${out} through ${ret}`;
  return "https://www.google.com/travel/flights?q=" + encodeURIComponent(q) + "&curr=INR";
}
function usualTitle(d) {
  return d.usual_source === "history"
    ? "Usual price = median of scanned fares over the last 30 days (sale days excluded)"
    : "Usual price = curated typical price (Google-Flights-typical) — builds from 30 days of scans soon";
}

/* ---------------- settings ---------------- */
function loadSettings() {
  try { return JSON.parse(localStorage.getItem("ddr-settings")) || {}; }
  catch { return {}; }
}
function saveSettings() {
  localStorage.setItem("ddr-settings", JSON.stringify(settings));
}
function applyTheme() {
  const pref = settings.theme || "system";
  const dark = pref === "dark" ||
    (pref === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
}

/* ---------------- filtering ---------------- */
function dealMatches(d) {
  if (state.scope === "domestic" && d.region !== "domestic") return false;
  if (state.scope === "international" && d.region === "domestic") return false;
  if (state.epic && d.tier !== "EPIC") return false;
  if (state.visa && !VISA_EASY.has(d.visa.status)) return false;
  if (state.direct && !d.direct) return false;
  if (state.nearby && d.origin.code === "DEL") return false;
  if (state.month && !d.out_date.startsWith(state.month)) return false;
  if (state.q) {
    const hay = (d.city + " " + d.country + " " + d.airlines.join(" ")).toLowerCase();
    if (!hay.includes(state.q)) return false;
  }
  return true;
}
function filteredDeals() {
  const list = (DATA?.deals || []).filter(dealMatches);
  const cmp = {
    score: (a, b) => b.score - a.score || a.effective_inr - b.effective_inr,
    savings: (a, b) => b.savings_pct - a.savings_pct,
    price: (a, b) => a.effective_inr - b.effective_inr,
    date: (a, b) => a.out_date.localeCompare(b.out_date),
  }[state.sort] || ((a, b) => b.score - a.score);
  return list.sort(cmp);
}
function rowMatches(r) {
  if (state.scope === "domestic" && r.region !== "domestic") return false;
  if (state.scope === "international" && r.region === "domestic") return false;
  if (state.q) {
    const hay = (r.city + " " + r.country).toLowerCase();
    if (!hay.includes(state.q)) return false;
  }
  if (state.month && r.best_out_date && !r.best_out_date.startsWith(state.month)) return false;
  return true;
}

/* ---------------- map ---------------- */
const PX = (lon) => (lon + 180) * 2;
const PY = (lat) => (90 - lat) * 2;

async function buildLand() {
  try {
    const geo = await fetchJSON("world.geo.json");
    let out = "";
    for (const f of geo.features || []) {
      const g = f.geometry;
      if (!g) continue;
      const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
      let d = "";
      for (const poly of polys) {
        for (const ring of poly) {
          for (let i = 0; i < ring.length; i++) {
            d += (i === 0 ? "M" : "L") + PX(ring[i][0]).toFixed(1) + " " + PY(ring[i][1]).toFixed(1);
          }
          d += "Z";
        }
      }
      out += `<path d="${d}"/>`;
    }
    byId("map-land").innerHTML = out;
    MAP_READY = true;
  } catch (e) {
    console.warn("world map base layer failed:", e);
  }
}

function arcPath(a, b) { // a,b = [x,y]
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const dist = Math.hypot(dx, dy) || 1;
  const bow = Math.min(46, dist * 0.25);
  let cx = (a[0] + b[0]) / 2 + (-dy / dist) * bow;
  let cy = (a[1] + b[1]) / 2 + (dx / dist) * bow;
  if (cy > (a[1] + b[1]) / 2) { // curve northward for the classic flight-arc look
    cx = (a[0] + b[0]) / 2 - (-dy / dist) * bow;
    cy = (a[1] + b[1]) / 2 - (dx / dist) * bow;
  }
  return `M ${a[0].toFixed(1)} ${a[1].toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${b[0].toFixed(1)} ${b[1].toFixed(1)}`;
}

function bestDealByDest(deals) {
  const m = new Map();
  for (const d of deals) {
    const cur = m.get(d.dest_key);
    if (!cur || d.savings_pct > cur.savings_pct) m.set(d.dest_key, d);
  }
  return m;
}

function renderMap() {
  if (!MAP_READY || !DATA) return;
  const layer = byId("map-layer");
  const legend = byId("map-legend");
  const deals = filteredDeals();
  const byDest = bestDealByDest(deals);
  const dealCount = {};
  for (const d of deals) dealCount[d.dest_key] = (dealCount[d.dest_key] || 0) + 1;
  const home = COORDS.DEL;

  let svg = "";
  svg += `<circle class="halo" cx="${PX(home[0])}" cy="${PY(home[1])}" r="5"/>`;
  svg += `<circle class="dot-home" cx="${PX(home[0])}" cy="${PY(home[1])}" r="4.4"/>`;
  svg += `<text class="map-label" x="${PX(home[0]) + 8}" y="${PY(home[1]) + 4}">DEL</text>`;

  for (const r of DATA.best_prices || []) {
    if (byDest.has(r.dest_key) || !COORDS[r.dest_key]) continue;
    if (state.scope === "domestic" && r.region !== "domestic") continue;
    if (state.scope === "international" && r.region === "domestic") continue;
    const [lon, lat] = COORDS[r.dest_key];
    svg += `<circle class="dot-muted" data-row="${esc(r.dest_key)}" cx="${PX(lon)}" cy="${PY(lat)}" r="2.6"/>`;
  }

  for (const [key, d] of byDest) {
    const c = COORDS[key];
    if (!c) continue;
    svg += `<path class="arc ${d.tier}" d="${arcPath([PX(home[0]), PY(home[1])], [PX(c[0]), PY(c[1])])}"/>`;
    svg += `<circle class="dot ${d.tier}" cx="${PX(c[0])}" cy="${PY(c[1])}" r="5"/>`;
    svg += `<circle class="hit" data-deal="${esc(key)}" cx="${PX(c[0])}" cy="${PY(c[1])}" r="13"/>`;
  }
  layer.innerHTML = svg;

  const counts = { EPIC: 0, GREAT: 0, GOOD: 0 };
  for (const d of byDest.values()) counts[d.tier]++;
  legend.innerHTML = Object.entries(BANDS).map(([k, b]) =>
    `<span class="legend-chip"><span class="swatch" style="background:var(--${k.toLowerCase()})"></span>${b.emoji} ${b.label} · ${b.desc} · ${counts[k]}</span>`
  ).join("");
}

function mapTipHTML(target) {
  const key = target.dataset.deal || target.dataset.row;
  if (!key || !DATA) return "";
  if (target.dataset.deal) {
    const d = bestDealByDest(filteredDeals()).get(key);
    if (!d) return "";
    const extra = (dealCountCached()[key] || 1) > 1
      ? `<div class="muted">${dealCountCached()[key]} deals for this sector</div>` : "";
    return `<b>${d.flag} ${esc(d.city)}</b> ${d.city_airports.length > 1 ? `(${esc(d.dest_airport)})` : ""}
      <div class="t-band" style="color:${tierColor(d.tier)}">${BANDS[d.tier].emoji} ${d.savings_pct}% below usual</div>
      <div>₹${fmtN(d.effective_inr)} pp · ${d.direct ? "Direct" : "1 stop"} · ${esc(d.airlines[0] || "")}</div>
      <div>${fmtDay(d.out_date)} → ${fmtDay(d.ret_date)} · ${d.nights}N</div>${extra}`;
  }
  const r = (DATA.best_prices || []).find((x) => x.dest_key === key);
  if (!r) return "";
  return `<b>${r.flag} ${esc(r.city)}</b>
    <div>Best today: ₹${fmtN(r.best_inr)} pp ${r.gap_pct < 0 ? `(${r.gap_pct}% vs usual)` : "(above usual)"}</div>
    <div class="muted">No qualifying deal today</div>`;
}
let _dealCountCache = null;
function dealCountCached() {
  if (!_dealCountCache) {
    _dealCountCache = {};
    for (const d of filteredDeals()) _dealCountCache[d.dest_key] = (_dealCountCache[d.dest_key] || 0) + 1;
  }
  return _dealCountCache;
}
function tierColor(t) {
  return { EPIC: "var(--epic)", GREAT: "var(--great)", GOOD: "var(--good)" }[t] || "inherit";
}
function positionTip(clientX, clientY, html) {
  const tip = byId("map-tip");
  const wrap = byId("map-wrap").getBoundingClientRect();
  tip.innerHTML = html;
  tip.hidden = false;
  let x = clientX - wrap.left + 14, y = clientY - wrap.top - 12;
  if (x + tip.offsetWidth > wrap.width - 8) x = clientX - wrap.left - tip.offsetWidth - 12;
  if (y + tip.offsetHeight > wrap.height - 6) y = wrap.height - tip.offsetHeight - 6;
  if (y < 4) y = 4;
  tip.style.left = x + "px";
  tip.style.top = y + "px";
}
function bindMapEvents() {
  const layer = byId("map-layer");
  const tip = byId("map-tip");
  layer.addEventListener("pointermove", (e) => {
    const t = e.target.closest(".hit, .dot-muted");
    if (t) positionTip(e.clientX, e.clientY, mapTipHTML(t));
    else tip.hidden = true;
  });
  layer.addEventListener("pointerleave", () => { tip.hidden = true; });
  layer.addEventListener("click", (e) => {
    const t = e.target.closest(".hit");
    if (t) jumpToDeal(t.dataset.deal);
  });
}

/* ---------------- cards ---------------- */
function mchip(text, cls) { return `<span class="mchip ${cls || ""}">${text}</span>`; }

function stopsLabel(d) {
  const lay = d.layovers && d.layovers[0];
  const base = `1 stop${d.stops_out + d.stops_ret > 2 ? ` (${d.stops_out}+${d.stops_ret})` : ""}`;
  return lay ? `${base} · ${esc(lay.airport)} ${lay.hours}h${lay.overnight ? " ⏎" : ""}` : base;
}

function cardHTML(d, withId) {
  const band = BANDS[d.tier] || BANDS.GOOD;
  const apt = (d.city_airports || []).length > 1 ? ` (${esc(d.dest_airport)})` : "";
  const idAttr = withId && !idAssigned.has(d.id) ? `id="deal-${esc(d.id)}"` : "";
  if (idAttr) idAssigned.add(d.id);
  return `
  <article class="card t-${d.tier}" ${idAttr} data-dest="${esc(d.dest_key)}">
    ${d.is_new ? '<span class="new">NEW</span>' : ""}
    <div class="card-top">
      <div class="dest">
        <span class="flag">${d.flag}</span>
        <div>
          <div class="city">${esc(d.city)}<span class="apt">${apt}</span></div>
          <div class="country">${esc(d.country)} · ${REGION_LABELS[d.region] || ""}</div>
        </div>
      </div>
      <span class="badge ${d.tier}">${band.emoji} ${d.savings_pct}% below usual</span>
    </div>
    <div class="prices">
      <div class="p-main">₹${fmtN(d.effective_inr)}<span class="pp">/person</span></div>
      <div class="p-two">₹${fmtN(d.for_two_inr)} for two</div>
      <div class="p-usual" title="${esc(usualTitle(d))}">usual ₹${fmtN(d.usual_inr)}</div>
    </div>
    ${d.origin.code !== "DEL" ? `<div class="ground-note">🚆 from ${esc(d.origin.city)}: ₹${fmtN(d.fare_inr)} fare + ₹${fmtN(d.ground_cost_inr)} ground transfer = ₹${fmtN(d.effective_inr)} effective${d.origin.ground_note ? ` · ${esc(d.origin.ground_note)}` : ""}</div>` : ""}
    <div class="meta">
      ${mchip(`${fmtDay(d.out_date)} → ${fmtDay(d.ret_date)}`)}
      ${mchip(`${d.nights} nights`)}
      ${d.direct ? mchip("Direct ✈️", "c-direct") : mchip(stopsLabel(d))}
      ${mchip(esc(d.airlines.join(", ")))}
      ${mchip("🧳 " + esc(d.baggage.note))}
    </div>
    <div class="visa-line vs-${esc(d.visa.status)}">
      <span>🛂 ${esc(d.visa.label)}</span>
      ${d.visa.note ? `<span class="muted" title="${esc(d.visa.note)}">${esc(d.visa.note.slice(0, 90))}${d.visa.note.length > 90 ? "…" : ""}</span>` : ""}
      ${d.visa.check ? `<a href="${esc(d.visa.check)}" target="_blank" rel="noopener">check ↗</a>` : ""}
    </div>
    <div class="actions">
      <button class="btn small js-details">Details</button>
      ${settings.quickPhone ? `<a class="btn small" href="${esc(quickWaHref(d))}" target="_blank" rel="noopener">⚡ Send to ${esc(settings.quickName || "her")}</a>` : ""}
      <a class="btn small wa" href="${esc(waHref(d))}" target="_blank" rel="noopener">WhatsApp</a>
      <button class="btn small js-copy">Copy</button>
    </div>
    <div class="details"></div>
  </article>`;
}

function legHTML(d, segs, label, dateIso, durH) {
  let rows = "";
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i];
    rows += `<tr>
      <td class="fl">${esc(s.carrier_name)}<br><span class="tm">${esc(s.number)}</span></td>
      <td class="tm">${esc(s.from)} ${esc((s.dep || "").slice(11))}<br>↓ ${Math.round(s.duration_h * 60 / 6) / 10}h</td>
      <td class="tm">${esc(s.to)} ${esc((s.arr || "").slice(11))}</td>
      <td class="ac">${esc(s.aircraft || "")}</td>
    </tr>`;
    if (i + 1 < segs.length) {
      const lay = d.layovers && d.layovers.filter((l) => l.overnight !== undefined);
      const l = (d.layovers || [])[i];
      rows += `<tr><td colspan="4" class="layover-line">⏱ layover ${esc(segs[i].to)} — ${l ? l.hours + "h" + (l.overnight ? " (overnight)" : "") : ""}</td></tr>`;
    }
  }
  return `<div class="leg">
    <div class="leg-h">${label} · ${fmtDay(dateIso)} · ${durH}h door-to-door</div>
    <table class="segs">${rows}</table>
  </div>`;
}

function detailsHTML(d) {
  const hasSegs = d.segments && d.segments.out && d.segments.out.length;
  const scoreBits = [`savings ${d.savings_pct}%`];
  if (VISA_EASY.has(d.visa.status)) scoreBits.push("visa-easy");
  if (d.is_london) scoreBits.push("London watch");
  if (d.direct) scoreBits.push("direct");
  const airlineBtn = d.links.airline
    ? `<a class="btn primary" href="${esc(d.links.airline)}" target="_blank" rel="noopener">🎟️ Book direct on ${esc(d.airline_site_label)} ↗</a>`
    : `<a class="btn primary" href="${esc(d.links.google)}" target="_blank" rel="noopener">Check on Google Flights ↗</a>`;
  const googleBtn = d.links.airline
    ? `<a class="btn ghost" href="${esc(d.links.google)}" target="_blank" rel="noopener">Verify live price on Google Flights ↗</a>` : "";
  const trend = d.lowest_seen_inr
    ? `<div class="trend">📉 Lowest seen in last 30 days: ₹${fmtN(d.lowest_seen_inr)}${d.effective_inr <= d.lowest_seen_inr ? " — this is the low! 🔥" : ""}</div>` : "";
  const notes = (d.notes || []).length
    ? `<ul class="notes">${d.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : "";
  return `
    ${hasSegs
      ? legHTML(d, d.segments.out, " outbound", d.out_date, d.duration_out_h) +
        legHTML(d, d.segments.ret, " return", d.ret_date, d.duration_ret_h)
      : `<div class="leg">
          <div class="leg-h">${fmtDay(d.out_date)} → ${fmtDay(d.ret_date)} · ${d.nights} nights${d.duration_out_h ? ` · ~${Math.round(d.duration_out_h)}h out, ~${Math.round(d.duration_ret_h || d.duration_out_h)}h back` : ""}</div>
          <div class="trend">Flight numbers, exact times &amp; baggage: check on Google Flights or the airline site before booking ↗</div>
        </div>`}
    <div class="math">
      <b>₹${fmtN(d.fare_inr)}</b> fare${d.ground_cost_inr ? ` + <b>₹${fmtN(d.ground_cost_inr)}</b> ground` : ""} = <b>₹${fmtN(d.effective_inr)}</b> per person
      · usual ₹${fmtN(d.usual_inr)} → <b>you save ₹${fmtN(d.usual_inr - d.effective_inr)} (${d.savings_pct}%)</b><br>
      <span class="muted">Rank score ${d.score} (${scoreBits.join(" + ")}) · ${d.usual_source === "history" ? "usual = 30-day scanned median" : "usual = curated typical price"}</span>
    </div>
    ${notes}
    <div class="deal-links">${airlineBtn}${googleBtn}</div>
    ${trend}
    ${d.seats_left != null ? `<div class="trend">💺 ${d.seats_left} bookable seats left at this fare</div>` : ""}`;
}

function shareText(d) {
  const band = BANDS[d.tier] || BANDS.GOOD;
  const lines = [
    `✈️ *${d.city} — ${d.savings_pct}% below usual* ${band.emoji}`,
    `DEL → ${d.city}${(d.city_airports || []).length > 1 ? ` (${d.dest_airport})` : ""} · ${d.direct ? "Direct" : "1 stop"} · ${d.airlines.join(", ")}`,
    `🗓️ ${fmtDay(d.out_date)} → ${fmtDay(d.ret_date)} (${d.nights} nights)`,
    `💰 ₹${fmtN(d.effective_inr)} per person round-trip (usual ~₹${fmtN(d.usual_inr)})`,
    `🛂 ${d.visa.label}`,
  ];
  if (d.airline_site_label) lines.push(`🎟️ Book direct: ${d.airline_site_label}`);
  lines.push(`🔗 ${siteUrl()}#deal-${d.id}`);
  return lines.join("\n");
}
function waHref(d) { return "https://wa.me/?text=" + encodeURIComponent(shareText(d)); }
function quickWaHref(d) {
  const digits = String(settings.quickPhone || "").replace(/[^\d]/g, "");
  return `https://wa.me/${digits}?text=` + encodeURIComponent(shareText(d));
}

function jumpToDeal(destKey) {
  const el = document.querySelector(`.card[data-dest="${CSS.escape(destKey)}"]`);
  if (!el) return;
  openDetails(el);
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  el.classList.add("flash");
  setTimeout(() => el.classList.remove("flash"), 2200);
}
function openDetails(card) {
  if (!card.classList.contains("open")) {
    const box = card.querySelector(".details");
    if (!box.dataset.filled) {
      const d = findDeal(card);
      if (d) box.innerHTML = detailsHTML(d);
      box.dataset.filled = "1";
    }
    card.classList.add("open");
  }
}
function findDeal(card) {
  const id = card.id.replace("deal-", "");
  const dest = card.dataset.dest;
  return (DATA.deals || []).find((x) => x.id === id) ||
    filteredDeals().find((x) => x.dest_key === dest) ||
    (DATA.deals || []).find((x) => x.dest_key === dest);
}

/* ---------------- sections ---------------- */
function setSection(secId, list, fallbackHTML) {
  const sec = byId(secId);
  const count = sec.querySelector(".sec-count");
  const cards = sec.querySelector(".cards");
  const empty = sec.querySelector(".sec-empty");
  count.textContent = list.length ? `${list.length}` : "";
  if (list.length) {
    cards.innerHTML = list.map((d) => cardHTML(d, true)).join("");
    empty.textContent = "";
  } else {
    cards.innerHTML = "";
    empty.innerHTML = fallbackHTML || "No deals in this view today — check the filters above or the full table below.";
  }
}

function renderSections() {
  idAssigned.clear();
  _dealCountCache = null;
  const deals = filteredDeals();
  // visa-easy is an international-only view
  byId("sec-visa").hidden = state.scope === "domestic";

  setSection("sec-top", deals.slice(0, 10));

  setSection("sec-visa", deals.filter((d) => VISA_EASY.has(d.visa.status)));

  const nearby = deals.filter((d) => d.origin.code !== "DEL");
  const anyNearby = (DATA.deals || []).some((d) => d.origin.code !== "DEL");
  byId("sec-nearby").hidden = !anyNearby;
  byId("chip-nearby").style.display = anyNearby ? "" : "none";
  if (anyNearby) setSection("sec-nearby", nearby);
}

/* ---------------- KPIs ---------------- */
function kpi(label, value, sub) {
  return `<div class="kpi"><div class="k-label">${label}</div><div class="k-value">${value}</div><div class="k-sub">${sub}</div></div>`;
}
function renderKpis() {
  const deals = filteredDeals();
  const rows = (DATA.best_prices || []).filter(rowMatches);
  const isDomestic = state.scope === "domestic";
  const counts = { EPIC: 0, GREAT: 0, GOOD: 0 };
  for (const d of deals) counts[d.tier]++;
  const top = deals[0];
  const visaEasy = deals.filter((d) => VISA_EASY.has(d.visa.status)).length;
  const parts = [
    kpi(isDomestic ? "🇮🇳 Domestic deals" : "🔥 Deals today",
        `${deals.length}`,
        `${counts.EPIC} epic · ${counts.GREAT} great · ${counts.GOOD} good`),
    kpi("🗺️ Sectors scanned", `${rows.length}`,
        `${DATA.scan?.searches || 0} searches · ${DATA.scan?.offers || 0} fares`),
  ];
  if (top) parts.push(kpi("🏆 Biggest discount", `${top.savings_pct}% off`,
      `${top.flag} ${esc(top.city)} — ₹${fmtN(top.effective_inr)} pp`));
  if (isDomestic) {
    const cheapest = [...deals].sort((a, b) => a.effective_inr - b.effective_inr)[0];
    if (cheapest) parts.push(kpi("💰 Cheapest domestic", `₹${fmtN(cheapest.effective_inr)}`,
        `${cheapest.flag} ${esc(cheapest.city)} · ${cheapest.nights} nights`));
  } else {
    parts.push(kpi("🛂 Visa-easy deals", `${visaEasy}`, "visa-free · on-arrival · eTA"));
  }
  byId("kpis").innerHTML = parts.join("");
}

/* ---------------- table ---------------- */
function renderTable() {
  const rows = (DATA.best_prices || []).filter(rowMatches);
  const dealByDest = bestDealByDest(DATA.deals || []);
  byId("sec-table").querySelector(".sec-count").textContent = `${rows.length}`;
  byId("deals-table").querySelector("tbody").innerHTML = rows.map((r) => {
    const deal = dealByDest.get(r.dest_key);
    const gapCls = r.gap_pct <= -15 ? "g-neg" : r.gap_pct < 0 ? "g-neg" : r.gap_pct > 15 ? "g-bad" : "g-pos";
    const view = deal
      ? `<button class="btn tiny js-open-deal" data-key="${esc(r.dest_key)}">open deal ↓</button>`
      : `<a class="btn tiny" target="_blank" rel="noopener" href="${esc(googleFlights(r.best_origin || "DEL", r.iata, r.best_out_date, r.best_ret_date))}">flights ↗</a>`;
    return `<tr>
      <td><span class="flag">${r.flag}</span> <span class="t-city">${esc(r.city)}</span>
        ${deal ? `<span class="mini-badge ${deal.tier}">${BANDS[deal.tier].emoji} ${deal.tier}</span>` : ""}
        <div class="t-region">${REGION_LABELS[r.region] || ""}</div></td>
      <td class="col-best">₹${fmtN(r.best_inr)}${r.best_origin && r.best_origin !== "DEL" ? `<div class="t-region">from ${esc(r.best_origin)}</div>` : ""}</td>
      <td class="col-direct">${r.best_direct_inr ? "₹" + fmtN(r.best_direct_inr) : "—"}</td>
      <td class="col-gap ${gapCls}">${r.gap_pct > 0 ? "+" : ""}${r.gap_pct}%</td>
      <td class="col-visa"><span class="vshort vs-${esc(r.visa.status)}">${esc(r.visa.label)}</span></td>
      <td class="col-low">₹${fmtN(r.lowest_seen_inr)}</td>
      <td class="col-view">${view}</td>
    </tr>`;
  }).join("");
}

/* ---------------- airline coverage ---------------- */
const AIRLINES_RARELY = [
  "Small regional Indian carriers (FlyBig, TruJet, IndiaOne Air) — they rarely sell through agency/metasearch channels. Alliance Air (9I) does appear.",
  "Charter and leisure-only carriers on niche routes.",
  "Any airline + date combination that no traveller or agency searched in the last ~48 hours — the market cache simply expires.",
];
function renderCoverage() {
  const sec = byId("sec-coverage");
  if (!sec) return;
  const list = (DATA.airlines_scanned || []).filter((a) => a.code);
  const total = DATA.scan?.offers || 0;
  sec.querySelector(".cov-scanned").innerHTML = list.length
    ? list.map((a) =>
        `<span class="airline-chip" title="${a.offers} fare${a.offers === 1 ? "" : "s"} seen in today's scan">${esc(a.name)}<i>${a.offers}</i></span>`
      ).join("")
    : "The airline list appears after the next scan (~06:00 IST).";
  sec.querySelector(".cov-count").textContent = list.length
    ? `${list.length} airlines · ${fmtN(total)} fares` : "";
  sec.querySelector(".cov-rare").innerHTML =
    AIRLINES_RARELY.map((r) => `<li>${esc(r)}</li>`).join("");
}

/* ---------------- header / banners / footer ---------------- */
function renderHeader() {
  const badge = byId("mode-badge");
  badge.className = "pill " + (DATA.is_live ? "live" : "demo");
  badge.textContent = DATA.is_live ? "● Live data" : "◐ Demo data";
  byId("updated").textContent = `updated ${DATA.generated_ist} · next scan ${DATA.next_scan_ist}`;
  byId("tagline").textContent = DATA.site?.tagline || "Daily air-travel deals from New Delhi (DEL)";
}
function renderBanners() {
  const b = byId("banner");
  const parts = [];
  if (!DATA.is_live) {
    parts.push(`<div class="banner b-demo">📊 <b>Demo data</b> — realistic sample fares so everything works end-to-end.
      One-time 10-minute setup switches to live airline prices.
      <button class="btn tiny js-golive">Go live →</button></div>`);
  }
  if (DATA.partial) {
    parts.push(`<div class="banner b-partial">⚠️ Today's scan stopped early (API budget/quota reached) — results may be incomplete.</div>`);
  }
  const age = ageHours(DATA.generated_at);
  if (age > 30) {
    parts.push(`<div class="banner b-stale">⏰ Last scan was ~${Math.round(age)}h ago — the daily job may have failed. Check the <b>Actions</b> tab in the GitHub repo.</div>`);
  }
  b.innerHTML = parts.join("");
}
function renderFooter() {
  byId("footer").innerHTML = `
    <p><b>How deals are classified:</b> 🔥 EPIC = 35%+ below usual · ⚡ GREAT = 25–34% · ✅ GOOD = 15–24%.
    "Usual" = median of scanned published fares over the last 30 days (sale days excluded), seeded from Google-Flights-typical prices.
    Every deal links to <a href="https://www.google.com/travel/flights" target="_blank" rel="noopener">Google Flights</a> to verify live.</p>
    <p><b>Booking policy:</b> fares shown are airline <i>published</i> fares — what airlines sell on their own sites. Booking buttons link to the airline's official website only; aggregator-only fares are excluded by design.
    Some carriers (British Airways, American, Delta, most low-cost carriers) are not in the fare feed — London direct is still covered via Air India &amp; Virgin Atlantic.</p>
    <p><b>Visa notes:</b> status as of late 2026 per the <a href="https://www.mea.gov.in/VFFIN.htm" target="_blank" rel="noopener">MEA visa-facility list</a> — rules change, always verify via the "check" links. Prices move fast; confirm on the airline site before booking.</p>
    <p class="muted">DEAL — DEL with an A ❤️ · scans daily ~06:00 IST · data: Travelpayouts (Aviasales) market fares, ₹ at daily FX · map: Natural Earth (public domain) · built for Ashish &amp; family</p>`;
}

/* ---------------- modals ---------------- */
function openModal(html) {
  byId("modal-root").innerHTML = `<div class="modal">${html}</div>`;
}
function closeModal() { byId("modal-root").innerHTML = ""; }

function aboutModal() {
  openModal(`
    <h3>❓ How DEAL works</h3>
    <p class="muted"><b>The name:</b> DEL is Delhi's airport code — slide an <b style="color:var(--great)">A</b> between the E and the L, and DEL becomes <b>DEAL</b>. That's the whole idea.</p>
    <h4>What counts as a deal</h4>
    <p>Every fare scanned is compared against the sector's <b>usual price</b> — the median of fares observed over the last 30 days of scans (sale days excluded), seeded initially from Google-Flights-typical prices. Deals are then classified purely by discount:
    🔥 <b>EPIC</b> ≥35% below usual · ⚡ <b>GREAT</b> 25–34% · ✅ <b>GOOD</b> 15–24%.</p>
    <h4>Airline-direct only</h4>
    <p>The radar uses real <b>market fares</b> from the Aviasales metasearch cache — most airlines, including low-cost carriers. Booking buttons go to the airline's official site only, with a Google Flights link to verify the live price first.</p>
    <h4>Your preferences, baked in</h4>
    <ul>
      <li>⚡ <b>Direct flights first</b> — one-stops only when clearly cheaper.</li>
      <li>🇬🇧 <b>London</b> — checked daily with a dedicated fare call; it sits among the international deals.</li>
      <li>🛂 <b>Visa-easy boost</b> — visa-free / visa-on-arrival / eTA destinations rank higher.</li>
      <li>🚆 <b>Nearby airports</b> (optional) — ground transfer cost for two is added to the ticket price before judging a deal.</li>
    </ul>
    <h4>Coverage &amp; honesty</h4>
    <p>Fares are cached market prices (up to ~48h old) — always verify before booking. The <b>Airline coverage</b> section at the bottom of the page lists exactly which airlines appeared in today's scan and which are rarely or never covered. Visa info is a snapshot (late 2026, MEA list) — always verify via the check links. The radar finds candidates; you verify before booking.</p>
    <div class="close-row"><button class="btn primary js-close">Got it</button></div>`);
}

function goliveModal() {
  openModal(`
    <h3>⚡ Go live in ~2 minutes (one-time)</h3>
    <ol>
      <li>Create a free account at <a href="https://www.travelpayouts.com" target="_blank" rel="noopener">travelpayouts.com</a> (Get Started → email + password → confirm email).</li>
      <li>In the dashboard open <b>Profile → API token</b> and copy the token (a 32-character key).</li>
      <li>In this project's GitHub repo: <b>Settings → Secrets and variables → Actions</b> → add a secret named
        <code>TRAVELPAYOUTS_TOKEN</code> with that value.</li>
      <li><b>Actions</b> tab → <b>Daily deal scan</b> → <b>Run workflow</b> (provider: auto). It then runs itself daily at ~06:00 IST.</li>
    </ol>
    <p class="muted">Data: Travelpayouts (Aviasales) market fares — real prices incl. low-cost carriers, converted to INR at the daily rate. Fares come from a search cache (up to ~48h old), so always verify on Google Flights / the airline site before booking.</p>
    <div class="close-row"><button class="btn primary js-close">Done</button></div>`);
}

function settingsModal() {
  openModal(`
    <h3>⚙️ Settings <span class="muted">(stored only in this browser)</span></h3>
    <label>Quick WhatsApp contact — name</label>
    <input type="text" id="set-name" placeholder="e.g. Asha" value="${esc(settings.quickName || "")}">
    <label>Quick WhatsApp contact — phone (with country code)</label>
    <input type="tel" id="set-phone" placeholder="e.g. +91 98XXX XXXXX" value="${esc(settings.quickPhone || "")}">
    <p class="muted">When set, every deal gets a one-tap "Send to …" button that opens WhatsApp with the deal summary pre-written.</p>
    <label>Theme</label>
    <div class="theme-row">
      <button class="chip ${themeIs("system") ? "on" : ""}" data-theme-pref="system">System</button>
      <button class="chip ${themeIs("light") ? "on" : ""}" data-theme-pref="light">Light</button>
      <button class="chip ${themeIs("dark") ? "on" : ""}" data-theme-pref="dark">Dark</button>
    </div>
    <div class="close-row">
      <button class="btn ghost js-close">Cancel</button>
      <button class="btn primary js-save-settings">Save</button>
    </div>`);
}
function themeIs(v) { return (settings.theme || "system") === v; }

/* ---------------- render-all / bind ---------------- */
function renderAll() {
  if (!DATA) return;
  renderHeader();
  renderBanners();
  renderKpis();
  renderMap();
  renderSections();
  renderTable();
  renderCoverage();
  renderFooter();
}

function renderMonthOptions() {
  const sel = byId("month-select");
  const months = new Set();
  for (const d of DATA.deals || []) months.add(d.out_date.slice(0, 7));
  for (const r of DATA.best_prices || []) if (r.best_out_date) months.add(r.best_out_date.slice(0, 7));
  const opts = [...months].sort().map((m) => `<option value="${m}">${fmtMonth(m)}</option>`).join("");
  sel.innerHTML = `<option value="">All months</option>` + opts;
  sel.value = state.month;
}

function bindUI() {
  const deb = (fn, ms = 180) => { let h; return (...a) => { clearTimeout(h); h = setTimeout(() => fn(...a), ms); }; };

  byId("search").addEventListener("input", deb((e) => {
    state.q = e.target.value.trim().toLowerCase();
    renderAll();
  }));

  const chipMap = [
    ["chip-epic", "epic"], ["chip-visa", "visa"],
    ["chip-direct", "direct"], ["chip-nearby", "nearby"],
  ];
  for (const [id, key] of chipMap) {
    byId(id).addEventListener("click", () => {
      state[key] = !state[key];
      byId(id).classList.toggle("on", state[key]);
      renderAll();
    });
  }

  $$("#scope-seg .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.scope = btn.dataset.scope;
      $$("#scope-seg .seg-btn").forEach((b) => b.classList.toggle("on", b === btn));
      renderAll();
    });
  });

  byId("month-select").addEventListener("change", (e) => {
    state.month = e.target.value;
    renderAll();
  });
  byId("sort-select").addEventListener("change", (e) => {
    state.sort = e.target.value;
    renderAll();
  });

  document.addEventListener("click", (e) => {
    const t = e.target;
    const close = t.closest(".js-close");
    if (close || t.id === "modal-root") { closeModal(); return; }
    if (t.closest(".js-about")) aboutModal();
    if (t.closest(".js-golive")) goliveModal();
    if (t.closest("#btn-settings")) settingsModal();
    if (t.closest("#btn-share-site")) {
      location.href = "https://wa.me/?text=" + encodeURIComponent(
        `✈️ Check *DEAL* — daily airline-direct flight deals from Delhi, classified by discount, on a world map (DEL + A = DEAL): ${siteUrl()}`);
    }
    const det = t.closest(".js-details");
    if (det) {
      const card = det.closest(".card");
      if (card.classList.contains("open")) card.classList.remove("open");
      else openDetails(card);
    }
    const cp = t.closest(".js-copy");
    if (cp) {
      const d = findDeal(cp.closest(".card"));
      if (d) navigator.clipboard.writeText(shareText(d))
        .then(() => toast("Deal summary copied ✓"))
        .catch(() => toast("Copy failed"));
    }
    const od = t.closest(".js-open-deal");
    if (od) jumpToDeal(od.dataset.key);
    if (t.closest(".js-save-settings")) {
      settings.quickName = byId("set-name").value.trim();
      settings.quickPhone = byId("set-phone").value.trim();
      saveSettings();
      closeModal();
      renderAll();
      toast("Settings saved ✓");
    }
    const tp = t.closest("[data-theme-pref]");
    if (tp) {
      settings.theme = tp.dataset.themePref;
      saveSettings();
      applyTheme();
      $$(".theme-row .chip").forEach((c) => c.classList.toggle("on", themeIs(c.dataset.themePref)));
    }
  });

  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });

  bindMapEvents();

  byId("btn-about").addEventListener("click", aboutModal);
}

function handleHash() {
  if (!location.hash) return;
  const el = document.getElementById(location.hash.slice(1));
  if (el && el.classList.contains("card")) {
    openDetails(el);
    setTimeout(() => {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.classList.add("flash");
      setTimeout(() => el.classList.remove("flash"), 2200);
    }, 150);
  }
}

/* ---------------- init ---------------- */
async function init() {
  applyTheme();
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (!settings.theme || settings.theme === "system") applyTheme();
  });
  try {
    DATA = await fetchJSON("deals.json", true);
  } catch (e) {
    byId("banner").innerHTML =
      `<div class="banner b-stale">⚠️ Couldn't load deal data (${esc(e.message)}). Refresh, or check back after the next daily scan (~06:00 IST).</div>`;
    return;
  }
  bindUI();
  renderMonthOptions();
  renderAll();
  handleHash();
  buildLand().then(() => renderMap());
}

document.addEventListener("DOMContentLoaded", init);

"use strict";

const $ = (s) => document.querySelector(s);
const el = (tag, cls, html) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  return e;
};
const esc = (s) => String(s).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

let TREE = [], TYPES = [];
let state = { strategy: null, kateg: null, subkateg: null };

async function init() {
  [TREE, TYPES] = await Promise.all([
    fetch("api/tree").then(r => r.json()),
    fetch("api/supplier_types").then(r => r.json()),
  ]);

  const ssel = $("#strategy");
  const supported = TYPES.filter(t => t.support !== "none");
  supported.forEach(t => ssel.append(new Option(`${t.short}  (n=${t.n})`, t.code)));
  state.strategy = supported[0].code;
  ssel.value = state.strategy;
  ssel.onchange = () => { state.strategy = ssel.value; load(); };

  const ksel = $("#kateg");
  TREE.forEach(c => ksel.append(new Option(c.kateg, c.kateg)));
  ksel.onchange = () => { state.kateg = ksel.value; fillSubs(); };

  $("#subkateg").onchange = () => { state.subkateg = $("#subkateg").value; load(); };

  state.kateg = TREE[0].kateg;
  ksel.value = state.kateg;
  fillSubs();
}

function fillSubs() {
  const cat = TREE.find(c => c.kateg === state.kateg);
  const ssel = $("#subkateg");
  ssel.innerHTML = "";
  cat.subs.forEach(s => ssel.append(new Option(`${s.subkateg}  (n=${s.n_total})`, s.subkateg)));
  state.subkateg = cat.subs[0].subkateg;
  ssel.value = state.subkateg;
  load();
}

async function load() {
  const box = $("#result");
  box.innerHTML = `<div class="placeholder">Počítam…</div>`;
  const q = new URLSearchParams(state);
  const d = await (await fetch("api/supplier?" + q.toString())).json();
  render(d);
}

function render(d) {
  const box = $("#result");
  box.innerHTML = "";

  if (!d.supported) {
    box.append(el("div", "warn",
      `Pre tento typ aukcie nie sú k dispozícii bidy v čase, takže „ako ďaleko zájsť"
       sa z dát modelovať nedá. ${esc(d.message || "")}`));
    return;
  }

  // headline card
  const card = el("div", "reco green");
  card.innerHTML = `
    <div class="head">🏷️ ${d.one_shot ? "Jednorazová aukcia" : "Ako ďaleko zájsť"}</div>
    <div class="strat">${esc(d.label)}</div>
    <div class="why">${d.headline}</div>`;
  box.append(card);
  box.append(el("div", "expect", d.advice));

  if (d.confidence === "low" || d.grain !== "subkateg")
    box.append(el("div", "warn", grainNote(d)));

  // curve + meters
  const grid = el("div", "grid2");
  grid.append(d.one_shot ? oneShotPanel() : curvePanel(d));
  grid.append(metersPanel(d));
  box.append(grid);

  box.append(statsPanel(d));
}

function grainNote(d) {
  const lvl = { high: "vysoká", medium: "stredná", low: "nízka" }[d.confidence] || d.confidence;
  const where = { subkateg: "tejto podkategórie", kateg: "celej kategórie (podkategória mala málo dát)",
                  strategy: "tohto typu aukcie celkovo (kategória mala málo dát)" }[d.grain];
  return `Spoľahlivosť: ${lvl}. Štatistiky sú z ${where}, založené na ${d.n_auctions} aukciách.`;
}

// ---------------------------------------------------------------- one-shot note
function oneShotPanel() {
  const p = el("div", "panel");
  p.append(el("h3", null, "Priebeh ceny"));
  p.append(el("p", null,
    "Pri obálkovej aukcii niet priebehu – je to <strong>jeden pokus</strong>. "
    + "Ponuka sa podáva naraz a po uzávierke sa už nedá upraviť. Preto je dôležité "
    + "poslať rovno svoju najlepšiu cenu."));
  p.append(el("p", "small",
    "Čísla vpravo vychádzajú z víťazných ponúk v porovnateľných obálkových aukciách."));
  return p;
}

// ---------------------------------------------------------------- drop curve (SVG)
function curvePanel(d) {
  const p = el("div", "panel");
  p.append(el("h3", null, "Očakávaný priebeh ceny počas aukcie"));
  if (!d.curve) { p.append(el("p", "small", "Nedostatok dát na krivku.")); return p; }

  const pts = d.curve;                 // 11 points, entry = 100
  const ymin = Math.min(...pts, 100) - 1;
  const W = 100, H = 56, pad = 2;
  const x = (i) => pad + i / 10 * (W - 2 * pad);
  const y = (v) => pad + (1 - (v - ymin) / (100 - ymin)) * (H - 2 * pad);
  const line = pts.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const area = `${pad},${(H - pad).toFixed(1)} ${line} ${(W - pad).toFixed(1)},${(H - pad).toFixed(1)}`;

  p.append(el("div", null, `
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" class="curve">
      <polygon points="${area}" fill="#0c5c4c1f" />
      <polyline points="${line}" fill="none" stroke="#0c5c4c" stroke-width="1.4" />
      <circle cx="${x(0)}" cy="${y(pts[0]).toFixed(1)}" r="1.4" fill="#0c5c4c"/>
      <circle cx="${x(10)}" cy="${y(pts[10]).toFixed(1)}" r="1.8" fill="#1f7a46"/>
    </svg>`));
  const ax = el("div", "hist-axis");
  ax.append(el("span", null, "začiatok (100)"));
  ax.append(el("span", null, "priebeh aukcie →"));
  ax.append(el("span", null, `koniec (${pts[10].toFixed(0)})`));
  p.append(ax);
  p.append(el("p", "small",
    `Priemerná trajektória ceny aktívneho dodávateľa (vstupná cena = 100). `
    + `Cena typicky klesne na ~${pts[10].toFixed(0)} % vstupu.`));
  return p;
}

// ---------------------------------------------------------------- meters
function metersPanel(d) {
  const p = el("div", "panel");
  p.append(el("h3", null, "Kľúčové čísla"));
  if (d.winner_level_pct !== null && d.winner_level_pct !== undefined) {
    const below = (100 - d.winner_level_pct);
    p.append(bigStat(`~${below.toFixed(0)} %`, "víťazná ponuka pod typickou otváracou cenou"));
  }
  if (d.drop_median !== null && !d.one_shot) {
    const rng = (d.drop_q25 !== null && d.drop_q75 !== null)
      ? ` (zvyčajne ${d.drop_q25.toFixed(0)}–${d.drop_q75.toFixed(0)} %)` : "";
    p.append(bigStat(`~${d.drop_median.toFixed(0)} %`, "o toľko znížia aktívni dodávatelia ponuku" + rng));
  }
  if (d.auction_minutes_median !== null && !d.one_shot) {
    const h = d.auction_minutes_median / 60;
    const txt = h >= 2 ? `~${h.toFixed(0)} h` : `~${d.auction_minutes_median.toFixed(0)} min`;
    p.append(bigStat(txt, "typické trvanie aukcie"));
  }
  if (d.bids_per_participant_median !== null)
    p.append(bigStat(d.bids_per_participant_median.toFixed(1), "počet ponúk na dodávateľa (medián)"));
  return p;
}

function bigStat(val, cap) {
  const m = el("div", "meter");
  m.append(el("div", "big", val));
  m.append(el("div", "cap", cap));
  return m;
}

// ---------------------------------------------------------------- raw stats table
function statsPanel(d) {
  const p = el("div", "panel");
  p.append(el("h3", null, "Detail"));
  const rows = [
    ["Počet porovnateľných aukcií", d.n_auctions],
    ["Počet položiek", d.n_items],
    ["Medián poklesu ponuky (aktívni)", d.drop_median !== null ? d.drop_median.toFixed(1) + " %" : "–"],
    ["Pokles víťaza (medián)", d.winner_drop_median !== null ? d.winner_drop_median.toFixed(1) + " %" : "–"],
    ["Víťazná úroveň vs otváracia cena", d.winner_level_pct !== null ? d.winner_level_pct.toFixed(0) + " %" : "–"],
    ["Podiel aktívnych dodávateľov", d.pct_active !== null ? d.pct_active.toFixed(0) + " %" : "–"],
  ];
  const t = el("table");
  t.innerHTML = "<tbody>" + rows.map(r =>
    `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td></tr>`).join("") + "</tbody>";
  p.append(t);
  return p;
}

init();

"use strict";

const $ = (s) => document.querySelector(s);
const el = (tag, cls, html) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html;
  return e;
};
const esc = (s) => String(s).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const pct = (v) => (v === null || v === undefined) ? "–" : `${v.toFixed(1)} %`;

let TREE = [];
let state = { kateg: null, subkateg: null, vol: "ALL", country: "ALL" };

// ---------------------------------------------------------------- init
async function init() {
  const [tree, countries] = await Promise.all([
    fetch("api/tree").then(r => r.json()),
    fetch("api/countries").then(r => r.json()),
  ]);
  TREE = tree;
  const ksel = $("#kateg");
  TREE.forEach(c => ksel.append(new Option(c.kateg, c.kateg)));
  ksel.onchange = () => { state.kateg = ksel.value; fillSubs(); };

  $("#subkateg").onchange = () => { state.subkateg = $("#subkateg").value; load(); };

  const csel = $("#country");
  csel.append(new Option("Všetky krajiny", "ALL"));
  countries.forEach(c => csel.append(new Option(`${c.label} (n=${c.n})`, c.code)));
  csel.onchange = () => { state.country = csel.value; load(); };

  document.querySelectorAll("#vol button").forEach(b => {
    b.onclick = () => {
      document.querySelectorAll("#vol button").forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      state.vol = b.dataset.v;
      load();
    };
  });

  state.kateg = TREE[0].kateg;
  ksel.value = state.kateg;
  fillSubs();
}

function fillSubs() {
  const cat = TREE.find(c => c.kateg === state.kateg);
  const ssel = $("#subkateg");
  ssel.innerHTML = "";
  cat.subs.forEach(s => {
    const tag = s.peer_ok ? "" : "  ⚠ málo dát";
    ssel.append(new Option(`${s.subkateg}  (n=${s.n_total})${tag}`, s.subkateg));
  });
  state.subkateg = cat.subs[0].subkateg;
  ssel.value = state.subkateg;
  load();
}

// ---------------------------------------------------------------- fetch + render
async function load() {
  const box = $("#result");
  box.innerHTML = `<div class="placeholder">Počítam odporúčanie…</div>`;
  const q = new URLSearchParams({ kateg: state.kateg, subkateg: state.subkateg,
                                  vol: state.vol, country: state.country });
  const [res, settings] = await Promise.all([
    fetch("api/recommend?" + q.toString()),
    fetch("api/settings?" + new URLSearchParams({ kateg: state.kateg })).then(r => r.json()),
  ]);
  if (!res.ok) {
    box.innerHTML = `<div class="warn">Pre túto kombináciu nemáme dáta` +
      (state.country !== "ALL" ? " (skús krajinu „Všetky“)." : ".") + `</div>`;
    return;
  }
  render(await res.json(), settings);
}

function render(d, settings) {
  const box = $("#result");
  box.innerHTML = "";
  const top = d.top;

  if (d.country && d.country !== "ALL")
    box.append(el("div", "warn",
      `Filtrované na krajinu – objem sa ignoruje, čísla sú z menšej vzorky.`));

  // recommendation card
  const card = el("div", `reco ${d.verdict.level}`);
  card.innerHTML = `
    <div class="head">${esc(d.verdict.head)}</div>
    <div class="strat">${top ? esc(top.label) : "—"}</div>
    <div class="why">${mdBold(d.recommendation)}</div>
    <div class="reason">${esc(d.verdict.reason)}</div>`;
  box.append(card);
  if (d.expectation) box.append(el("div", "expect", "➡️ " + mdBold(d.expectation)));

  if (!d.peer_ok)
    box.append(el("div", "warn",
      `⚠ Táto podkategória má len ${d.n_total} aukcií (&lt; 30) – odporúčanie ber ako orientačné.`));

  // ranked bar + meters
  const grid = el("div", "grid2");
  grid.append(rankedBarPanel(d));
  grid.append(metersPanel(d));
  box.append(grid);

  // histogram
  if (d.histogram) box.append(histPanel(d.histogram, top));

  // table
  box.append(tablePanel(d));

  // live-auction settings best practices
  box.append(settingsPanel(d, settings));
}

function settingsPanel(d, settings) {
  const p = el("div", "panel");
  p.append(el("h3", null, "Nastavenia živej aukcie (ERMMA)"));
  const isLive = d.top && d.top.strategy === "ERMMA";
  if (!isLive)
    p.append(el("div", "warn",
      "Odporúčaná stratégia nie je živá aukcia – pri obálkovej/zapečatenej aukcii "
      + "tieto nastavenia nehrajú rolu (nie je živé kolo). Nižšie je všeobecný "
      + "prehľad pre prípad, že by ste zvolili ERMMA."));
  if (!settings || !settings.items || !settings.items.length) {
    p.append(el("p", "small", "Nedostatok dát o nastaveniach.")); return p;
  }
  p.append(el("p", "small",
    `Čo používali najúspešnejšie ERMMA aukcie (top tretina podľa úspory, n=${settings.n_top}) `
    + `oproti zvyšku (n=${settings.n_rest})`
    + (settings.grain === "global" ? " – naprieč všetkými kategóriami." : " v tejto kategórii.")));

  settings.items.forEach(it => {
    const row = el("div", "set-row");
    const lift = it.lift;
    const tag = lift >= 5 ? `<span class="lift up">+${lift.toFixed(0)} b.</span>`
              : (lift <= -5 ? `<span class="lift down">${lift.toFixed(0)} b.</span>` : "");
    row.innerHTML = `
      <div class="set-name">${esc(it.label)} ${tag}
        <div class="set-hint">${esc(it.hint)}</div></div>
      <div class="set-bars">
        <div class="set-b"><span>top</span><div class="t"><div class="f win" style="width:${it.adopt_top}%"></div></div><b>${it.adopt_top.toFixed(0)}%</b></div>
        <div class="set-b"><span>zvyšok</span><div class="t"><div class="f" style="width:${it.adopt_rest}%"></div></div><b>${it.adopt_rest.toFixed(0)}%</b></div>
      </div>`;
    p.append(row);
  });
  p.append(el("p", "small",
    "„+ b." + "“ = o koľko percentuálnych bodov častejšie nastavenie použili najúspešnejšie aukcie."));
  return p;
}

function mdBold(s) { return esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>"); }

// ---------------------------------------------------------------- ranked bars
function rankedBarPanel(d) {
  const p = el("div", "panel");
  const savings = d.basis === "savings";
  p.append(el("h3", null, savings
    ? "Očakávaná úspora podľa stratégie (v tejto skupine)"
    : "Intenzita súťaže podľa stratégie (medián účastníkov)"));

  const items = savings ? d.ranked.filter(x => x.has_savings)
                        : d.ranked.filter(x => x.participants_median !== null);
  // display the real median for bar length; shrinkage only decided the order
  const vals = items.map(x => savings ? x.sav_median : x.participants_median);
  if (!vals.length) { p.append(el("p", "small", "Nedostatok dát na graf.")); return p; }

  const dmin = Math.min(0, ...vals), dmax = Math.max(0, ...vals);
  const span = (dmax - dmin) || 1;
  const zero = (0 - dmin) / span * 100;

  items.forEach((x, i) => {
    const v = vals[i];
    const row = el("div", "bar-row");
    row.append(el("div", "bar-lab", esc(x.short)));
    const track = el("div", "bar-track");
    if (savings && dmin < 0) track.append(Object.assign(el("div", "bar-zero"), { style: `left:${zero}%` }));
    const fill = el("div", "bar-fill" + (i === 0 && v >= 0 ? " win" : (v < 0 ? " neg" : "")));
    const w = Math.abs(v) / span * 100;
    if (v >= 0) { fill.style.marginLeft = zero + "%"; fill.style.width = w + "%"; }
    else { fill.style.marginLeft = (zero - w) + "%"; fill.style.width = w + "%"; }
    const label = savings ? `${v.toFixed(1)} %  (n=${x.n})` : `${v.toFixed(0)}  (n=${x.n})`;
    fill.append(el("span", "bar-val", w > 22 ? label : ""));
    track.append(fill);
    if (w <= 22) track.append(el("span", "bar-val out", label));
    row.append(track);
    p.append(row);
  });
  return p;
}

// ---------------------------------------------------------------- meters
function metersPanel(d) {
  const p = el("div", "panel");
  p.append(el("h3", null, "Čo očakávať"));
  const top = d.top;
  if (top && d.basis === "savings" && top.sav_median !== null) {
    p.append(meter("Očakávaná úspora", top.sav_median, "%",
      top.sav_q25, top.sav_q75));
  }
  if (top && top.participants_median !== null) {
    p.append(meter("Očakávaná konkurencia", top.participants_median, "",
      top.participants_q25, top.participants_q75, 0));
  }
  if (!p.querySelector(".meter")) p.append(el("p", "small", "Nedostatok dát."));
  return p;
}

function meter(cap, val, suffix, q25, q75, forceMin) {
  const m = el("div", "meter");
  m.append(el("div", "big", `${suffix === "%" ? val.toFixed(1) : val.toFixed(0)}${suffix ? " " + suffix : ""}`));
  m.append(el("div", "cap", cap));
  const lo = (forceMin !== undefined) ? forceMin : Math.min(0, q25 ?? val, val);
  const hi = Math.max(q75 ?? val, val) * (suffix === "%" ? 1.1 : 1.25) || 1;
  const span = (hi - lo) || 1;
  const track = el("div", "meter-track");
  if (q25 !== null && q75 !== null && q25 !== undefined && q75 !== undefined) {
    const band = el("div", "meter-band");
    band.style.left = (q25 - lo) / span * 100 + "%";
    band.style.width = Math.max(2, (q75 - q25) / span * 100) + "%";
    track.append(band);
  }
  const mark = el("div", "meter-mark");
  mark.style.left = (val - lo) / span * 100 + "%";
  track.append(mark);
  m.append(track);
  return m;
}

// ---------------------------------------------------------------- histogram
function histPanel(h, top) {
  const p = el("div", "panel");
  p.append(el("h3", null,
    `Rozdelenie výsledkov porovnateľných aukcií${top ? " – " + esc(top.short) : ""}`));
  const maxc = Math.max(...h.counts, 1);
  const hist = el("div", "hist");
  h.counts.forEach((c, i) => {
    const b = el("div", "hbar");
    b.style.height = (c / maxc * 100) + "%";
    b.title = `${h.edges[i].toFixed(0)}…${h.edges[i + 1].toFixed(0)} %: ${c}`;
    hist.append(b);
  });
  p.append(hist);
  const ax = el("div", "hist-axis");
  ax.append(el("span", null, h.edges[0].toFixed(0) + " %"));
  ax.append(el("span", null, `medián ${h.median.toFixed(1)} %`));
  ax.append(el("span", null, h.edges[h.edges.length - 1].toFixed(0) + " %"));
  p.append(ax);
  p.append(el("p", "small", `Založené na ${h.n} spoľahlivých aukciách. Červená 0 % = bez úspory.`));
  return p;
}

// ---------------------------------------------------------------- table
function tablePanel(d) {
  const p = el("div", "panel");
  p.append(el("h3", null, "Porovnanie stratégií v tejto skupine"));
  const t = el("table");
  t.innerHTML = `<thead><tr>
    <th>Stratégia</th><th>Aukcií</th><th>Spoľahl. úspor</th>
    <th>Medián úspory</th><th>Úprava</th><th>Účastníci</th><th>Spoľahlivosť</th>
  </tr></thead>`;
  const tb = el("tbody");
  d.ranked.forEach((x, i) => {
    const tr = el("tr", i === 0 ? "top" : "");
    tr.innerHTML = `
      <td>${esc(x.label)}</td>
      <td>${x.n}</td>
      <td>${x.n_usable}</td>
      <td>${x.has_savings ? pct(x.sav_median) : "–"}</td>
      <td>${x.has_savings && x.adj_savings !== null ? pct(x.adj_savings) : "–"}</td>
      <td>${x.participants_median !== null ? x.participants_median.toFixed(1) : "–"}</td>
      <td><span class="conf ${x.confidence}">${confLabel(x.confidence)}</span></td>`;
    tb.append(tr);
  });
  t.append(tb);
  p.append(t);
  if (d.too_few.length)
    p.append(el("p", "small",
      d.too_few.map(t => `${esc(t.short)}: len ${t.n} aukcií – málo na porovnanie`).join(" · ")));
  return p;
}

const confLabel = (c) => ({ high: "vysoká", medium: "stredná", low: "nízka" }[c] || c);

init();

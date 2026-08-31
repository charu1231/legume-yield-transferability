/* Plant Breeding Simulator - front-end logic */

"use strict";

const $ = (id) => document.getElementById(id);
const state = {
  cropId: null,
  traits: [],       // editable trait defs
  markers: [],      // editable marker defs
  envDefs: [],      // full env definitions (with multipliers)
  enabledEnvs: [],  // names of enabled environments
  founderMode: "auto",
  charts: {},
};

/* ------------------------------------------------------------------ */
/* init / crop loading                                                 */
/* ------------------------------------------------------------------ */

async function init() {
  try {
    const res = await fetch("/api/crops");
    const presets = await res.json();
    state.presets = presets;
    const sel = $("cropSelect");
    sel.innerHTML = Object.values(presets)
      .map((p) => `<option value="${p.id}">${p.name}</option>`)
      .join("");
    loadCrop();
  } catch (e) {
    setStatus("Failed to load crop presets: " + e.message, "err");
  }
}

function deep(o) { return JSON.parse(JSON.stringify(o)); }

function loadCrop() {
  const id = $("cropSelect").value;
  const preset = state.presets[id];
  if (!preset) return;
  state.cropId = id;
  state.traits = deep(preset.traits);
  state.markers = deep(preset.markers);
  state.envDefs = deep(preset.environments);
  state.enabledEnvs = preset.environments.map((e) => e.name);

  $("cropDesc").textContent = preset.description;
  $("cropNotes").textContent = preset.notes ? "💡 " + preset.notes : "";
  $("nFounders").value = 8;
  $("seed").value = 42;
  $("selfing").value = Math.round((preset.default_selfing || 0.3) * 100);
  $("mating").value = preset.default_mating || "random";
  $("generations").value = 8;

  renderEnvList();
  renderTraits();
  renderMarkers();
  fillSelectionEnv();
  updateSliderLabels();
  $("results").classList.add("hidden");
  setStatus("Ready — configure the programme and press Run");
}

/* ------------------------------------------------------------------ */
/* environments                                                        */
/* ------------------------------------------------------------------ */

function renderEnvList() {
  $("envList").innerHTML = state.envDefs.map((e) => {
    const on = state.enabledEnvs.includes(e.name);
    return `<div class="env-item">
      <input type="checkbox" class="env-chk" data-env="${e.name}" ${on ? "checked" : ""} onchange="toggleEnv('${e.name}')">
      <span class="env-swatch" style="background:${e.color}"></span>
      <div><span class="env-name">${e.name}</span><span class="env-desc">${e.description}</span></div>
      <label class="env-mult">×<input type="number" step="0.05" min="0.3" max="1.6" value="${e.multipliers["*"] ?? 1.0}"
        data-env="${e.name}" onchange="setEnvMult('${e.name}', this.value)"></label>
    </div>`;
  }).join("");
}

function toggleEnv(name) { /* re-render keeps checkbox state? we use onchange -> re-render loses focus */
  const on = state.enabledEnvs.includes(name);
  if (on) state.enabledEnvs = state.enabledEnvs.filter((n) => n !== name);
  else state.enabledEnvs.push(name);
  fillSelectionEnv();
}

function setEnvMult(name, v) {
  const e = state.envDefs.find((x) => x.name === name);
  if (e) e.multipliers["*"] = parseFloat(v) || 1.0;
}

function fillSelectionEnv() {
  const sel = $("selEnv");
  sel.innerHTML = [...state.enabledEnvs, "MET"]
    .map((n) => `<option value="${n}">${n === "MET" ? "MET — multi-environment trial" : n}</option>`)
    .join("");
  if (![...state.enabledEnvs, "MET"].includes(sel.value)) sel.value = "Ideal";
}

/* ------------------------------------------------------------------ */
/* traits                                                              */
/* ------------------------------------------------------------------ */

function renderTraits() {
  const tb = $("traitsTable").querySelector("tbody");
  tb.innerHTML = state.traits.map((t) => `
    <tr>
      <td><input type="checkbox" class="chk" data-trait="${t.name}" ${t.include === false ? "" : "checked"} onchange="toggleTrait('${t.name}')"></td>
      <td><b>${t.name}</b>${t.is_yield ? ' <span class="badge yield">Yield</span>' : ""}</td>
      <td>${t.units}</td>
      <td><input type="number" step="any" value="${t.intercept}" data-trait="${t.name}" data-f="intercept" onchange="setTrait('${t.name}','intercept',this.value)"></td>
      <td><input type="number" step="0.05" min="0.05" max="0.95" value="${t.heritability}" data-trait="${t.name}" data-f="heritability" onchange="setTrait('${t.name}','heritability',this.value)"></td>
      <td><input type="number" step="0.5" min="0" max="10" value="${t.weight}" data-trait="${t.name}" data-f="weight" onchange="setTrait('${t.name}','weight',this.value)"></td>
      <td>${t.is_yield ? "selection target" : "index trait"}</td>
    </tr>`).join("");
}

function toggleTrait(name) {
  const t = state.traits.find((x) => x.name === name);
  if (t) t.include = !(t.include === false);
  renderMarkers(); // effect columns change
}

function setTrait(name, field, v) {
  const t = state.traits.find((x) => x.name === name);
  if (t) t[field] = field === "intercept" || field === "weight" ? parseFloat(v) || 0 : Math.max(0.05, Math.min(0.95, parseFloat(v) || 0.5));
}

const activeTraits = () => state.traits.filter((t) => t.include !== false);
const yieldTrait = () => state.traits.find((t) => t.is_yield) || activeTraits().at(-1) || { name: "Yield" };

/* ------------------------------------------------------------------ */
/* markers                                                             */
/* ------------------------------------------------------------------ */

function renderMarkers() {
  const traits = activeTraits();
  const head = $("markersHead");
  head.innerHTML = `<th>Marker</th><th>Type</th><th>Pos (cM)</th><th>Alleles</th>` +
    `<th class="fx-head">Effects → ${traits.map((t) => `<span title="${t.units}">${shortName(t.name)}</span>`).join(" · ")}</th>` +
    `<th></th>`;

  const tb = $("markersTable").querySelector("tbody");
  tb.innerHTML = state.markers.map((m, i) => {
    const isSSR = m.type === "ssr";
    const cells = traits.map((t) => {
      if (isSSR && !t.is_yield) {
        return `<input type="number" step="any" value="0" disabled title="SSR effects apply to the Yield trait">`;
      }
      const alleles = isSSR ? m.alleles : ["0", "1"];
      const key = isSSR ? alleles[0] : "1";
      const v = m.effects?.[t.name]?.[key] ?? 0;
      return `<input type="number" step="any" value="${v}" data-marker="${m.name}" data-trait="${t.name}" data-ssr="${isSSR}" onchange="setMarkerEffect('${m.name}','${t.name}',this.value,${isSSR})">`;
    }).join("");
    const allelesCell = isSSR
      ? `<input type="text" value="${m.alleles.join(";")}" data-marker="${m.name}" style="width:120px" onchange="setMarkerAlleles('${m.name}',this.value)">`
      : `<span class="hint mini" style="white-space:nowrap">0 / 1</span>`;
    return `<tr>
      <td><b>${m.name}</b></td>
      <td><span class="badge ${isSSR ? "ssr" : "snp"}">${isSSR ? "SSR" : "SNP"}</span></td>
      <td><input type="number" step="0.1" value="${m.position}" data-marker="${m.name}" onchange="setMarkerPos('${m.name}',this.value)"></td>
      <td>${allelesCell}</td>
      <td style="white-space:nowrap">${cells}</td>
      <td><button class="btn btn-ghost" onclick="removeMarker('${m.name}')">✕</button></td>
    </tr>`;
  }).join("");
}

function shortName(n) {
  return n.length > 14 ? n.slice(0, 12) + "…" : n;
}

function addMarker(type) {
  const n = (type === "snp" ? "SNP" : "SSR") + (state.markers.filter((m) => m.type === type).length + 1);
  if (type === "snp") {
    state.markers.push({ name: n, type: "snp", position: 10 + Math.round(Math.random() * 80),
      alleles: ["0", "1"], effects: {} });
  } else {
    const y = yieldTrait().name;
    state.markers.push({ name: n, type: "ssr", position: 10 + Math.round(Math.random() * 80),
      alleles: ["120", "124"],
      effects: { [y]: { "120": 0.5, "124": 0 } } });
  }
  renderMarkers();
}

function removeMarker(name) {
  state.markers = state.markers.filter((m) => m.name !== name);
  renderMarkers();
}

function setMarkerEffect(marker, trait, v, isSSR) {
  const m = state.markers.find((x) => x.name === marker);
  if (!m) return;
  const val = parseFloat(v) || 0;
  if (isSSR) {
    m.effects = m.effects || {};
    m.effects[trait] = { [m.alleles[0]]: val, [m.alleles[1]]: 0 };
  } else {
    m.effects = m.effects || {};
    m.effects[trait] = { "1": val };
  }
}

function setMarkerPos(marker, v) {
  const m = state.markers.find((x) => x.name === marker);
  if (m) m.position = parseFloat(v) || 0;
}

function setMarkerAlleles(marker, v) {
  const m = state.markers.find((x) => x.name === marker);
  if (!m) return;
  const al = v.split(/[;\/|]/).map((s) => s.trim()).filter(Boolean);
  if (al.length >= 2) {
    m.alleles = [...new Set(al)].slice(0, 2);
    // keep effect keys aligned with alleles
    const y = yieldTrait().name;
    const old = m.effects?.[y] || {};
    m.effects = m.effects || {};
    m.effects[y] = { [m.alleles[0]]: old[m.alleles[0]] ?? (old[Object.keys(old)[0]] ?? 0), [m.alleles[1]]: 0 };
  }
  renderMarkers();
}

/* ------------------------------------------------------------------ */
/* founders + scheme                                                   */
/* ------------------------------------------------------------------ */

function setFounderMode(mode) {
  state.founderMode = mode;
  document.querySelectorAll(".seg-btn").forEach((b) =>
    b.classList.toggle("active", b.dataset.mode === mode));
  $("founderAuto").style.display = mode === "auto" ? "" : "none";
  $("founderCsv").style.display = mode === "csv" ? "" : "none";
}

function updateSliderLabels() {
  const g = parseInt($("generations").value);
  $("generationsOut").textContent = `F1 → F${g}`;
  $("gxeOut").textContent = $("gxe").value + "%";
  $("selfingOut").textContent = $("selfing").value + "%";
}

/* ------------------------------------------------------------------ */
/* run + results                                                       */
/* ------------------------------------------------------------------ */

function setStatus(msg, cls) {
  const s = $("runStatus");
  s.textContent = msg;
  s.className = "status" + (cls ? " " + cls : "");
}

async function runSimulation() {
  const btn = $("btnRun");
  btn.disabled = true;
  setStatus("Simulating…", "busy");
  try {
    const payload = buildPayload();
    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    renderResults(data);
    setStatus(`Done · seed ${data.seed}`, "");
    $("results").scrollIntoView({ behavior: "smooth" });
  } catch (e) {
    setStatus("Error: " + e.message, "err");
    console.error(e);
  } finally {
    btn.disabled = false;
  }
}

function buildPayload() {
  const traits = activeTraits().map((t) => ({
    name: t.name, units: t.units, intercept: t.intercept,
    heritability: t.heritability, weight: t.weight, is_yield: !!t.is_yield,
  }));
  const markers = state.markers.map((m) => {
    const effects = {};
    for (const t of traits) {
      const v = m.effects?.[t.name];
      if (v) effects[t.name] = v;
    }
    return { name: m.name, type: m.type, position: m.position, alleles: m.alleles, effects };
  });
  return {
    crop_id: state.cropId,
    traits,
    markers,
    environments: state.enabledEnvs,
    env_defs: state.envDefs,
    founders: { mode: state.founderMode, count: parseInt($("nFounders").value) || 8, csv: $("founderCsvText").value },
    scheme: {
      generations: parseInt($("generations").value),
      n_parents: parseInt($("nParents").value) || 10,
      n_families: parseInt($("nFamilies").value) || 10,
      n_offspring: parseInt($("nOffspring").value) || 20,
      selfing_rate: (parseInt($("selfing").value) || 0) / 100,
      mating_design: $("mating").value,
      selection_method: $("selMethod").value,
      selection_env: $("selEnv").value,
      gxe_intensity: (parseInt($("gxe").value) || 0) / 100,
      seed: parseInt($("seed").value) || 42,
    },
  };
}

/* ------------------------- rendering results ------------------------ */

function renderResults(d) {
  $("results").classList.remove("hidden");
  const G = d.generations_run;
  $("chartYieldTitle").textContent = `Yield gain across generations (F1 → F${G})`;
  const last = d.generation_summaries[d.generation_summaries.length - 1];
  const thr = d.champion.thrive;
  const imp = d.champion.improvement_vs_founder;

  $("statCards").innerHTML = `
    <div class="stat"><div class="k">Founder mean yield (ref env)</div>
      <div class="v blue">${d.founder.mean_yield_ideal.toFixed(1)}</div><div class="s">u · all-env mean ${d.founder.mean_yield_all_envs.toFixed(1)}</div></div>
    <div class="stat"><div class="k">Best yield — F${G}</div>
      <div class="v green">${last.best_yield.toFixed(1)}</div><div class="s">avg ${last.avg_yield.toFixed(1)} · pop ${last.pop_size}</div></div>
    <div class="stat"><div class="k">Genetic gain</div>
      <div class="v ${imp >= 0 ? "green" : "amber"}">${(imp * 100).toFixed(1)}%</div><div class="s">vs founder, all environments</div></div>
    <div class="stat"><div class="k">Thrive index (0–100)</div>
      <div class="v amber">${thr.score.toFixed(0)}</div><div class="s">mean ${thr.mean_yield.toFixed(1)} · stability ${(thr.stability * 100).toFixed(0)}% · resilience ${(thr.resilience * 100).toFixed(0)}%</div></div>
  `;

  renderYieldChart(d);
  renderFreqChart(d);
  renderEnvChart(d);
  renderThriveChart(d);
  renderGenTable(d);
  renderChampion(d);
  $("modelNote").innerHTML = `<p>${d.model_note}</p>
    <p>Simulated scheme: ${d.generation_summaries.length} generations (F1→F${G}) with
    ${d.n_markers} markers, selection ${d.generation_summaries[0].selection_method} under
    ${d.generation_summaries[0].selection_env}, G×E intensity ${Math.round(d.gxe_intensity * 100)}%.
    Thrivability = 50% mean yield across environments + 30% stability (1 − CV across environments)
    + 20% stress resilience (yield in the harshest environment ÷ yield in the ideal environment).</p>`;
  $("cropCred").textContent = `crop: ${d.crop_id} · seed: ${d.seed}`;
}

function chart(id) {
  const cv = document.getElementById(id);
  const old = Chart.getChart(cv);
  if (old) old.destroy();
  return cv;
}

function frozenColor(i) {
  const pal = ["#1b5e20", "#2980b9", "#e67e22", "#c0392b", "#8e44ad", "#16a085",
               "#d35400", "#7f8c8d", "#2c3e50", "#27ae60", "#f1c40f", "#3498db"];
  return pal[i % pal.length];
}

function renderYieldChart(d) {
  const labels = d.generation_summaries.map((g) => g.label);
  const avg = d.generation_summaries.map((g) => +g.avg_yield.toFixed(2));
  const best = d.generation_summaries.map((g) => +g.best_yield.toFixed(2));
  const baseline = d.founder.mean_yield_ideal;
  new Chart(chart("chartYield"), {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Best yield", data: best, borderColor: "#2e7d32", backgroundColor: "rgba(46,125,50,.15)", fill: true, tension: .3, pointRadius: 3 },
        { label: "Population mean yield", data: avg, borderColor: "#2980b9", backgroundColor: "transparent", tension: .3, pointRadius: 3, borderDash: [4, 3] },
        { label: "Founder baseline", data: labels.map(() => baseline), borderColor: "#e67e22", backgroundColor: "transparent", borderDash: [8, 5], pointRadius: 0 },
      ],
    },
    options: { responsive: true, plugins: { legend: { position: "bottom", labels: { boxWidth: 16, font: { size: 11 } } } },
      scales: { y: { title: { display: true, text: "Yield (q/ha)" } } } },
  });
}

function renderFreqChart(d) {
  const labels = d.generation_summaries.map((g) => g.label);
  const markers = Object.keys(d.marker_freq_history);
  const datasets = markers.map((m, i) => ({
    label: m,
    data: d.marker_freq_history[m].map((v) => +(v * 100).toFixed(1)),
    borderColor: frozenColor(i), backgroundColor: "transparent",
    tension: .3, pointRadius: 2, borderWidth: 1.5,
  }));
  new Chart(chart("chartFreq"), {
    type: "line",
    data: { labels, datasets },
    options: { responsive: true, plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 10 } } } },
      scales: { y: { min: 0, max: 100, title: { display: true, text: "Allele frequency (%)" } } } },
  });
}

function renderEnvChart(d) {
  const envs = d.environments;
  const champion = envs.map((e) => +d.champion.yield_by_env[e.name].toFixed(2));
  const founderLine = d.founder.mean_yield_all_envs;
  new Chart(chart("chartEnv"), {
    type: "bar",
    data: {
      labels: envs.map((e) => e.name),
      datasets: [
        { label: "Champion (F" + d.generations_run + ")", data: champion, backgroundColor: envs.map((e) => e.color + "cc"), borderRadius: 6 },
        { label: "Founder mean (all envs)", data: envs.map(() => +founderLine.toFixed(2)), backgroundColor: "#e67e2288", borderRadius: 6 },
      ],
    },
    options: { responsive: true, plugins: { legend: { position: "bottom" } },
      scales: { y: { title: { display: true, text: "Yield (q/ha)" } } } },
  });
}

function renderThriveChart(d) {
  const thr = d.champion.thrive;
  const envMean = d.founder.mean_yield_all_envs || 1;
  const meanScore = Math.min(100, (thr.mean_yield / (2 * envMean)) * 100);
  const stabScore = Math.max(0, Math.min(100, thr.stability * 125));
  const resScore = Math.max(0, Math.min(100, (thr.resilience / 1.2) * 100));
  new Chart(chart("chartThrive"), {
    type: "radar",
    data: {
      labels: ["Mean yield", "Stability", "Stress resilience"],
      datasets: [
        { label: "Champion", data: [+meanScore.toFixed(1), +stabScore.toFixed(1), +resScore.toFixed(1)],
          borderColor: "#2e7d32", backgroundColor: "rgba(46,125,50,.22)", pointBackgroundColor: "#2e7d32" },
        { label: "Founder", data: [50, 50, 50], borderColor: "#95a5a6", backgroundColor: "rgba(149,165,166,.15)", borderDash: [5, 4] },
      ],
    },
    options: { responsive: true, scales: { r: { min: 0, max: 100, ticks: { display: false } } },
      plugins: { legend: { position: "bottom" } } },
  });
}

function renderGenTable(d) {
  const tb = $("genTable").querySelector("tbody");
  tb.innerHTML = d.generation_summaries.map((g) => `
    <tr>
      <td><b>${g.label}</b></td>
      <td>${g.pop_size}</td>
      <td>${g.avg_yield.toFixed(1)}</td>
      <td>${g.best_yield.toFixed(1)}</td>
      <td>${d.founder.mean_yield_ideal.toFixed(1)}</td>
      <td>${g.n_parents}</td>
      <td>${g.selection_env} · ${g.selection_method}</td>
    </tr>`).join("");
}

function renderChampion(d) {
  const c = d.champion;
  const snp = Object.entries(c.genotype_snp || {}).map(([k, v]) => `${k}=${v}`).join("  ");
  const ssr = Object.entries(c.genotype_ssr || {}).map(([k, v]) => `${k}=${v.join("/")}`).join("  ");
  const yUnit = (yieldTrait() && yieldTrait().units) || "q/ha";
  const envRows = d.environments.map((e) => {
    const v = c.yield_by_env[e.name];
    return `<div class="row"><span>🌍 ${e.name}</span><b>${v.toFixed(1)} ${yUnit}</b></div>`;
  }).join("");
  $("championCard").innerHTML = `
    <div class="row"><span>Line</span><b>${c.id}</b></div>
    <div class="row"><span>Improvement over founders (all envs)</span><b class="${c.improvement_vs_founder >= 0 ? "" : "amber"}">${(c.improvement_vs_founder * 100).toFixed(1)}%</b></div>
    <div class="row"><span>Thrive index</span><b>${c.thrive.score.toFixed(0)} / 100</b></div>
    ${envRows}
    <div class="geno"><b>SNP dosages:</b> ${snp || "—"}
${ssr ? `\n<b>SSR alleles:</b> ${ssr}` : ""}</div>`;
}

/* ------------------------------------------------------------------ */

document.addEventListener("DOMContentLoaded", init);
window.setFounderMode = setFounderMode;
window.toggleEnv = toggleEnv;
window.setEnvMult = setEnvMult;
window.toggleTrait = toggleTrait;
window.setTrait = setTrait;
window.setMarkerEffect = setMarkerEffect;
window.setMarkerPos = setMarkerPos;
window.setMarkerAlleles = setMarkerAlleles;
window.addMarker = addMarker;
window.removeMarker = removeMarker;
window.loadCrop = loadCrop;
window.runSimulation = runSimulation;
window.updateSliderLabels = updateSliderLabels;

if (!window.Chart) {
  window.runSimulation = async function () {
    alert("Chart.js failed to load (charts need internet access), but the simulation API still works.");
  };
}
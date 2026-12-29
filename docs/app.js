{
const D = globalThis.DATA, sim = createSim(D), $ = id => document.getElementById(id);
const MONTHS = ["Ocak","Şubat","Mart","Nisan","Mayıs","Haziran","Temmuz","Ağustos","Eylül","Ekim","Kasım","Aralık"];
const pct = x => "%" + Math.round(x * 100), tr = (x, d = 0) => x.toLocaleString("tr-TR", { maximumFractionDigits: d });
const Y0 = D.years[0], LAST = (D.years[1] - Y0 + 1) * 12 - 1;

// Su mavisinden kavrulmuş toprağa.
const RAMP = [[0,[8,74,92]],[.2,[40,140,150]],[.4,[214,205,150]],[.65,[226,122,54]],[1,[122,26,14]]];
function heat(x) {
  let i = 1; while (RAMP[i][0] < x) i++;
  const [a, A] = RAMP[i - 1], [b, B] = RAMP[i], k = (x - a) / (b - a);
  return `rgb(${A.map((v, j) => Math.round(v + (B[j] - v) * k))})`;
}
const onHeat = x => x > .25 && x < .6 ? "#2b1408" : "#fff";

const LEVERS = [
  { id: "cut", key: "demand_cut", label: "Tasarruf", min: 0, max: 40, step: 1, show: v => v ? "%" + v : "yok", hint: "2035’e kadar kademeli, kaçak azaltma dahil" },
  { id: "source", key: "new_source", label: "Yeni su kaynağı", min: 0, max: 400, step: 25, show: v => v ? v + " milyon m³" : "yok", hint: "her yıl gelen ek su" },
  { id: "rain", key: "rain_change", label: "Yağış", min: -40, max: 20, step: 5, show: v => v ? `%${Math.abs(v)} ${v < 0 ? "az" : "fazla"}` : "bugünkü gibi", hint: "2040’a kadar kademeli" },
  { id: "growth", key: "demand_growth", label: "Tüketim artışı", min: -1, max: 3, step: .1, show: v => "%" + tr(v, 1), hint: "her yıl" },
  { id: "pet", key: "pet_change", label: "Buharlaşma", min: 0, max: 20, step: 1, show: v => v ? `%${v} fazla` : "bugünkü gibi", hint: "2040’a kadar kademeli" },
  { id: "start", key: "source_year", label: "Yeni kaynağın yılı", min: 2028, max: 2040, step: 1, show: v => v, hint: "su gelmeye başlar" },
];
const scale = { new_source: 1, source_year: 1 };
const lever = l => `<div class="lever"><label for="${l.id}">${l.label}<output id="${l.id}Out" for="${l.id}"></output></label><input id="${l.id}" type="range" min="${l.min}" max="${l.max}" step="${l.step}"><small>${l.hint}</small></div>`;
$("levers").innerHTML = LEVERS.slice(0, 3).map(lever).join("") + `<details><summary>Diğer ayarlar<small id="moreOut"></small></summary>${LEVERS.slice(3).map(lever).join("")}</details>`;

// Barajın sabit parçaları
const yOf = p => 806 - 386 * p;
$("strata").innerHTML = Array.from({ length: 13 }, (_, i) => `<path d="M-20 ${438 + i * 28}C300 ${430 + i * 28} 800 ${446 + i * 28} 1280 ${436 + i * 28}"/>`).join("");
$("staff").innerHTML = Array.from({ length: 11 }, (_, i) => {
  const y = yOf(i / 10), big = i % 2 === 0, crit = i === 2;
  return `<path d="M1262 ${y}h${big ? 30 : 16}" stroke="${crit ? "#d1301a" : "#40392f"}" stroke-width="${crit ? 7 : 4}"/>` + (big ? `<text x="1298" y="${y + 7}" fill="${crit ? "#b3230f" : "#40392f"}">${i * 10}</text>` : "");
}).join("");
let crest = "M-20 8"; for (let x = -20; x < 1500; x += 160) crest += `q40 -7 80 0t80 0`;
$("crest").setAttribute("d", crest + "V15H-20Z");
$("years").innerHTML = Array.from({ length: LAST / 12 + 1 | 0 }, (_, i) => `<span>${Y0 + i}</span>`).join("");
[".k0", ".k1", ".k2"].forEach((k, i) => document.querySelector(k).style.background = heat([.05, .4, .9][i]));

const base = sim(D.scenarios["Mevcut gidiş"]);
let state = { ...D.scenarios["Mevcut gidiş"] }, preset = "Mevcut gidiş", out = base, mode = "typical", month = 165, timer = 0;

// frac: oynatırken iki ay arasındaki konum; sayı ve su seviyesi aynı değeri gösterir.
function drawMonth(frac = 0) {
  const at = a => a[month] + (a[Math.min(month + 1, LAST)] - a[month]) * frac;
  const v = at(out[mode]), g = at(base[mode]);
  $("lake").style.transform = `translateY(${yOf(v) - 8}px)`;
  $("tag").style.transform = `translateY(${Math.min(yOf(v), 770)}px)`; $("tagText").textContent = pct(v);
  $("ghost").style.transform = `translateY(${yOf(g)}px)`;
  $("ghost").style.opacity = Math.abs(v - g) > .03 ? 1 : 0;
  $("wet").style.opacity = Math.min(Math.max((v - .15) / .5, 0), 1);
  $("level").textContent = pct(v);
  $("when").textContent = `dolu, ${MONTHS[month % 12]} ${Y0 + (month / 12 | 0)} sonu`;
  $("month").value = month;
  $("month").setAttribute("aria-valuetext", `${MONTHS[month % 12]} ${Y0 + (month / 12 | 0)}, doluluk ${pct(v)}`);
}
function draw() {
  const r = out.risk.at(-1);
  $("risk").textContent = pct(r);
  $("risk").style.color = r > .6 ? "#ff6a3d" : r > .3 ? "#f7bd5b" : "#5fd6d2";
  $("riskText").textContent = "olasılıkla barajlar 2040’ta %20’nin altına iniyor.";
  $("gap").textContent = out.gap < .5 ? "2040’ta karşılanamayan su neredeyse yok." : `2040’ta ortalama ${tr(out.gap)} milyon m³ su karşılanamıyor.`;
  [...$("years").children].forEach((e, i) => { e.style.background = heat(out.risk[i]); e.style.color = onHeat(out.risk[i]); });
  for (const l of LEVERS) {
    const v = +(state[l.key] * (scale[l.key] || 100)).toFixed(1), el = $(l.id);
    el.value = v; $(l.id + "Out").textContent = l.show(v);
    el.style.setProperty("--p", (v - l.min) / (l.max - l.min) * 100 + "%");
  }
  $("start").disabled = !state.new_source; $("start").closest(".lever").style.opacity = state.new_source ? 1 : .45;
  document.querySelectorAll("[data-s]").forEach(b => b.setAttribute("aria-pressed", b.dataset.s === preset));
  $("preset").value = preset;
  $("moreOut").textContent = `tüketim artışı ${$("growthOut").textContent}, buharlaşma ${$("petOut").textContent}`;
  document.querySelectorAll("[data-m]").forEach(b => b.setAttribute("aria-pressed", b.dataset.m === mode));
  $("modeNote").textContent = mode === "typical" ? "2000 denemenin yarısı bundan dolu, yarısı boş." : "2000 denemenin yalnızca onda biri bundan boş.";
  drawMonth();
}
function choose(name) { $("needNote").textContent = ""; preset = name; state = { ...D.scenarios[name] }; out = sim(state); draw(); }
function stop() { cancelAnimationFrame(timer); timer = 0; $("scene").classList.remove("playing"); drawMonth(); $("playIcon").setAttribute("d", "M7 4L20 12L7 20Z"); $("play").setAttribute("aria-label", "2027'den başlat"); }

let queued = false;
$("levers").addEventListener("input", e => {
  const l = LEVERS.find(l => l.id === e.target.id);
  state[l.key] = +e.target.value / (scale[l.key] || 100); preset = ""; $("needNote").textContent = "";
  if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; out = sim(state); draw(); }); }
});
$("month").addEventListener("input", e => { stop(); month = +e.target.value; drawMonth(); });
$("play").addEventListener("click", () => {
  if (timer) return stop();
  if (month > LAST - 3) month = 0;
  $("playIcon").setAttribute("d", "M6 4H10V20H6ZM14 4H18V20H14Z"); $("play").setAttribute("aria-label", "Durdur");
  $("scene").classList.add("playing");
  const calm = matchMedia("(prefers-reduced-motion:reduce)").matches, from = month;
  let t0;
  const tick = now => {
    t0 ??= now;
    const pos = from + (now - t0) / 130;
    month = Math.min(Math.floor(pos), LAST);
    if (month >= LAST) return stop();
    drawMonth(calm ? 0 : pos - month);
    timer = requestAnimationFrame(tick);
  };
  timer = requestAnimationFrame(tick);
});
$("preset").innerHTML = `<option value="" hidden>Kendi senaryom</option>` + Object.keys(D.scenarios).map(n => `<option>${n}</option>`).join("");
$("preset").addEventListener("change", e => choose(e.target.value));
$("mode").addEventListener("click", e => { if (e.target.dataset.m) { mode = e.target.dataset.m; draw(); } });

$("need").addEventListener("click", () => {
  const cut = leastCut(sim, state), goal = "her 5 gelecekten en az 4’ünde barajların 2040’ta kritik seviyeye inmemesi";
  state.demand_cut = (cut ?? 40) / 100; preset = ""; out = sim(state); draw();
  $("needNote").innerHTML = cut === null
    ? `<b>%40 tasarruf bile yetmiyor.</b> Hedef: ${goal}. Yeni su kaynağı ekleyip tekrar dene.`
    : cut === 0 ? `<b>Ek tasarruf gerekmiyor.</b> Hedef: ${goal}. Diğer ayarların bunu zaten sağlıyor.`
    : `<b>En az %${cut} tasarruf gerekiyor.</b> Hedef: ${goal}. Diğer ayarların aynı kaldı.`;
  // Hedef yalnızca 2040'a bakar; önceki bir yıl hedefi aşıyorsa söylenir.
  const peak = Math.max(...out.risk.slice(0, -1));
  if (cut !== null && Math.round(peak * 100) > 20)
    $("needNote").innerHTML += ` <span>Bu hesap yalnızca 2040’a bakar; daha önceki yıllarda risk hedefin üstüne çıkıyor (en yüksek ${Y0 + out.risk.indexOf(peak)}: ${pct(peak)}).</span>`;
});

// Türkçe Excel için: noktalı virgül ayraç, virgüllü ondalık, UTF-8 imi.
function toCsv() {
  const n = x => (x * 100).toFixed(1).replace(".", ",");
  const rows = [
    ["DryHorizon senaryosu", preset || "Kendi senaryom"],
    ["Uyarı", "Tahmin değil, senaryo karşılaştırmasıdır"],
    ["Yıllık tüketim artışı (%)", n(state.demand_growth)],
    ["Tasarruf, 2035'e kadar (%)", n(state.demand_cut)],
    ["Yağış değişimi, 2040'a kadar (%)", n(state.rain_change)],
    ["Buharlaşma değişimi, 2040'a kadar (%)", n(state.pet_change)],
    ["Yeni su kaynağı (milyon m³/yıl)", state.new_source],
    ["Yeni kaynağın başladığı yıl", state.new_source ? state.source_year : "yok"],
    ["2040'ta karşılanamayan su (milyon m³)", out.gap.toFixed(1).replace(".", ",")],
    [],
    ["Yıl", "Ay", "Ortanca doluluk (%)", "Kurak gelecek doluluk (%)", "O yıl %20'nin altına inme olasılığı (%)"],
  ];
  for (let t = 0; t <= LAST; t++)
    rows.push([Y0 + (t / 12 | 0), MONTHS[t % 12], n(out.typical[t]), n(out.dry[t]), n(out.risk[t / 12 | 0])]);
  return "\ufeff" + rows.map(r => r.join(";")).join("\r\n") + "\r\n";
}
$("csv").addEventListener("click", () => {
  const ascii = { ı: "i", ğ: "g", ü: "u", ş: "s", ö: "o", ç: "c" };
  const slug = (preset || "Kendi senaryom").toLocaleLowerCase("tr").replace(/[ığüşöç]/g, c => ascii[c]).replace(/[^a-z0-9]+/g, "-");
  const name = `dryhorizon-${slug}.csv`, url = URL.createObjectURL(new Blob([toCsv()], { type: "text/csv;charset=utf-8" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  $("csvNote").textContent = `${name} indiriliyor. İndirilenler klasörüne bak.`;
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

$("rows").innerHTML = Object.entries(D.scenarios).map(([n, s]) => {
  const r = n === "Mevcut gidiş" ? base.risk : sim(s).risk;
  return `<button type="button" class="row" data-s="${n}" aria-label="${n}: 2040 riski ${pct(r.at(-1))}"><strong>${n}</strong><span class="cells">${r.map((x, i) => `<i title="${Y0 + i}: ${pct(x)}" style="background:${heat(x)}"></i>`).join("")}</span><em>${pct(r.at(-1))}</em></button>`;
}).join("") + `<div class="axis"><span></span><div><b>2027</b><b>2040</b></div><i></i></div>`;
$("rows").addEventListener("click", e => {
  const b = e.target.closest("[data-s]"); if (!b) return;
  choose(b.dataset.s); scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
});

$("lakes").innerHTML = [...D.lakes].sort((a, b) => b.water - a.water).map((l, i) => {
  // Alan olarak doluluk kadar boyamak için su çizgisi şekil üzerinde aranır (aşağıda).
  return `<figure><svg viewBox="-2 -2 ${l.w + 4} ${l.h + 4}" role="img" aria-label="${l.name} yüzde ${Math.round(l.occ)} dolu"><clipPath id="c${i}"><path d="${l.path}"/></clipPath><path d="${l.path}" fill="#c98250"/><rect clip-path="url(#c${i})" x="-2" y="${l.h}" width="${l.w + 4}" height="${l.h + 4}" fill="#4fd0d0"/><path d="${l.path}" fill="none" stroke="#e4fbf6" stroke-width="1" vector-effect="non-scaling-stroke"/></svg><figcaption><b>${pct(l.occ / 100)}</b>${l.name}<small>${tr(l.water)} / ${tr(l.cap)} milyon m³</small></figcaption></figure>`;
}).join("");
[...D.lakes].sort((a, b) => b.water - a.water).forEach((l, i) => {
  const c = new Path2D(l.path), ctx = document.createElement("canvas").getContext("2d"), rows = [];
  for (let y = .5; y < l.h; y++) { let n = 0; for (let x = .5; x < l.w; x++) n += ctx.isPointInPath(c, x, y); rows.push(n); }
  let need = rows.reduce((a, b) => a + b, 0) * l.occ / 100, y = rows.length;
  while (y > 0 && need > 0) need -= rows[--y];
  document.querySelector(`#c${i} + path + rect`).setAttribute("y", y);
});
draw();

// Baraj ile ayarlar arasındaki ayırıcı. Seçilen genişlik bu tarayıcıda saklanır.
const split = $("split"), play = document.querySelector(".play"), KEY = "dryhorizon-panel";
let share = NaN;
function setShare(x) {
  share = x;
  const W = play.clientWidth, bar = split.offsetWidth;
  if (isNaN(x)) play.style.removeProperty("--panel");
  else {
    share = clampTo(x, Math.max(.24, 230 / W), Math.min(.65, 1 - (240 + bar) / W));
    play.style.setProperty("--panel", (share * 100).toFixed(2) + "%");
  }
  split.setAttribute("aria-valuenow", Math.round(100 - document.querySelector(".ground").offsetWidth / W * 100));
}
function clampTo(x, a, b) { return Math.min(Math.max(x, a), b); }
function save() { try { isNaN(share) ? localStorage.removeItem(KEY) : localStorage.setItem(KEY, share); } catch {} }
split.addEventListener("pointerdown", e => { split.setPointerCapture(e.pointerId); split.classList.add("on"); });
split.addEventListener("pointermove", e => {
  if (!split.hasPointerCapture(e.pointerId)) return;
  const b = play.getBoundingClientRect();
  setShare((b.right - e.clientX - split.offsetWidth / 2) / b.width);
});
split.addEventListener("lostpointercapture", () => { split.classList.remove("on"); save(); });
split.addEventListener("dblclick", () => { setShare(NaN); save(); });
split.addEventListener("keydown", e => {
  const d = { ArrowLeft: .02, ArrowRight: -.02 }[e.key]; if (!d) return;
  e.preventDefault(); setShare(document.querySelector(".ground").offsetWidth / play.clientWidth + d); save();
});
try { setShare(parseFloat(localStorage.getItem(KEY))); } catch { setShare(NaN); }
}

// Çalışma yaprağı sayfası (sahibi: Ahmet)
// İçerik her açılışta /api/session/{code}/print üzerinden gelir: sürüm onaylı değilse sayfa KİLİTLİ.
"use strict";

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const code = (params.get("code") || "").toUpperCase();
const version = params.get("version") || "";
let data = null;
let boardIndex = 0;

const SVG_NS = "http://www.w3.org/2000/svg";

// Eş parçalı kesir şeridi. Ölçüler mm cinsinden; baskıda gerçek boyutta çıkar.
function stripSvg({ parts, shaded = [] }, widthMm = 150, heightMm = 13) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${widthMm} ${heightMm}`);
  svg.setAttribute("class", "strip");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `${parts} eş parçalı şerit, ${shaded.length} parça boyalı`);
  const w = widthMm / parts;
  for (let i = 0; i < parts; i++) {
    const r = document.createElementNS(SVG_NS, "rect");
    r.setAttribute("x", (i * w).toFixed(3));
    r.setAttribute("y", "0.3");
    r.setAttribute("width", w.toFixed(3));
    r.setAttribute("height", (heightMm - 0.6).toFixed(3));
    r.setAttribute("class", shaded.includes(i) ? "part shaded" : "part");
    svg.append(r);
  }
  return svg;
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function sectionNode(sec, idx, { board = false } = {}) {
  const wrap = el("section", "sec");
  const h = el("h2");
  h.append(el("span", "num", String(idx + 1)), document.createTextNode(" " + sec.title));
  wrap.append(h, el("p", "sec-text", sec.text));
  for (const strip of sec.strips || []) {
    const row = el("div", "strip-row");
    row.append(el("span", "caption", strip.caption || ""), stripSvg(strip));
    wrap.append(row);
  }
  if (sec.after) wrap.append(el("p", "after", sec.after.replaceAll("____", "……")));
  if (sec.box && !board) wrap.append(el("div", sec.box_small ? "answer small" : "answer"));
  return wrap;
}

function render() {
  const heading = data.student_heading;
  document.title = heading;

  // Öğrenci sayfası
  $("sTitle").textContent = data.student_title;
  // Marka baskı örneği: "5. SINIF / K2 / SÜRÜM 1" (+ anonim öğrenci kodu)
  $("sMeta").textContent = `5. sınıf / ${data.card} / Sürüm ${data.version} / ${data.session_code}`;
  $("sIntro").textContent = data.intro;
  const box = $("sSections");
  box.innerHTML = "";
  data.sections.forEach((sec, i) => box.append(sectionNode(sec, i)));

  // Öğretmen anahtarı
  const t = data.teacher;
  $("tMeta").textContent = `${data.card} / Sürüm ${data.version} / ${data.session_code} — ${t.teacher_label}`;
  $("tLines").innerHTML = "";
  if (t.items && t.items.length) {
    // Toplu soru: soru başına satırlar ve kural sonucu (durum sözcükle)
    const word = { DOGRU: "doğru", YANLIS: "yanlış", BELIRSIZ: "belirsiz" };
    $("tQuestion").textContent = `Kâğıtta ${t.items.length} soru`;
    $("tLines").style.listStyle = "none";
    t.items.forEach((it, idx) => {
      const label = it.label || (idx + 1) + ")";
      const result = it.question_expr === "desteklenmeyen tip" ? "desteklenmeyen işlem türü" : word[it.pattern] || it.pattern;
      $("tLines").append(el("li", "", `${label} ${it.lines.join(" ")}  ·  ${result}`));
    });
  } else {
    $("tQuestion").textContent = `Soru: ${t.question_expr}`;
    t.approved_lines.forEach((ln) => $("tLines").append(el("li", "", ln)));
  }
  $("tKey").innerHTML = "";
  t.key.forEach((k) => $("tKey").append(el("li", "", k)));
  $("tFollow").textContent = t.followup;

  // Tahta
  $("bTitle").textContent = data.student_title;
  renderBoard();
}

function renderBoard() {
  const n = data.sections.length;
  boardIndex = Math.max(0, Math.min(n - 1, boardIndex));
  $("bStage").innerHTML = "";
  $("bStage").append(sectionNode(data.sections[boardIndex], boardIndex, { board: true }));
  $("bPos").textContent = `${boardIndex + 1} / ${n}`;
}

function setView(view) {
  if (!data) return;
  for (const id of ["student", "teacher", "board"]) $(id).hidden = id !== view;
  document.body.dataset.view = view;
  document.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === view)));
  $("printBtn").hidden = view === "board";
  const url = new URL(location.href);
  url.searchParams.set("view", view);
  history.replaceState(null, "", url);
}

function showLocked(reason) {
  $("locked").hidden = false;
  $("lockedReason").textContent = reason;
  document.querySelectorAll(".toolbar [data-view], #printBtn").forEach((b) => (b.disabled = true));
}

async function load() {
  if (!/^[A-Z]\d{2}$/.test(code) || !/^\d+$/.test(version)) {
    showLocked("Bağlantıda geçerli kod veya sürüm yok.");
    return;
  }
  let res, body;
  try {
    res = await fetch(`/api/session/${code}/print?version=${version}`);
    body = await res.json();
  } catch {
    showLocked("Sunucuya ulaşılamadı.");
    return;
  }
  if (res.status === 401) { location.href = "/pin"; return; }
  if (!res.ok) {
    showLocked(body.detail || `Hata ${res.status}`);
    return;
  }
  data = body;
  render();
  setView(["student", "teacher", "board"].includes(params.get("view")) ? params.get("view") : "student");
}

document.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
$("backLink").addEventListener("click", (e) => {
  // Öğretmen ekranından yeni sekmede açıldıysa sekmeyi kapat; ekran durumu orada duruyor.
  if (window.opener) { e.preventDefault(); window.close(); }
});
$("printBtn").addEventListener("click", async () => {
  const button = $("printBtn");
  button.disabled = true;
  try {
    const res = await fetch("/api/session/" + code + "/print?version=" + version);
    const payload = await res.json();
    if (!res.ok) {
      for (const id of ["student", "teacher", "board"]) $(id).hidden = true;
      showLocked(payload.detail || "Bu sürüm artık yazdırılamaz.");
      return;
    }
    data = payload;
    render();
    if (document.body.dataset.view !== "board") window.print();
  } catch {
    alert("Onay kontrol edilemedi. Bağlantıyı kontrol edip tekrar deneyin.");
  } finally {
    button.disabled = !$("locked").hidden;
  }
});
$("bPrev").addEventListener("click", () => { boardIndex--; renderBoard(); });
$("bNext").addEventListener("click", () => { boardIndex++; renderBoard(); });
document.addEventListener("keydown", (e) => {
  if (document.body.dataset.view !== "board") return;
  if (e.key === "ArrowRight") { boardIndex++; renderBoard(); }
  if (e.key === "ArrowLeft") { boardIndex--; renderBoard(); }
});

load();

// Toplu tarama (deneme) — sahibi: Ahmet. Yol haritası: demo/YOL_HARITASI.md §1.
// Okulun tarayıcısının kaydettiği sayfalar sırayla okunur ve bir inceleme sırası oluşur.
// Karar OTOMATİK DEĞİLDİR: öğretmen her kâğıdı açıp mevcut akışla (karşılaştırma, gerekçe, onay) onaylar.
// Sunucuda yeni uç nokta yok; app.js'teki küçültme, üstveri silme, okuma ve oturum işlevleri kullanılır.
"use strict";

const batch = { items: [], running: false, stop: false, current: -1 };

function batchApproved(it) {
  const s = it.session;
  return !!s && s.approved_version !== null && s.approved_version === s.version;
}

// İncelenecek sıradaki kâğıt: oturumu olan ve henüz onaylanmamış ilk kâğıt (after'dan sonra, sonra baştan).
function batchNextIndex(after = -1) {
  const n = batch.items.length;
  for (let k = 1; k <= n; k++) {
    const i = (after + k + n) % n;
    if (batch.items[i].session && !batchApproved(batch.items[i])) return i;
  }
  return -1;
}

function renderBatchNav() {
  const it = batch.items[batch.current];
  const show = !!it && !!state.session && state.session.session_code === it.code;
  $("batchNav").hidden = !show;
  if (!show) return;
  const withSession = batch.items.filter((x) => x.session).length;
  const left = batch.items.filter((x) => x.session && !batchApproved(x)).length;
  $("batchNavText").textContent = `Toplu tarama: ${it.code} · ${batch.current + 1}/${batch.items.length}` +
    ` · incelenecek ${left}/${withSession}`;
  $("batchPrev").disabled = batch.current <= 0;
  const next = batchNextIndex(batch.current);
  $("batchNext").disabled = next === -1 || next === batch.current;
  $("batchNext").textContent = next === -1 || next === batch.current ? "Sırada başka kâğıt yok" : `Sıradaki: ${batch.items[next].code} →`;
}
const BATCH_MAX = 40;          // T01–T40
const BATCH_GAP_MS = 5500;     // Sunucudaki dakikada 12 model çağrısı sınırının altında kalır

const BATCH_STATUS = {
  waiting: "bekliyor", reading: "okunuyor", ok: "okundu", unreadable: "okunamadı — elle girin",
  quota: "kota doldu — tekrar okuyun", unavailable: "okuma kullanılamıyor — elle girin",
  not_configured: "anahtar yok — elle girin", error: "hata",
};

function batchCode(i) { return "T" + String(i + 1).padStart(2, "0"); }

function batchPatternText(s) {
  if (!s || !s.lines || !s.lines.length) return "";
  const p = s.diagnosis.pattern;
  const word = p === "DOGRU" ? "Doğru" : p === "BELIRSIZ" ? "Belirsiz" : p;
  const n = (s.items || []).length;
  return n > 1 ? `${word} (${n} soru)` : word;
}

function renderBatch() {
  const list = $("batchList");
  list.replaceChildren();
  const done = batch.items.filter((it) => it.state !== "waiting" && it.state !== "reading").length;
  const approved = batch.items.filter(batchApproved).length;
  const first = batchNextIndex();
  $("batchReview").hidden = first === -1;
  if (first !== -1) $("batchReview").textContent = `İncele: ${batch.items[first].code} →`;
  $("batchInfo").textContent = batch.items.length
    ? `${done}/${batch.items.length} sayfa işlendi · ${approved} karar onaylandı` + (batch.running ? " · okuma sürüyor…" : "")
    : "";
  $("batchStop").hidden = !batch.running;
  $("batchClear").hidden = batch.running || !batch.items.length;
  $("batchFiles").disabled = batch.items.length >= BATCH_MAX;  // Okuma sürerken de sayfa eklenebilir
  batch.items.forEach((it, i) => {
    const li = document.createElement("li");
    li.className = "batch-" + it.state;
    const head = document.createElement("strong");
    head.textContent = `${it.code} · ${it.name}`;
    const info = document.createElement("span");
    const s = it.session;
    const isApproved = batchApproved(it);
    info.textContent = [BATCH_STATUS[it.state] || it.state, batchPatternText(s),
      isApproved ? `onaylandı (${s.selected_card === "NONE" ? "yaprak yok" : s.selected_card})` : "",
      it.error || ""].filter(Boolean).join(" · ");
    const actions = document.createElement("span");
    actions.className = "batch-actions";
    if (it.session) {
      const open = document.createElement("button");
      open.type = "button";
      open.className = isApproved ? "secondary" : "";      // incelenmemiş kâğıt: dolu (ana eylem)
      open.textContent = isApproved ? "Tekrar aç" : "İncele";
      open.setAttribute("aria-label", `${it.code} kâğıdını ${isApproved ? "tekrar aç" : "incele"}`);
      open.addEventListener("click", () => batchOpen(i));
      actions.append(open);
    }
    if (!batch.running && ["quota", "error", "unavailable"].includes(it.state) && (it.blob || it.file)) {
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "ghost";
      retry.textContent = "Tekrar oku";
      retry.addEventListener("click", () => { it.state = "waiting"; batchRun(); });
      actions.append(retry);
    }
    li.append(head, info, actions);
    list.append(li);
  });
}

async function batchReadOne(it, question) {
  it.state = "reading";
  it.error = "";
  renderBatch();
  if (!it.blob) {
    const shrunk = await shrinkToJpeg(it.file);   // tarayıcıda küçültme + üstveri silme (app.js)
    it.blob = shrunk.blob;
    it.file = null;                               // özgün taramayı bellekte tutma
  }
  const res = await fetchRetry("/api/read?request_version=0", {
    method: "POST", headers: { "Content-Type": "image/jpeg", "X-KK-Client": "1" }, body: it.blob,
  });
  if (res.status === 401) { location.href = "/pin"; throw new Error("PIN gerekli"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  const s = await api("POST", "/api/session", { session_code: it.code, question_expr: question, photo_status: data.status });
  if (!s.ok) throw new Error(s.data.detail || "oturum açılamadı");
  it.session = s.data;
  if (data.status === "ok" && data.lines && data.lines.length) {
    const r = await api("PUT", `/api/session/${it.code}/lines`,
      { lines: data.lines, input_channel: "photo", version: s.data.version });
    if (!r.ok) throw new Error(r.data.detail || "satırlar kaydedilemedi");
    it.session = r.data;
  }
  it.state = data.status in BATCH_STATUS ? data.status : "error";
}

// Sırada "bekliyor" durumundaki sayfaları okur; okuma sürerken eklenen sayfalar da aynı döngüde alınır.
async function batchRun() {
  if (batch.running) return;
  batch.running = true;
  batch.stop = false;
  const question = $("question").value;
  renderBatch();
  let it;
  while (!batch.stop && (it = batch.items.find((x) => x.state === "waiting"))) {
    const t0 = performance.now();
    try {
      await batchReadOne(it, question);
    } catch (err) {
      it.state = "error";
      it.error = err && err.message ? err.message : "bilinmeyen hata";
    }
    renderBatch();
    const more = batch.items.some((x) => x.state === "waiting");
    const wait = BATCH_GAP_MS - (performance.now() - t0);
    if (more && wait > 0 && !batch.stop) await new Promise((r) => setTimeout(r, wait));
  }
  batch.running = false;
  renderBatch();
}

// Her seçim sıraya EKLENİR (iPhone bazen tek fotoğraf seçtirir; sayfalar tek tek eklenebilir).
function batchAdd(fileList) {
  // Tür boş ya da farklı görünse de görsel olabilir (ör. iPhone); açılamazsa o sayfa "hata" olur.
  const files = [...fileList].filter((f) => !f.type || f.type.startsWith("image/"));
  if (!files.length) { showBanner("Görsel dosyası seçin (JPEG, PNG veya telefon fotoğrafı).", "err"); return; }
  const room = BATCH_MAX - batch.items.length;
  if (files.length > room) showBanner(`Sırada en fazla ${BATCH_MAX} sayfa olabilir; ${Math.max(0, room)} sayfa eklendi.`);
  files.slice(0, Math.max(0, room)).forEach((f) => {
    batch.items.push({ file: f, blob: null, name: f.name || "foto.jpg", code: batchCode(batch.items.length),
      state: "waiting", session: null });
  });
  renderBatch();
  batchRun();
}

function batchClear() {
  if (batch.running) return;
  batch.items = [];
  batch.current = -1;
  renderBatch();
  renderBatchNav();
}

// Kâğıdı ana akışta aç: satırlar, önizleme ve karar adımları sunucudaki güncel oturumdan gelir.
async function batchOpen(i) {
  const it = batch.items[i];
  const r = await api("GET", `/api/session/${it.code}`);
  if (!r.ok) { showBanner(r.data.detail || "Oturum bulunamadı (süresi dolmuş olabilir).", "err"); return; }
  bumpVersion();
  clearSolution();
  $("manualText").value = "";
  showBanner("");
  $("sessionCode").value = it.code;
  $("question").value = r.data.question_expr;
  drawFractions();
  state.session = r.data;
  state.sessionKey = `${it.code}|${r.data.question_expr}`;
  state.channel = r.data.input_channel || "photo";
  state.selectedCard = null;
  setPreview(it.blob);
  $("imgInfo").textContent = `${it.code} · ${it.name} (toplu tarama)`;
  renderLines(r.data.lines || []);
  $("readInfo").textContent = it.state === "ok" ? "Toplu taramadan açıldı. Satırları görselle karşılaştırın."
    : `Toplu tarama: ${BATCH_STATUS[it.state] || it.state}.`;
  if (it.state !== "ok") $("manualBox").open = true;
  batch.current = i;
  renderDecision();
  renderBatchNav();
  $("s2").scrollIntoView({ behavior: "smooth", block: "start" });
}

// app.js her karar çizildiğinde çağırır: onay/düzenleme sıradaki kayda ve gezinme çubuğuna yansısın.
function batchSync(s) {
  const it = s && batch.items.find((x) => x.code === s.session_code);
  if (it && it.session !== s) { it.session = s; renderBatch(); }
  renderBatchNav();
}

$("batchFiles").addEventListener("change", (e) => {
  const files = e.target.files;
  if (files && files.length) batchAdd(files);
  e.target.value = "";
});
$("batchClear").addEventListener("click", batchClear);
$("batchReview").addEventListener("click", () => { const i = batchNextIndex(); if (i !== -1) batchOpen(i); });
$("batchNext").addEventListener("click", () => {
  const i = batchNextIndex(batch.current);
  if (i !== -1) batchOpen(i);
});
$("batchPrev").addEventListener("click", () => {
  for (let i = batch.current - 1; i >= 0; i--) if (batch.items[i].session) { batchOpen(i); return; }
});
$("batchBack").addEventListener("click", () => {
  $("batchBox").open = true;
  $("batchBox").scrollIntoView({ behavior: "smooth", block: "start" });
});
$("batchStop").addEventListener("click", () => { batch.stop = true; $("batchInfo").textContent += " · durduruluyor…"; });

// KâğıtKöprü AI — öğretmen ekranı (sahibi: Ahmet)
// Görsel yalnızca tarayıcı belleğinde küçültülür; canvas yeniden kodlaması EXIF/GPS bilgisini atar.
// Sürüm/onay kilidi sunucuda tutulur; arayüz yalnızca sunucunun söylediğini gösterir.
"use strict";

const MAX_SIDE = 1024;      // Uzun kenar (px)
const JPEG_QUALITY = 0.8;
const SAVE_DEBOUNCE_MS = 400;

const $ = (id) => document.getElementById(id);
const state = {
  requestVersion: 0,   // Okuma istekleri için: her okuma ve her elle düzenleme artırır; eski yanıt atılır.
  previewUrl: null,
  config: null,
  session: null,       // Sunucudaki oturumun son hali
  sessionKey: null,    // "A07|1/2 + 1/4": değişirse yeni oturum açılır
  channel: "manual",
  dirty: false,        // Ekrandaki satırlar sunucuya henüz kaydedilmedi
  saveSeq: 0,
  saveTimer: null,
  selectedCard: null,
  exerciseResult: null, // Son öneri listesi (elenenler dahil, yalnızca gösterim için)
};

// ---------- Yardımcılar ----------
function showBanner(text, kind = "warn") {
  const b = $("banner");
  b.textContent = text;
  b.className = "banner" + (kind === "err" ? " err" : "");
  b.hidden = !text;
}

function setPreview(blob) {
  if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
  state.previewUrl = blob ? URL.createObjectURL(blob) : null;
  $("previewImg").hidden = !blob;
  $("previewEmpty").hidden = !!blob;
  if (blob) $("previewImg").src = state.previewUrl;
  else $("previewImg").removeAttribute("src");
}

function bumpVersion() {
  state.requestVersion += 1;
  return state.requestVersion;
}

async function api(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = {};
  try { data = await res.json(); } catch { /* boş gövde */ }
  return { ok: res.ok, status: res.status, data };
}

// ---------- Oturum ----------
function sessionCode() { return $("sessionCode").value.trim().toUpperCase(); }

async function startSession(photoStatus = null) {
  const code = sessionCode();
  const question = $("question").value;
  const r = await api("POST", "/api/session", { session_code: code, question_expr: question, photo_status: photoStatus });
  if (!r.ok) {
    showBanner(r.data.detail || "Oturum açılamadı.", "err");
    state.session = null;
    state.sessionKey = null;
    renderDecision();
    return false;
  }
  state.session = r.data;
  state.sessionKey = `${code}|${question}`;
  state.selectedCard = null;
  renderDecision();
  return true;
}

// Satırlar değiştiğinde: yerelde kilidi hemen kapat, kısa gecikmeyle sunucuya kaydet.
function linesChanged() {
  bumpVersion();
  state.dirty = true;
  renderDecision();
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(saveLines, SAVE_DEBOUNCE_MS);
}

async function saveLines() {
  if (!state.session) return;
  const seq = ++state.saveSeq;
  const hadApproval = state.session.approved_version !== null;
  $("saveState").textContent = "· kaydediliyor…";
  let r;
  try {
    r = await api("PUT", `/api/session/${state.session.session_code}/lines`,
      { lines: currentLines(), input_channel: state.channel });
  } catch {
    if (seq === state.saveSeq) $("saveState").textContent = "· kaydedilemedi (sunucu yok)";
    return;
  }
  if (seq !== state.saveSeq) return; // Daha yeni bir kayıt yolda; bu yanıt eski
  if (!r.ok) {
    $("saveState").textContent = "· kaydedilemedi";
    showBanner(r.data.detail || "Satırlar kaydedilemedi.", "err");
    return;
  }
  state.session = r.data;
  state.dirty = false;
  state.selectedCard = null;
  $("saveState").textContent = "· kaydedildi";
  if (hadApproval) {
    showBanner(`Satır değişti: önceki onay düştü, yazdırma kilitlendi. Güncel sürüm ${r.data.version}; gerekçeyi ve kararı yeniden verin.`, "err");
  }
  if (r.data.rejected_line_count) {
    showBanner(`${r.data.rejected_line_count} satır işlem dışı olduğu için alınmadı.`);
  }
  renderDecision();
}

// ---------- Satır listesi ----------
function renderLines(lines) {
  const ol = $("lines");
  ol.innerHTML = "";
  lines.forEach((text) => addLineInput(text));
}

function addLineInput(text = "") {
  const li = document.createElement("li");
  const input = document.createElement("input");
  input.value = text;
  input.autocomplete = "off";
  input.addEventListener("input", linesChanged); // Her düzenleme → sürüm artar, onay düşer
  const del = document.createElement("button");
  del.type = "button";
  del.textContent = "Sil";
  del.addEventListener("click", () => { li.remove(); linesChanged(); });
  li.append(input, del);
  $("lines").append(li);
  return input;
}

function currentLines() {
  return [...$("lines").querySelectorAll("input")].map((i) => i.value.trim()).filter(Boolean);
}

// ---------- Karar adımları (3–5) ----------
function renderDecision() {
  const s = state.session;
  const cfg = state.config;
  const live = s && !state.dirty;

  $("versionLabel").textContent = s ? String(s.version) : "—";

  // Adım 3
  const pattern = s ? s.diagnosis.pattern : null;
  $("patternLabel").textContent = !s ? "—"
    : (cfg && cfg.cards[pattern] ? `${pattern} · ${cfg.cards[pattern].teacher_label}` : pattern);
  $("engineTag").innerHTML = s && s.diagnosis.engine === "stub" ? '<span class="tag">geçici kural motoru</span>' : "";
  $("patternReason").textContent = s ? (s.diagnosis.reason || "") : "";
  $("teacherQuestion").textContent = s ? s.teacher_question : "—";

  const rb = $("rationaleButtons");
  rb.innerHTML = "";
  if (cfg) {
    for (const [key, label] of Object.entries(cfg.rationale_outcomes)) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "choice";
      b.textContent = label;
      b.disabled = !live || !s.lines.length;
      b.setAttribute("aria-pressed", String(!!s && s.rationale_outcome === key));
      b.addEventListener("click", () => setRationale(key));
      rb.append(b);
    }
  }

  // Adım 4
  const confirmed = s && s.rationale_outcome === "confirmed_misconception";
  if (s && !state.selectedCard) {
    state.selectedCard = s.selected_card || (confirmed && cfg && cfg.cards[pattern] ? pattern : (s.rationale_outcome ? "NONE" : null));
  }
  const cc = $("cardChoices");
  cc.innerHTML = "";
  if (cfg) {
    for (const key of ["K1", "K2", "K3", "NONE"]) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "choice";
      b.textContent = key === "NONE" ? "Yaprak yok (pekiştirme / yeni soru)" : `${key} · ${cfg.cards[key].student_title}`;
      const allowed = key === "NONE" || confirmed;
      b.disabled = !live || !s.rationale_outcome || !allowed;
      b.setAttribute("aria-pressed", String(state.selectedCard === key));
      b.addEventListener("click", () => { state.selectedCard = key; renderDecision(); });
      cc.append(b);
    }
  }
  $("cardHint").textContent = s && s.rationale_outcome && !confirmed
    ? "Gerekçe 'aynı kuralı tekrarladı' olmadığı için kişisel yaprak seçilemez." : "";

  const approved = s && s.approved_version !== null && s.approved_version === s.version && !state.dirty;
  $("approveBtn").disabled = !live || !s.rationale_outcome || !state.selectedCard || approved;
  $("approveBtn").textContent = s ? `Sürüm ${s.version} kararını onayla` : "Onayla";
  $("approvalState").innerHTML = approved
    ? `<span class="ok-text">Onaylandı: sürüm ${s.approved_version}, ${s.selected_card === "NONE" ? "yaprak yok" : s.selected_card}</span>`
    : (state.dirty ? '<span class="lock-text">Satırlar değişiyor: onay yok.</span>' : "Onay yok.");

  // Alıştırma önerisi (A8): yalnızca onaylı K1–K3 kararında
  $("exercisePanel").hidden = !(approved && cfg && cfg.cards[s.selected_card]);
  if ($("exercisePanel").hidden) state.exerciseResult = null;
  renderExercises();

  // Adım 5
  const printable = approved && s.printable;
  $("printBtn").disabled = !printable;
  $("printState").innerHTML = printable
    ? `<span class="ok-text">Yazdırmaya hazır: Sürüm ${s.version}</span>`
    : approved && s.selected_card === "NONE"
      ? "Bu karar için çalışma yaprağı basılmaz."
      : '<span class="lock-text">Yazdırma kilitli: güncel sürüm onaylanmadı.</span>';
}

// ---------- Üret → Doğrula (A8) ----------
function renderExercises() {
  const list = $("exerciseList");
  list.innerHTML = "";
  const s = state.session;
  const res = state.exerciseResult;
  $("defaultExerciseBtn").hidden = !(s && s.chosen_exercise);
  if (!res) { $("exerciseInfo").textContent = ""; return; }
  const src = res.source === "gemini" ? "Gemini" : "çevrimdışı soru havuzu";
  $("exerciseInfo").textContent =
    `${src} · ${res.valid_count} öneri doğrulamadan geçti, ${res.rejected_count} öneri elendi · ${res.elapsed_ms} ms` +
    (res.message ? ` · ${res.message}` : "");
  let validIndex = 0;
  for (const p of res.proposals) {
    const li = document.createElement("li");
    const head = document.createElement("div");
    head.innerHTML = `<span class="expr"></span> <span class="tag"></span>`;
    head.querySelector(".expr").textContent = p.expr;
    head.querySelector(".tag").textContent = p.source === "gemini" ? "YZ önerisi" : "çevrimdışı";
    li.append(head);
    if (p.context) { const c = document.createElement("p"); c.className = "ctx"; c.textContent = p.context; li.append(c); }
    if (p.valid) {
      const ans = document.createElement("p");
      ans.className = "muted";
      ans.textContent = `Cevap (Fraction): ${p.answer}${p.answer_mixed !== p.answer ? " = " + p.answer_mixed : ""}`;
      const idx = validIndex++;
      const chosen = s && s.chosen_exercise && s.chosen_exercise.expr === p.expr && s.chosen_exercise.context === p.context;
      li.className = chosen ? "chosen" : "";
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = chosen ? "Yaprağa eklendi" : "Bunu yaprağa ekle";
      b.disabled = chosen || state.dirty;
      b.addEventListener("click", () => chooseExercise(idx));
      li.append(ans, b);
    } else {
      li.className = "rejected";
      const why = document.createElement("p");
      why.className = "why";
      why.textContent = `Elendi: ${p.reason}`;
      li.append(why);
    }
    list.append(li);
  }
}

async function proposeExercises() {
  const s = state.session;
  $("proposeBtn").disabled = true;
  $("exerciseInfo").textContent = "Öneriler hazırlanıyor ve doğrulanıyor…";
  let r;
  try {
    r = await api("POST", `/api/session/${s.session_code}/exercises`, { version: s.version });
  } catch {
    $("proposeBtn").disabled = false;
    $("exerciseInfo").textContent = "Sunucuya ulaşılamadı.";
    return;
  }
  $("proposeBtn").disabled = false;
  if (r.status === 409) {
    state.session = r.data.session;
    state.exerciseResult = null;
    showBanner(`Öneriler atıldı: ${r.data.detail}`, "err");
  } else if (!r.ok) {
    showBanner(r.data.detail || "Öneri alınamadı.", "err");
  } else {
    state.session = r.data.session;
    state.exerciseResult = r.data;
  }
  renderDecision();
}

async function chooseExercise(index) {
  const s = state.session;
  const r = await api("POST", `/api/session/${s.session_code}/exercise-choice`, { version: s.version, index });
  if (r.status === 409) { state.session = r.data.session; state.exerciseResult = null; showBanner(r.data.detail, "err"); }
  else if (!r.ok) showBanner(r.data.detail || "Seçilemedi.", "err");
  else state.session = r.data;
  renderDecision();
}

async function setRationale(outcome) {
  const s = state.session;
  const r = await api("POST", `/api/session/${s.session_code}/rationale`, { version: s.version, outcome });
  handleDecisionResponse(r);
}

async function approve() {
  const s = state.session;
  const r = await api("POST", `/api/session/${s.session_code}/approve`, { version: s.version, card: state.selectedCard });
  state.exerciseResult = null;
  handleDecisionResponse(r);
}

function handleDecisionResponse(r) {
  if (r.status === 409) {
    state.session = r.data.session;
    state.selectedCard = null;
    showBanner(r.data.detail, "err");
  } else if (!r.ok) {
    showBanner(r.data.detail || "İşlem yapılamadı.", "err");
  } else {
    state.session = r.data;
    if (!r.data.approved_version) state.selectedCard = null;
    showBanner("");
  }
  renderDecision();
  refreshStats();
}

async function preparePrint() {
  const s = state.session;
  const r = await api("GET", `/api/session/${s.session_code}/print?version=${s.version}`);
  if (r.status === 409) {
    state.session = r.data.session;
    showBanner(`Yazdırma reddedildi: ${r.data.detail}`, "err");
    renderDecision();
    return;
  }
  if (!r.ok) { showBanner(r.data.detail || "Yazdırılamadı.", "err"); return; }
  // Yaprak sayfası kilidi kendisi de yeniden kontrol eder.
  const url = `/sheet?code=${encodeURIComponent(s.session_code)}&version=${s.version}`;
  // Yeni sekme: öğretmen ekranındaki durum kaybolmasın.
  if (!window.open(url, "_blank")) location.href = url;
  refreshStats();
}

// ---------- Anonim eşit erişim sayacı ----------
async function refreshStats() {
  try {
    const st = await (await fetch("/api/stats")).json();
    $("statDecided").textContent = st.students_with_decision;
    $("statSheets").textContent = st.personal_sheets;
    $("statByCard").textContent = `K1 ${st.by_card.K1} · K2 ${st.by_card.K2} · K3 ${st.by_card.K3} · yaprak yok ${st.by_card.NONE}`;
    $("statChannel").textContent = `fotoğraf ${st.via_photo} · elle ${st.via_manual}`;
    $("statPhotoFailed").textContent = st.photo_failed_completed_manually;
    $("statWaiting").textContent = st.photo_failed_waiting;
  } catch { /* çevrimdışı: sayaç güncellenmez */ }
}

// ---------- Görsel küçültme ----------
async function decodeImage(file) {
  try {
    return await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    } finally {
      URL.revokeObjectURL(url);
    }
  }
}

async function shrinkToJpeg(file) {
  const src = await decodeImage(file);
  const w = src.width, h = src.height;
  const scale = Math.min(1, MAX_SIDE / Math.max(w, h));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  canvas.getContext("2d").drawImage(src, 0, 0, canvas.width, canvas.height);
  if (src.close) src.close();
  const blob = await new Promise((res) => canvas.toBlob(res, "image/jpeg", JPEG_QUALITY));
  if (!blob) throw new Error("JPEG üretilemedi");
  return { blob, width: canvas.width, height: canvas.height, originalBytes: file.size };
}

// ---------- Okuma ----------
const STATUS_TEXT = {
  unreadable: "Model bu görseli güvenle okuyamadı. Satırları elle girin veya düzeltin.",
  quota: "Görsel okuma kotası doldu. Elle girişle devam edin.",
  unavailable: "Görsel okuma şu an kullanılamıyor. Elle girişle devam edin.",
  not_configured: "Sunucuda Gemini anahtarı tanımlı değil. Elle girişle devam edin.",
};

async function readPhoto(file) {
  // Sürüm EN BAŞTA alınır: küçültme sırasında öğretmen elle giriş yaparsa bu okuma geçersiz olur.
  const version = bumpVersion();
  const stale = () => version !== state.requestVersion;
  showBanner("");
  $("photo").disabled = true;
  $("readInfo").textContent = "Görsel küçültülüyor…";
  let shrunk;
  try {
    shrunk = await shrinkToJpeg(file);
  } catch {
    $("photo").disabled = false;
    if (stale()) return;
    $("readInfo").textContent = "";
    showBanner("Bu fotoğraf tarayıcıda açılamadı (biçim desteklenmiyor olabilir). Elle girişi kullanın.", "err");
    $("manualBox").open = true;
    return;
  }
  if (stale()) {
    $("photo").disabled = false;
    $("readInfo").textContent = "Fotoğraf okuması iptal edildi (ekranda daha yeni düzenleme var).";
    return;
  }
  setPreview(shrunk.blob);
  $("imgInfo").textContent =
    `${shrunk.width}×${shrunk.height} px · ${(shrunk.blob.size / 1024).toFixed(0)} KB ` +
    `(özgün ${(shrunk.originalBytes / 1024).toFixed(0)} KB)`;

  $("readInfo").textContent = "Okunuyor…";
  const t0 = performance.now();
  let data;
  try {
    const res = await fetch(`/api/read?request_version=${version}`, {
      method: "POST",
      headers: { "Content-Type": "image/jpeg" },
      body: shrunk.blob,
    });
    data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  } catch (err) {
    $("photo").disabled = false;
    if (stale()) return;
    $("readInfo").textContent = "";
    showBanner("Sunucuya ulaşılamadı. Elle girişle devam edin.", "err");
    $("manualBox").open = true;
    return;
  }
  $("photo").disabled = false;

  // Geç gelen eski yanıt: öğretmen bu arada düzenleme yaptıysa ekrandaki veriyi EZME.
  if (stale() || data.request_version !== version) {
    $("readInfo").textContent = "Eski okuma sonucu yok sayıldı (ekranda daha yeni düzenleme var).";
    return;
  }

  const roundTrip = Math.round(performance.now() - t0);
  const parts = [`Model: ${data.model}`, `model ${data.elapsed_ms} ms`, `toplam ${roundTrip} ms`];
  if (data.rejected_line_count) parts.push(`${data.rejected_line_count} satır filtrelendi`);
  if (data.non_math_text_detected) parts.push("kâğıtta matematik dışı yazı var");
  $("readInfo").textContent = parts.join(" · ");

  if (data.status !== "ok") {
    showBanner(STATUS_TEXT[data.status] || "Okuma tamamlanamadı.", data.status === "unreadable" ? "warn" : "err");
    if (data.status !== "unreadable") $("manualBox").open = true;
  } else if (data.non_math_text_detected || data.rejected_line_count) {
    showBanner("Kâğıtta işlem dışı yazı bulundu; satırlara alınmadı. Satırları görselle karşılaştırın.");
  }

  // Yeni çözüm → yeni oturum; okunan satırlar sürüm 1 olur.
  if (!(await startSession(data.status))) return;
  if (stale()) return;
  state.channel = "photo";
  renderLines(data.lines || []);
  if ((data.lines || []).length) await saveLines();
}

// ---------- Olaylar ----------
$("photo").addEventListener("change", (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = ""; // Aynı dosya tekrar seçilebilsin
  if (file) readPhoto(file);
});

$("manualBtn").addEventListener("click", async () => {
  const lines = $("manualText").value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  if (!lines.length) return;
  // Aynı çözüm için fotoğraf okunamadıysa bu bilgi sayaçta korunur (okunamayıp elle tamamlanan).
  const photoStatus = state.session && state.session.photo_status && state.sessionKey === `${sessionCode()}|${$("question").value}`
    ? state.session.photo_status : null;
  bumpVersion();
  setPreview(null);
  $("imgInfo").textContent = "";
  showBanner("");
  if (!(await startSession(photoStatus))) return;
  state.channel = "manual";
  renderLines(lines);
  $("readInfo").textContent = "Elle girildi.";
  await saveLines();
});

$("addLine").addEventListener("click", () => { addLineInput().focus(); linesChanged(); });

$("unreadable").addEventListener("click", () => {
  renderLines([]);
  linesChanged();
  $("readInfo").textContent = "Okunamadı olarak işaretlendi. Öğrencinin sözlü anlatımını elle girin.";
  $("manualBox").open = true;
  $("manualText").focus();
});

$("approveBtn").addEventListener("click", approve);
$("proposeBtn").addEventListener("click", proposeExercises);
$("defaultExerciseBtn").addEventListener("click", () => chooseExercise(null));
$("printBtn").addEventListener("click", preparePrint);

for (const id of ["sessionCode", "question"]) {
  $(id).addEventListener("change", () => {
    // Kod veya soru değişti: mevcut oturumla karar verilemez.
    if (state.sessionKey && state.sessionKey !== `${sessionCode()}|${$("question").value}`) {
      state.session = null;
      state.sessionKey = null;
      renderLines([]);
      setPreview(null);
      showBanner("Kod veya soru değişti: yeni çözüm alın.");
      renderDecision();
    }
  });
}

$("reset").addEventListener("click", async () => {
  bumpVersion();
  clearTimeout(state.saveTimer);
  if (state.session) {
    try { await api("DELETE", `/api/session/${state.session.session_code}`); } catch { /* çevrimdışı */ }
  }
  state.session = null;
  state.sessionKey = null;
  state.dirty = false;
  state.selectedCard = null;
  setPreview(null);
  renderLines([]);
  $("manualText").value = "";
  $("imgInfo").textContent = "";
  $("readInfo").textContent = "";
  $("saveState").textContent = "";
  showBanner("");
  renderDecision();
});

// ---------- Başlangıç ----------
(async () => {
  const pill = $("health");
  try {
    const [h, cfg] = await Promise.all([
      fetch("/api/health").then((r) => r.json()),
      fetch("/api/config").then((r) => r.json()),
    ]);
    state.config = cfg;
    pill.textContent = h.vlm_configured ? `Görsel okuma hazır · ${h.model}` : "Gemini anahtarı yok · elle giriş";
    pill.className = "pill " + (h.vlm_configured ? "ok" : "off");
  } catch {
    pill.textContent = "Sunucuya ulaşılamıyor";
    pill.className = "pill off";
  }
  renderDecision();
  refreshStats();
})();

// Hata ayıklama ve ölçüm için (A9): window.kk.currentLines()
window.kk = { currentLines, state };

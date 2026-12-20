// KâğıtKöprü AI — öğretmen ekranı (sahibi: Ahmet)
// Görsel yalnızca tarayıcı belleğinde küçültülür; canvas yeniden kodlaması EXIF/GPS bilgisini atar,
// tarayıcının kendi eklediği üstveri blokları da gönderilmeden silinir (stripJpegMetadata).
// Sürüm/onay kilidi sunucuda tutulur; arayüz yalnızca sunucunun söylediğini gösterir.
"use strict";

const MAX_SIDE = 2048;
const JPEG_QUALITY = 0.94;
const SAVE_DEBOUNCE_MS = 400;

const $ = (id) => document.getElementById(id);
const state = {
  queue: Promise.resolve(),
  photoRequest: null,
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
// Bant yapışkandır (sayfa kaydırılsa da görünür); öğretmen "Kapat" ile kaldırabilir.
function showBanner(text, kind = "warn") {
  const b = $("banner");
  b.replaceChildren();
  b.className = "banner" + (kind === "err" ? " err" : "");
  b.hidden = !text;
  if (!text) return;
  const msg = document.createElement("span");
  msg.textContent = text;
  const close = document.createElement("button");
  close.type = "button";
  close.className = "banner-close";
  close.textContent = "Kapat";
  close.setAttribute("aria-label", "Uyarıyı kapat");
  close.addEventListener("click", () => { b.hidden = true; });
  b.append(msg, close);
}

// Önizlemeye dokununca tam boyut / küçük: çok sorulu sayfalarda satırlar görselle karşılaştırılabilsin.
function togglePreviewSize(force) {
  const fig = $("previewImg").closest(".preview");
  const big = fig.classList.toggle("buyuk", force);
  $("previewImg").setAttribute("aria-expanded", String(big));
  $("previewHint").textContent = big ? "Küçültmek için görsele dokunun." : "Büyütmek için görsele dokunun.";
}

function setPreview(blob) {
  if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
  state.previewUrl = blob ? URL.createObjectURL(blob) : null;
  togglePreviewSize(false);
  $("previewHint").hidden = !blob;
  $("previewImg").hidden = !blob;
  $("previewEmpty").hidden = !!blob;
  if (blob) $("previewImg").src = state.previewUrl;
  else $("previewImg").removeAttribute("src");
  if (blob) $("scorePhoto").src = state.previewUrl;
  else $("scorePhoto").removeAttribute("src");
}

function bumpVersion() {
  state.photoRequest?.abort();
  state.photoRequest = null;
  state.requestVersion += 1;
  return state.requestVersion;
}

// iOS Safari, kamera açıkken sunucunun kapattığı bekleyen bağlantıyı tekrar kullanmaya çalışabilir;
// GET'leri kendisi yeniden dener ama POST/PUT'u denemez ("Load failed"). Yalnızca AĞ hatasında
// (sunucudan hiç yanıt gelmediğinde) bir kez yeniden denenir; sunucu yanıt verdiyse tekrar gönderilmez.
async function fetchRetry(url, opts, retries = 1) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await fetch(url, opts);
    } catch (err) {
      if (err.name === "AbortError" || attempt >= retries) throw err;
      await new Promise((r) => setTimeout(r, 300));
    }
  }
}

async function api(method, url, body) {
  let res;
  try {
    const headers = { "X-KK-Client": "1" };  // Sunucu bu başlığı ister (başka sitelerden CSRF engeli)
    if (body) headers["Content-Type"] = "application/json";
    res = await fetchRetry(url, { method, headers, body: body ? JSON.stringify(body) : undefined }, method === "GET" ? 1 : 0);
    if (res.status === 401) { location.href = "/pin"; return { ok: false, status: 401, data: { detail: "PIN gerekli." } }; }
  } catch {
    // Ağ hatası: çağıranlar normal hata yolundan uyarı gösterir
    return { ok: false, status: 0, data: { detail: "Sunucuya ulaşılamıyor. Dizüstündeki sunucunun çalıştığını ve aynı ağda olduğunuzu kontrol edin." } };
  }
  let data = {};
  try { data = await res.json(); } catch { /* boş gövde */ }
  return { ok: res.ok, status: res.status, data };
}

// ---------- Oturum ----------
function sessionCode() { return $("sessionCode").value.trim().toUpperCase(); }

function drawFractions() {
  const box = document.querySelector(".fractions");
  box.replaceChildren();
  box.hidden = $("question").value === "auto";
  if (box.hidden) return;
  $("question").value.split("+").forEach((value, idx) => {
    const [num, den] = value.split("/").map(Number);
    if (idx) box.append("+");
    const strip = document.createElement("span");
    strip.className = "strip-group";
    strip.setAttribute("role", "img");
    strip.setAttribute("aria-label", den + " parçadan " + num + " tanesi boyalı");
    for (let n=0; n<den; n++) {
      const segment = document.createElement("i");
      if (n < num) segment.className = "filled";
      strip.append(segment);
    }
    box.append(strip);
  });
}
drawFractions();

function clearSolution() {
  clearTimeout(state.saveTimer);
  state.saveSeq++;
  state.session = state.sessionKey = state.selectedCard = state.exerciseResult = null;
  state.dirty = false;
  renderLines([]);
  for (const name of ["imgInfo","saveState","readInfo"]) $(name).textContent = "";
  setPreview(null);
  renderDecision();
}

async function startSession(photoStatus = null) {
  const version = state.requestVersion;
  const code = sessionCode();
  const question = $("question").value;
  const r = await api("POST", "/api/session", { session_code: code, question_expr: question, photo_status: photoStatus });
  if (version !== state.requestVersion) return false;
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
$("expectedCount").oninput = () => {
  if (state.session && state.channel === "photo") linesChanged();
};

function linesChanged() {
  timingOnEdit();
  bumpVersion();
  state.dirty = true;
  renderDecision();
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(saveLines, SAVE_DEBOUNCE_MS);
}

function saveLines(readingId = null) {
  clearTimeout(state.saveTimer);
  state.saveTimer = null;
  if (!state.session) return;
  const seq = ++state.saveSeq;
  state.dirty = true;
  renderDecision();
  const task = () => persistLines(seq, readingId);
  state.queue = state.queue.then(task, task);
  return state.queue;
}

async function persistLines(seq, readingId) {
  if (seq !== state.saveSeq || !state.session) return;
  const s = state.session;
  const edit = state.requestVersion;
  const hadApproval = s.approved_version !== null;
  $("saveState").textContent = "· kaydediliyor…";
  const count = $("expectedCount");
  if (!readingId && state.channel === "photo" && !count.validity.valid) {
    $("saveState").textContent = "1 ile 99 arasında bir tam sayı girin.";
    return;
  }
  const expected = !readingId && state.channel === "photo" && count.value ? Number(count.value) : null;
  const r = await api("PUT", "/api/session/" + s.session_code + "/lines",
    { lines: currentLines(), input_channel: state.channel, version: s.version, reading_id: readingId, expected_count: expected });
  if (s !== state.session) return;
  if (r.ok) state.session = r.data;
  if (edit !== state.requestVersion || seq !== state.saveSeq) return;
  if (!r.ok) {
    $("saveState").textContent = "· kaydedilemedi";
    showBanner(r.status === 409 ? "Oturum değişti. İşlemi yeniden aktarın." : r.data.detail || "Kaydedilemedi.", "err");
    return;
  }
  state.dirty = false;
  state.selectedCard = null;
  $("saveState").textContent = "· kaydedildi";
  if (r.data.rejected_line_count) renderLines(r.data.lines);
  if (hadApproval) {
    showBanner(`Satır değişti: önceki onay düştü, yazdırma kilitlendi. Güncel sürüm ${r.data.version}; gerekçeyi ve kararı yeniden verin.`, "err");
  }
  if (r.data.rejected_line_count) {
    showBanner(`${r.data.rejected_line_count} satır işlem dışı olduğu için alınmadı.`);
  }
  renderDecision();
}

// ---------- Soru uyumu ----------
// Kural motoru sonucu SEÇİLİ soruya göre değerlendirir. Öğrencinin ilk satırındaki işlem
// başka bir soruysa (ör. listede varsayılan soru unutulmuşsa) sonuç sessizce BELİRSİZ çıkar.
// Bu yüzden uyumsuzluk açıkça gösterilir; listede karşılığı varsa tek tıkla düzeltilir.
const ADD_RE = /^\s*(\d{1,3})\s*\/\s*(\d{1,3})\s*\+\s*(\d{1,3})\s*\/\s*(\d{1,3})\s*$/;

// Defterdeki soru numarası ("1)", "2.", "a)") işlemin parçası değildir (sunucudaki strip_numbering ile aynı)
const NUMBERING_RE = /^ *(?:\( *[0-9]{1,2} *\)|[0-9]{1,2} *[).]|[0-9]{1,2}[:-](?= +[0-9(][^=]*[+×÷*xX:−-])|[a-hA-H] *[).]) *(?=[0-9(])/;

function addOperands(text) {
  const m = ADD_RE.exec(String(text || "").replace(NUMBERING_RE, "").split("=")[0]);
  return m ? [[+m[1], +m[2]], [+m[3], +m[4]]] : null;
}

function sameAddition(x, y) { // toplama sırası önemsiz: 1/4 + 1/2 ile 1/2 + 1/4 aynı soru
  const key = (o) => o.map(([n, d]) => `${n}/${d}`).sort().join("+");
  return key(x) === key(y);
}

// Toplu soru: kâğıtta birden fazla işlem varsa her biri kendi sorusuna göre teşhis edilir.
// Durum her zaman sözcükle yazılır (renk tek başına anlam taşımaz).
function renderItems(s, cfg) {
  const list = $("itemsList");
  const items = s && !state.dirty ? (s.items || []) : [];
  list.hidden = items.length < 2;
  list.replaceChildren();
  items.forEach((it, idx) => {
    const p = it.diagnosis.candidate || it.diagnosis.pattern;
    const label = p === "DOGRU" ? "Doğru" : p === "YANLIS" ? "Yanlış" : p === "BELIRSIZ" ? "Belirsiz"
      : (cfg && cfg.cards[p] ? `${p} · ${cfg.cards[p].teacher_label}` : p);
    const li = document.createElement("li");
    li.className = "item-" + p.toLowerCase();
    const head = document.createElement("strong");
    // Kâğıttaki numara başlıkta noktalamasız gösterilir: "1)" -> "1", "(2)" -> "2", "a)" -> "a"
    const number = String(it.label || "").replace(/[().:\-\s]/g, "") || String(idx + 1);
    head.textContent = it.question_expr === "desteklenmeyen tip"
      ? `Soru ${number} · Desteklenmeyen işlem türü — öğretmen değerlendirmeli`
      : `Soru ${number} · ${it.question_expr} — ${label}`;
    const lines = document.createElement("span");
    lines.className = "item-lines";
    lines.textContent = it.lines.join("  ");
    li.append(head, lines);
    if (it.diagnosis.candidate || p === "YANLIS" || p === "BELIRSIZ") {
      const note = document.createElement("span");
      note.className = "item-lines";
      note.textContent = it.diagnosis.reason;
      li.append(note);
    }
    list.append(li);
  });
}

function questionMismatch() {
  const s = state.session;
  if (!s || state.dirty || s.diagnosis.paper_question) return null;
  if (s.items && s.items.length > 1) return null; // Toplu soruda her soru kendi işlemine göre değerlendirilir
  const seen = addOperands(currentLines()[0]);
  const selected = addOperands($("question").value);
  if (!seen || !selected || sameAddition(seen, selected)) return null;
  const option = [...$("question").options].find((o) => {
    const ops = addOperands(o.value);
    return ops && sameAddition(ops, seen);
  });
  return { seen: seen.map(([n, d]) => `${n}/${d}`).join(" + "), selected: $("question").value, option };
}

function renderQuestionHint() {
  const m = questionMismatch();
  $("questionHint").hidden = !m;
  if (!m) return;
  $("questionHintText").textContent =
    `Satırdaki işlem ${m.seen}, seçili soru ${m.selected}. Kurallar seçili soruya göre değerlendirir; ` +
    (m.option ? "doğru soruyu seçin." : "bu işlem soru listesinde yok, sonuç güvenilir değil.");
  const btn = $("questionFixBtn");
  btn.hidden = !m.option;
  if (m.option) {
    btn.textContent = `Soruyu ${m.option.value} yap (satırlar korunur)`;
    btn.dataset.value = m.option.value;
  }
}

// Okunan/girilen satırları koruyarak oturumu doğru soruyla yeniden açar (fotoğraf yeniden çekilmez).
async function switchQuestion(value) {
  const s = state.session;
  if (!s || state.dirty) return;
  const lines = currentLines();
  const channel = state.channel;
  const photoStatus = s.photo_status || null;
  $("questionFixBtn").disabled = true;
  bumpVersion();
  $("question").value = value;
  drawFractions();
  showBanner("");
  state.exerciseResult = null;
  const started = await startSession(photoStatus);
  $("questionFixBtn").disabled = false;
  if (!started) return;
  state.channel = channel;
  renderLines(lines);
  await saveLines();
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
  input.maxLength = 80;
  input.setAttribute("aria-label", "İşlem satırı");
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
const panelButtons = [...document.querySelectorAll(".steps button")];
function showPanel(id, scroll = true) {
  if (id !== "s3") $("detailMode").open = false;
  const target = panelButtons.find(b => b.dataset.panel === (["s4","s5"].includes(id) ? "s3" : id));
  if (!target) return;
  for (const section of document.querySelectorAll("section[id^=panel-]")) {
    section.hidden = section.id !== "panel-"+id;
    section.classList.toggle("active", !section.hidden);
  }
  for (const button of panelButtons) {
    const active = button === target;
    button.setAttribute("aria-expanded", String(active));
    if (active) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  }
  if (id === "sStats") refreshStats();
  if (scroll) {

    target.focus({preventScroll:true});
    target.closest("nav").scrollIntoView({block:"start"});
  }
}
for (const button of panelButtons) button.onclick = () => showPanel(button.dataset.panel);
for (const button of document.querySelectorAll("[data-go]")) button.onclick = () => showPanel(button.dataset.go);
showPanel("s1", false);
$("poimonAI").onclick = () => $("photo").click();

function renderDecision() {
  const s = state.session;
  const cfg = state.config;
  if (typeof batchSync === "function") batchSync(s); // Toplu tarama sırası (batch.js) güncel kalsın
  const live = s && !state.dirty;
  $("progressAttach").hidden = !(live && s.approved_version === s.version);
  document.querySelector('[data-go="s3"]').disabled = !(live && s.lines.length);
  document.querySelector('[data-go="s4"]').disabled = !(live && s.rationale_outcome);
  for (const b of document.querySelectorAll('[data-go="s5"]')) b.hidden = !(live && s.printable);
  $("lineHint").hidden = !!s;
  $("previewEmpty").textContent = s && state.channel === "manual" ? "Elle girilen çözüm" : "Fotoğraf burada görünecek.";
  $("addLine").disabled = !s || $("lines").childElementCount >= 20;
  $("unreadable").disabled = !s || state.channel !== "photo";

  $("versionLabel").textContent = s ? String(s.version) : "—";

  // Adım 3
  const pattern = s ? (s.diagnosis.candidate || s.diagnosis.pattern) : null;
  $("patternLabel").textContent = !s ? "—"
    : s.score?.pending_review ? "Kontrol bekliyor"
    : pattern === "DOGRU" ? "Doğru" : pattern === "YANLIS" ? "Yanlış" : pattern === "BELIRSIZ" ? "Belirsiz"
    : (cfg && cfg.cards[pattern] ? `${pattern} · ${cfg.cards[pattern].teacher_label}` : pattern);
  $("engineTag").innerHTML = s && s.diagnosis.engine === "stub" ? '<span class="tag">geçici kural motoru</span>' : "";
  const paperQuestion = s?.diagnosis.paper_question;
  $("patternReason").textContent = s?.score?.pending_review ? "Önce fotoğraftaki işlemi doğrulayın." : s
    ? (paperQuestion ? "Kâğıttaki soru · " + paperQuestion + " — " : "") + (s.diagnosis.reason || "")
    : "";
  renderItems(s, cfg);
  renderQuestionHint();
  $("teacherQuestion").textContent = s ? s.teacher_question : "";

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
    const keys = Object.keys(cfg.cards);
    if (confirmed && cfg.cards[pattern]) keys.sort((a,b) => Number(b === pattern) - Number(a === pattern));
    for (const key of [...keys, "NONE"]) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "choice";
      b.textContent = key === "NONE" ? "Yaprak yok (pekiştirme / yeni soru)" : `${key} · ${cfg.cards[key].student_title}`;
      const allowed = key === "NONE" || confirmed;
      b.disabled = !live || !s.rationale_outcome || !allowed || s.approved_version !== null;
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

  // Alıştırma önerisi (A8): yalnızca onaylı K1–K8 kararında
  $("detailApproval").textContent = $("approvalState").textContent;
  $("photoCount").hidden = s?.input_channel !== "photo";
  if (!state.dirty) {
    $("expectedCount").value = s?.expected_count ?? "";
    $("expectedCount").placeholder = s?.photo_count ? String(s.photo_count) : "Sayı girin";
    $("countNotice").textContent = s?.count_warning ||
      (s?.score?.total || 0)+" soru okundu. Fotoğrafta daha fazla soru varsa sayıyı girip eksik satırları ekleyin.";
    $("countNotice").className = s?.count_warning ? "lock-text" : "hint";
  }
  renderScore(s, approved);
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
  if (s !== state.session || state.dirty) return;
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
  if (s !== state.session || state.dirty) return;
  if (r.status === 409) { state.session = r.data.session; state.exerciseResult = null; showBanner(r.data.detail, "err"); }
  else if (!r.ok) showBanner(r.data.detail || "Seçilemedi.", "err");
  else state.session = r.data;
  renderDecision();
}

async function setRationale(outcome) {
  $("quickApprove").disabled = true;
  for (const b of $("rationaleButtons").children) b.disabled = true;
  const s = state.session;
  const r = await api("POST", `/api/session/${s.session_code}/rationale`, { version: s.version, outcome });
  if (s !== state.session || state.dirty) return;
  handleDecisionResponse(r);
}

async function approve(quick = false) {
  for (const b of $("rationaleButtons").children) b.disabled = true;
  $("quickApprove").disabled = true;
  $("approveBtn").disabled = true;
  for (const b of $("cardChoices").children) b.disabled = true;
  const s = state.session;
  const r = await api("POST", `/api/session/${s.session_code}/approve`, { version: s.version, card: quick ? "NONE" : state.selectedCard, quick, reviewed: $("verifyScore").checked });
  if (s !== state.session || state.dirty) return;
  state.exerciseResult = null;
  handleDecisionResponse(r);
  if (r.ok) await timingOnApproved();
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
  if (s !== state.session || state.dirty) return;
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
let statsSeq = 0;
async function refreshStats() {
  const seq = ++statsSeq;
  try {
    const st = await (await fetch("/api/stats")).json();
    if (seq !== statsSeq) return;
    renderClass(st.analysis);
    $("statDecided").textContent = st.students_with_decision;
    $("statSheets").textContent = st.personal_sheets;
    $("statByCard").textContent = Object.entries(st.by_card).map(([k,n]) => (k === "NONE" ? "yaprak yok" : k) + " " + n).join(" · ");
    $("statChannel").textContent = `fotoğraf ${st.via_photo} · elle ${st.via_manual}`;
    $("statPhotoFailed").textContent = st.photo_failed_completed_manually;
    $("statWaiting").textContent = st.photo_failed_waiting;
  } catch { if (seq === statsSeq) $("classScore").textContent = "Sınıf verisi güncellenemedi."; }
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

// Sadece tek bir toplama zincirinin sonundaki olası eksi/eşittir karışıklığını incele.
async function checkFinalSign(data, file, version, signal, onRetry) {
  if (!file || data.status !== "ok" || data.rejected_line_count || data.lines?.length !== 1) return data;
  const compact = line => line.replace(/ *([+=/-]) */g, "$1");
  const original = compact(data.lines[0]);
  if (!/^\d+\/\d+\+\d+\/\d+=\d+\/\d+-\d+\/\d+$/.test(original)) return data;
  try {
    const detail = await shrinkToJpeg(file, true);
    if (signal?.aborted) return data;
    onRetry?.();
    const res = await fetchRetry("/api/read?request_version="+version+"&sign_check=true", {
      method:"POST", headers:{"Content-Type":"image/jpeg","X-KK-Client":"1"}, body:detail.blob, signal
    }, 0);
    if (!res.ok) return data;
    const next = await res.json();
    if (next.request_version === version && next.status === "ok" && !next.rejected_line_count &&
        next.lines?.length === 1 && compact(next.lines[0]) === original.replace("-", "=")) {
      return next;
    }
  } catch { /* İkinci okuma başarısızsa ilk satırı koru. */ }
  return data;
}

async function shrinkToJpeg(file, detail = false) {
  if (file.size > 25 * 1024 * 1024) throw new Error("Görsel çok büyük");
  const src = await decodeImage(file);
  try {
    const w = src.width, h = src.height;
    // Dar, yan çekilmiş işlem şeritleri. Normal portre sayfalarını döndürme.
    const rotate = h >= 2 * w && $("rotateStrip").checked;
    const canvas = document.createElement("canvas");
    for (const side of [MAX_SIDE, 1536, 1024]) {
      const scale = Math.min(1, side / Math.max(w, h));
      const width = Math.max(1, Math.round(w*scale)), height = Math.max(1, Math.round(h*scale));
      canvas.width = rotate ? height : width;
      canvas.height = rotate ? width : height;
      const ctx = canvas.getContext("2d");
      ctx.imageSmoothingQuality = "high";
      ctx.fillStyle = "#fff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      if (rotate) { ctx.translate(0, width); ctx.rotate(-Math.PI/2); }
      ctx.drawImage(src, 0, 0, width, height);
      if (detail) {
        // Yalnızca ikinci okuma için koyu kalem izlerinin arasındaki ton farkını aç.
        const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const d = pixels.data;
        for (let i = 0; i < d.length; i += 4) {
          const gray = (d[i] + d[i+1] + d[i+2]) / 3;
          d[i] = d[i+1] = d[i+2] = (gray - 95) * 6;
        }
        ctx.putImageData(pixels, 0, 0);
      }
      const encoded = await new Promise(res => canvas.toBlob(res, "image/jpeg", JPEG_QUALITY));
      if (!encoded) throw new Error("JPEG üretilemedi");
      if (encoded.size > 2 * 1024 * 1024) continue;
      const blob = await stripJpegMetadata(encoded);
      return { blob, width: canvas.width, height: canvas.height, originalBytes: file.size };
    }
    throw new Error("Görsel çok büyük");
  } finally { src.close?.(); }
}

// iPhone Safari, canvas'tan ürettiği JPEG'e kendi Exif (APP1) bloğunu ekler (konum yok;
// renk alanı, piksel boyutu). Sunucu Exif içeren her görseli reddettiği için üstveri
// segmentleri gönderilmeden önce silinir: APP1 (Exif/XMP), APP13 (IPTC), COM.
// Görüntü verisi, APP0 (JFIF), APP2 (renk profili) ve APP14 (Adobe) olduğu gibi kalır.
// Yapı beklenmedikse görsel değiştirilmez; sunucu kontrolü yine devrededir.
async function stripJpegMetadata(blob) {
  const src = new Uint8Array(await blob.arrayBuffer());
  if (src.length < 4 || src[0] !== 0xff || src[1] !== 0xd8) return blob;
  const parts = [src.subarray(0, 2)];
  let i = 2;
  let removed = 0;
  while (i + 4 <= src.length) {
    if (src[i] !== 0xff) return blob;
    const marker = src[i + 1];
    if (marker === 0xff) { i += 1; continue; } // dolgu baytı
    if (marker === 0xda) { // SOS: buradan sonrası görüntü verisi
      parts.push(src.subarray(i));
      return removed ? new Blob(parts, { type: "image/jpeg" }) : blob;
    }
    const len = (src[i + 2] << 8) | src[i + 3];
    if (len < 2 || i + 2 + len > src.length) return blob;
    if (marker === 0xe1 || marker === 0xed || marker === 0xfe) removed += 1;
    else parts.push(src.subarray(i, i + 2 + len));
    i += 2 + len;
  }
  return blob; // SOS bulunamadı: dokunma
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
  clearSolution();
  $("manualText").value = "";
  const stale = () => version !== state.requestVersion;
  showBanner("");
  $("poimonAI").disabled = $("photo").disabled = true;
  $("readInfo").textContent = "Görsel küçültülüyor…";
  let shrunk;
  try {
    shrunk = await shrinkToJpeg(file);
  } catch {
    $("poimonAI").disabled = $("photo").disabled = false;
    if (stale()) return;
    $("readInfo").textContent = "";
    showBanner("Bu fotoğraf tarayıcıda açılamadı (biçim desteklenmiyor olabilir). Elle girişi kullanın.", "err");
    $("manualBox").open = true;
    return;
  }
  if (stale()) {
    $("poimonAI").disabled = $("photo").disabled = false;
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
    state.photoRequest = new AbortController();
    const res = await fetchRetry(`/api/read?request_version=${version}`, {
      method: "POST",
      headers: { "Content-Type": "image/jpeg", "X-KK-Client": "1" },
      signal: state.photoRequest.signal,
      body: shrunk.blob,
    });
    if (res.status === 401) { location.href = "/pin"; return; }
    data = await res.json().catch(() => ({}));
    if (!res.ok) {
      $("poimonAI").disabled = $("photo").disabled = false;
      if (stale()) return;
      $("readInfo").textContent = "";
      showBanner(`Görsel gönderilemedi (${res.status}): ${data.detail || "bilinmeyen hata"}. Elle girişle devam edin.`, "err");
      $("manualBox").open = true;
      return;
    }
  } catch (err) {
    $("poimonAI").disabled = $("photo").disabled = false;
    if (stale()) return;
    $("readInfo").textContent = "";
    showBanner(`Sunucuya ulaşılamadı (${err && err.message ? err.message : "ağ hatası"}). Elle girişle devam edin.`, "err");
    $("manualBox").open = true;
    return;
  }
  // Geç gelen eski yanıt: öğretmen bu arada düzenleme yaptıysa ekrandaki veriyi EZME.
  if (!stale() && data.request_version === version) {
    data = await checkFinalSign(data, file, version, state.photoRequest?.signal);
  }
  $("poimonAI").disabled = $("photo").disabled = false;
  if (stale()) return;
  state.photoRequest = null;
  if (data.request_version !== version) {
    $("readInfo").textContent = "Eski okuma sonucu yok sayıldı (ekranda daha yeni düzenleme var).";
    return;
  }

  const roundTrip = Math.round(performance.now() - t0);
  const parts = [`Model: ${data.model}`, `model ${data.elapsed_ms} ms`, `toplam ${roundTrip} ms`];
  if (data.rejected_line_count) parts.push(`${data.rejected_line_count} satır filtrelendi`);
  // Modelin "matematik dışı yazı" bayrağı 30 kâğıtlık ölçümde ayırt edici çıkmadı
  // (kâğıt kodu bile açıyor). Bu yüzden yalnızca bilgi notu; bant göstermez.
  if (data.non_math_text_detected) parts.push("model: kâğıtta işlem dışı yazı olabilir");
  $("readInfo").textContent = parts.join(" · ");

  if (data.status !== "ok") {
    showBanner(STATUS_TEXT[data.status] || "Okuma tamamlanamadı.", data.status === "unreadable" ? "warn" : "err");
    $("manualBox").open = true;
  } else if (data.rejected_line_count) {
    showBanner(`${data.rejected_line_count} satır işlem olmadığı için alınmadı. Satırları görselle karşılaştırın.`);
  }

  // Yeni çözüm için oturum sürümünü sunucu belirler.
  if (!(await startSession(data.status))) return;
  if (stale()) return;
  state.channel = "photo";
  renderLines(data.status === "ok" ? data.lines || [] : []);
  timingOnRead();
  if (data.status === "ok" && data.lines?.length) {
    await saveLines(data.reading_id);
    if (!stale() && state.session?.comparison?.verification === "symbol") {
      $("readInfo").textContent = "Son işaret ilk okumada −, ikinci okumada = göründü. Fotoğrafla karşılaştırın.";
    }
    if (!stale() && !$("panel-s1").hidden) showPanel("s2");
  }
  else renderDecision();
}

// ---------- Olaylar ----------
$("photo").addEventListener("change", (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = ""; // Aynı dosya tekrar seçilebilsin
  if (!file) return;
  if (!/^[A-Z][0-9]{2}$/.test(sessionCode())) {
    showBanner("Önce A01 biçiminde bir öğrenci kodu girin.", "err");
    return;
  }
  readPhoto(file);
});

$("manualBtn").addEventListener("click", async () => {
  const lines = $("manualText").value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  if (lines.length > 20 || lines.some(line => line.length > 80)) {
    showBanner("En fazla 20 satır, her satırda en fazla 80 karakter kullanın.", "err");
    return;
  }
  if (!lines.length) { showBanner("En az bir işlem satırı girin."); return; }
  // Aynı çözüm için fotoğraf okunamadıysa bu bilgi sayaçta korunur (okunamayıp elle tamamlanan).
  const photoStatus = state.session && state.session.photo_status && state.sessionKey === `${sessionCode()}|${$("question").value}`
    ? state.session.photo_status : null;
  bumpVersion();
  clearSolution();
  $("imgInfo").textContent = "";
  showBanner("");
  $("manualBtn").disabled = true;
  const started = await startSession(photoStatus);
  $("manualBtn").disabled = false;
  if (!started) return;
  state.channel = "manual";
  renderLines(lines);
  $("readInfo").textContent = "Elle girildi.";
  const current = state.session.session_code;
  await saveLines();
  if (state.session?.session_code === current && !$("panel-s1").hidden) showPanel("s2");
});

$("addLine").addEventListener("click", () => { addLineInput().focus(); linesChanged(); });

$("unreadable").addEventListener("click", () => {
  state.session.photo_status = "unreadable";
  renderLines([]);
  linesChanged();
  $("readInfo").textContent = "Okunamadı olarak işaretlendi. Öğrencinin sözlü anlatımını elle girin.";
  $("manualBox").open = true;
  $("manualText").value = "";
  showPanel("s1");
  $("manualText").focus();
});

$("questionFixBtn").addEventListener("click", (e) => switchQuestion(e.currentTarget.dataset.value));
$("previewImg").addEventListener("click", () => togglePreviewSize());
$("previewImg").addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") { e.preventDefault(); togglePreviewSize(); }
});
$("approveBtn").addEventListener("click", () => approve());
$("quickApprove").onclick = () => approve(true);
$("verifyScore").onchange = renderDecision;
$("proposeBtn").addEventListener("click", proposeExercises);
$("defaultExerciseBtn").addEventListener("click", () => chooseExercise(null));
$("printBtn").addEventListener("click", preparePrint);

for (const id of ["sessionCode", "question"]) {
  $(id).addEventListener("input", () => {
    bumpVersion();
    drawFractions();
    clearSolution();
    $("manualText").value = "";
    showBanner("");
  });
}

$("reset").addEventListener("click", () => resetScreen());

async function resetScreen() {
  showPanel("s1");
  bumpVersion();
  const previous = state.session;
  clearSolution();
  $("manualText").value = "";
  $("manualBox").open = false;
  if (timing.active) timingStopUI("Ölçüm iptal edildi.");
  showBanner("");
  if (previous) {
    const r = await api("DELETE", "/api/session/" + previous.session_code + "?version=" + previous.version);
    if (!r.ok && r.status !== 404) showBanner("Ekran temizlendi. Sunucudaki oturum kapatılamadı.");
  }
}

// ---------- A9: Süre ölçümü ----------
const timing = { active: null, ticker: null }; // active: {paperId, channel, t0, readMs, edits}

function paperOrder(paperId) {
  const n = parseInt(paperId.slice(1), 10);
  return n % 2 === 1 ? ["photo", "manual"] : ["manual", "photo"];
}

function channelName(ch) { return ch === "photo" ? "fotoğraf" : "elle"; }

function renderPaperOrder() {
  const p = $("paperId").value.trim().toUpperCase();
  $("paperOrder").textContent = /^P(?!00)\d{2}$/.test(p)
    ? `${p} için sıra: önce ${channelName(paperOrder(p)[0])}, sonra ${channelName(paperOrder(p)[1])}.`
    : "Kâğıt numarası P01–P99 biçiminde olmalı.";
}

async function timingStart(channel) {
  const paperId = $("paperId").value.trim().toUpperCase();
  if (!/^P(?!00)\d{2}$/.test(paperId)) { renderPaperOrder(); return; }
  await resetScreen();
  timing.active = { paperId, channel, t0: performance.now(), readMs: null, edits: 0 };
  $("timeCancelBtn").hidden = false;
  $("timePhotoBtn").disabled = $("timeManualBtn").disabled = true;
  clearInterval(timing.ticker);
  timing.ticker = setInterval(() => {
    const t = timing.active;
    if (!t) return;
    $("timerState").textContent = `${t.paperId} · ${channelName(t.channel)} · ${((performance.now() - t.t0) / 1000).toFixed(1)} sn` +
      (t.readMs !== null ? ` (okuma ${(t.readMs / 1000).toFixed(1)} sn)` : "") + ` · düzeltme ${t.edits}`;
  }, 200);
  $("timerState").className = "timer running";
  if (channel === "manual") { $("manualBox").open = true; $("manualText").focus(); }
}

function timingStopUI(text) {
  clearInterval(timing.ticker);
  timing.active = null;
  $("timeCancelBtn").hidden = true;
  $("timePhotoBtn").disabled = $("timeManualBtn").disabled = false;
  $("timerState").className = "timer";
  $("timerState").textContent = text;
}

function timingOnRead() {
  const t = timing.active;
  if (t && t.channel === "photo" && t.readMs === null) t.readMs = Math.round(performance.now() - t.t0);
}

function timingOnEdit() {
  if (timing.active) timing.active.edits += 1;
}

async function timingOnApproved() {
  const t = timing.active;
  const s = state.session;
  if (!t || !s || s.approved_version !== s.version) return;
  if (t.channel !== state.channel) {
    timingStopUI(`Ölçüm iptal: ${channelName(t.channel)} yolu başlatıldı ama çözüm ${channelName(state.channel)} girildi.`);
    return;
  }
  const totalMs = Math.round(performance.now() - t.t0);
  const r = await api("POST", "/api/timing", {
    paper_id: t.paperId, session_code: s.session_code, channel: t.channel, total_ms: totalMs,
    read_ms: t.channel === "photo" ? t.readMs : null, edit_count: t.edits,
    photo_status: s.photo_status, card: s.selected_card, version: s.version,
  });
  if (timing.active !== t) return;
  if (!r.ok) { timingStopUI(`Ölçüm kaydedilemedi: ${r.data.detail || r.status}`); return; }
  const [first, second] = paperOrder(t.paperId);
  const next = t.channel === first ? `Şimdi aynı kâğıdı ${channelName(second)} işleyin.` : "Bu kâğıt tamam; sonraki kâğıda geçin.";
  timingStopUI(`Kaydedildi: ${t.paperId} · ${channelName(t.channel)} · ${(totalMs / 1000).toFixed(1)} sn. ${next}`);
  renderTimingSummary(r.data.summary);
  if (t.channel === second && t.paperId !== "P99") {
    const n = parseInt(t.paperId.slice(1), 10) + 1;
    $("paperId").value = `P${String(n).padStart(2, "0")}`;
    renderPaperOrder();
  }
}

function renderTimingSummary(sm) {
  if (!sm || !sm.rows_total) { $("timingSummary").textContent = ""; return; }
  const f = (x) => (x === null ? "—" : `${x} sn`);
  $("timingSummary").textContent =
    `Ortanca süre: fotoğraf ${f(sm.photo.median_s)} (n=${sm.photo.n}), elle ${f(sm.manual.median_s)} (n=${sm.manual.n}) · ` +
    `eşli kâğıt ${sm.paired_papers}, fotoğraf − elle ortanca ${f(sm.median_photo_minus_manual_s)} · ` +
    `okuma ortanca ${f(sm.median_read_s)} · düzeltme gereken fotoğraf ${sm.photo_runs_with_edits}`;
}

$("paperId").addEventListener("input", renderPaperOrder);
$("timePhotoBtn").addEventListener("click", () => timingStart("photo"));
$("timeManualBtn").addEventListener("click", () => timingStart("manual"));
$("timeCancelBtn").addEventListener("click", () => timingStopUI("Ölçüm iptal edildi (kaydedilmedi)."));
renderPaperOrder();
api("GET", "/api/timing/summary").then((r) => r.ok && renderTimingSummary(r.data)).catch(() => {});

// ---------- Başlangıç ----------
// ---------- Çevrimdışı bandı (A10) ----------
// Üç durum: her şey açık / internet yok (sunucu çalışıyor) / sunucuya ulaşılamıyor.
const OFFLINE_OK_TEXT = "Elle giriş ve yerel sorular kullanılabilir.";

function setNetBand(kind, text) {
  const band = $("netBand");
  band.hidden = !kind;
  band.className = "net-band" + (kind === "err" ? " err" : "");
  band.textContent = text || "";
}

let healthBusy = false;
async function checkHealth() {
  if (healthBusy || document.hidden) return;
  healthBusy = true;
  try { await updateHealth(); } finally { healthBusy = false; }
}
async function updateHealth() {
  const pill = $("health");
  let h;
  try {
    const res = await fetch("/api/health?probe=1", { cache: "no-store" });
    if (res.status === 401) { location.href = "/pin"; return; }
    h = await res.json();
  } catch {
    $("pinBox").hidden = $("resetDemo").hidden = true;
    $("pinLabel").textContent = "";
    pill.textContent = "Sunucuya ulaşılamıyor";
    pill.className = "pill off";
    setNetBand("err", "Sunucuya ulaşılamıyor. Dizüstü ile aynı ağda olduğunuzu kontrol edin; demoyu dizüstünde (localhost) sürdürebilirsiniz.");
    return;
  }
  // PIN yalnızca dizüstünün kendi ekranında görünür (sunucu loopback dışına göndermez)
  $("pinBox").hidden = $("resetDemo").hidden = !h.access_pin;
  $("pinLabel").hidden = !h.access_pin;
  $("pinLabel").textContent = h.access_pin ? `Telefon PIN: ${h.access_pin}` : "";
  if (!state.config) {  // Açılışta sunucu yoksa yapılandırmayı şimdi al
    try { const rc = await fetch("/api/config"); if (rc.ok) { state.config = await rc.json(); renderDecision(); } } catch { /* sonraki turda */ }
  }
  if (!h.vlm_configured) {
    pill.textContent = "Görsel okuma kapalı";
    pill.className = "pill off";
    setNetBand("warn", `Görsel okuma kapalı (anahtar yok). ${OFFLINE_OK_TEXT}`);
  } else if (h.internet === false) {
    pill.textContent = "Çevrimdışı · elle giriş";
    pill.className = "pill off";
    setNetBand("warn", `İnternet yok: görsel okuma ve YZ alıştırma önerisi kapalı (çevrimdışı soru havuzu kullanılır). ${OFFLINE_OK_TEXT}`);
  } else {
    pill.textContent = "Görsel okuma hazır";
    pill.className = "pill ok";
    setNetBand(null);
  }
}

// ---------- Demo sıfırlama (A10) ----------
$("resetDemo").addEventListener("click", async () => {
  if (!confirm("Tüm oturumlar ve anonim sayaç sıfırlansın mı? (Süre ölçüm kayıtları silinmez.)")) return;
  const result = await api("POST", "/api/reset");
  if (!result.ok) { showBanner(result.data.detail || "Sıfırlama başarısız.", "err"); return; }
  if (timing.active) timingStopUI("Ölçüm iptal edildi (demo sıfırlandı).");
  await resetScreen();
  $("sessionCode").value = "A01";
  $("question").selectedIndex = 0;
  drawFractions();
  refreshStats();
  showBanner("Demo sıfırlandı.");
});

(async () => {
  try {
    const rc = await fetch("/api/config");
    if (rc.ok) state.config = await rc.json();
  } catch { /* checkHealth bandı gösterir */ }
  renderDecision();
  await checkHealth();
  refreshStats();
  setInterval(checkHealth, 10000);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) $("pinBox").open = false;
    else checkHealth();
  });
  window.addEventListener("online", checkHealth);
  window.addEventListener("offline", checkHealth);
})();

// Hata ayıklama ve ölçüm için (A9): window.kk.currentLines()
window.kk = { currentLines, state };

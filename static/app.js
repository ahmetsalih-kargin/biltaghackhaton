// KâğıtKöprü AI — öğretmen ekranı (sahibi: Ahmet)
// Görsel yalnızca tarayıcı belleğinde küçültülür; canvas yeniden kodlaması EXIF/GPS bilgisini atar.
"use strict";

const MAX_SIDE = 1024;      // Uzun kenar (px)
const JPEG_QUALITY = 0.8;

const $ = (id) => document.getElementById(id);
const state = {
  requestVersion: 0,  // Her okuma isteği ve her elle düzenleme artırır; eski yanıt atılır.
  previewUrl: null,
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
  input.inputMode = "text";
  input.autocomplete = "off";
  input.addEventListener("input", () => bumpVersion()); // Düzenleme → bekleyen eski yanıt geçersiz
  const del = document.createElement("button");
  del.type = "button";
  del.textContent = "Sil";
  del.addEventListener("click", () => { li.remove(); bumpVersion(); });
  li.append(input, del);
  $("lines").append(li);
  return input;
}

function currentLines() {
  return [...$("lines").querySelectorAll("input")].map((i) => i.value.trim()).filter(Boolean);
}

// ---------- Görsel küçültme ----------
async function decodeImage(file) {
  try {
    return await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    // Yedek yol: <img> ile çöz (modern tarayıcılar EXIF yönünü uygular)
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
  renderLines(data.lines || []);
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
}

// ---------- Olaylar ----------
$("photo").addEventListener("change", (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = ""; // Aynı dosya tekrar seçilebilsin
  if (file) readPhoto(file);
});

$("manualBtn").addEventListener("click", () => {
  const lines = $("manualText").value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  if (!lines.length) return;
  bumpVersion();
  setPreview(null);
  $("imgInfo").textContent = "";
  renderLines(lines);
  $("readInfo").textContent = "Elle girildi.";
  showBanner("");
});

$("addLine").addEventListener("click", () => { bumpVersion(); addLineInput().focus(); });

$("unreadable").addEventListener("click", () => {
  bumpVersion();
  renderLines([]);
  $("readInfo").textContent = "Okunamadı olarak işaretlendi. Öğrencinin sözlü anlatımını elle girin.";
  $("manualBox").open = true;
  $("manualText").focus();
});

$("reset").addEventListener("click", () => {
  bumpVersion();
  setPreview(null);
  renderLines([]);
  $("manualText").value = "";
  $("imgInfo").textContent = "";
  $("readInfo").textContent = "";
  showBanner("");
});

// ---------- Sağlık kontrolü ----------
(async () => {
  const pill = $("health");
  try {
    const h = await (await fetch("/api/health")).json();
    pill.textContent = h.vlm_configured ? `Görsel okuma hazır · ${h.model}` : "Gemini anahtarı yok · elle giriş";
    pill.className = "pill " + (h.vlm_configured ? "ok" : "off");
  } catch {
    pill.textContent = "Sunucuya ulaşılamıyor";
    pill.className = "pill off";
  }
})();

// Hata ayıklama ve ölçüm için (A9): window.kk.currentLines()
window.kk = { currentLines, state };

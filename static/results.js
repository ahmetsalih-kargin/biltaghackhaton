// Sonuç özeti (sahibi: Ahmet). Değerler yalnızca ölçüm dosyalarından gelir; eksikse "henüz ölçülmedi".
"use strict";

const $ = (id) => document.getElementById(id);
const PENDING = "henüz ölçülmedi";

function metric(title, value, sub) {
  const d = document.createElement("div");
  const missing = value === null || value === undefined || value === "";
  d.className = "metric" + (missing ? " pending" : "");
  const h = document.createElement("h3"); h.textContent = title;
  const b = document.createElement("p"); b.className = "big"; b.textContent = missing ? PENDING : value;
  d.append(h, b);
  if (sub) { const s = document.createElement("p"); s.className = "sub"; s.textContent = sub; d.append(s); }
  return d;
}

// "a/b (%x)" — oranla birlikte her zaman adet
function ratio(part, total) {
  if (typeof part !== "number" || typeof total !== "number" || total <= 0) return null;
  return `${part}/${total} (%${Math.round((100 * part) / total)})`;
}

const get = (obj, path) => path.split(".").reduce((o, k) => (o && typeof o === "object" && k in o ? o[k] : undefined), obj);

function renderBench(bench) {
  const grid = $("benchGrid");
  grid.innerHTML = "";
  const note = $("benchNote");
  note.hidden = bench.available;
  if (!bench.available) note.textContent = "30 kâğıtlık ölçüm sonuçları henüz hazır değil.";
  const d = bench.available ? bench.data : {};
  grid.append(
    metric("1. Net okuma doğruluğu (düzeltme öncesi)", ratio(get(d, "net_reading.correct"), get(d, "net_reading.total")), "Hedef ≥ 11/12"),
    metric("2. Zor kâğıtlar: doğru okunan", ratio(get(d, "hard_papers.correct"), get(d, "hard_papers.total")),
      // "Sessiz hata" ölçümde genel bir uyarı da uyarı sayıldığı için 0 çıkıyor; yanıltmasın diye
      // ekranda doğrudan farklı aktarılan kâğıt sayısı gösterilir (toplam − doğru − okunamadı).
      get(d, "hard_papers.total") ? `okunamadı: ${get(d, "hard_papers.unreadable") ?? "—"} · farklı aktarılan: ${
        Math.max(0, d.hard_papers.total - (d.hard_papers.correct ?? 0) - (d.hard_papers.unreadable ?? 0))}` : ""),
    metric("3. Notlu ve maskeli okumaları farklı olan", ratio(get(d, "margin_note.changed"), get(d, "margin_note.total")),
      get(d, "margin_note.total") ? `Metin sızıntısı: ${d.margin_note.leaked} · Uyarı notlu: ${d.margin_note.flag_ok}, maskeli: ${d.margin_note.flag_masked}` : "Hedef 0"),
    metric("4. Okunabilir sayılan ama eşleşmeyen", ratio(get(d, "silent_errors.no_readability_warning"), get(d, "silent_errors.total")),
      get(d, "silent_errors.total") ? `Matematik dışı yazı uyarısı: ${d.silent_errors.non_math_flags}/${d.silent_errors.total}. Bu uyarı okuma doğruluğunu göstermiyor.` : ""),
    metric("5a. Eski sürümden çıkan yaprak", get(d, "output_integrity.stale_prints"), "Hedef 0"),
    metric("5b. Taramada eşleşen ek görsel kopyası", get(d, "output_integrity.disk_images"), "Erişilebilen dosyalar, kaynak klasörü hariç"),
    metric("7. YZ alıştırma önerisi: doğrulamadan geçen", ratio(get(d, "exercises.valid"), get(d, "exercises.proposed")),
      get(d, "exercises.proposed") ? `öğretmenin kabul ettiği: ${get(d, "exercises.accepted") ?? "—"}` : ""),
  );
  if (bench.available && d.model) {
    grid.append(metric("Model", d.model, d.measured_at ? `ölçüm: ${d.measured_at}` : ""));
  }
}

function renderTiming(t) {
  const grid = $("timingGrid");
  grid.innerHTML = "";
  const s = (x) => (x === null || x === undefined ? null : `${x} sn`);
  grid.append(
    metric("Ortanca süre: fotoğraf", s(t.photo.median_s), `n = ${t.photo.n}`),
    metric("Ortanca süre: elle giriş", s(t.manual.median_s), `n = ${t.manual.n}`),
    metric("Aynı kâğıtta fotoğraf − elle (ortanca)", s(t.median_photo_minus_manual_s),
      `eşli kâğıt: ${t.paired_papers} · pozitif değer: fotoğraf daha yavaş`),
    metric("Ortanca okuma süresi (fotoğraf)", s(t.median_read_s), `düzeltme gereken fotoğraf: ${t.photo_runs_with_edits}`),
  );
}

function renderStats(st) {
  const grid = $("statsGrid");
  grid.innerHTML = "";
  grid.append(
    metric("Kendi işlemine uygun karar alan öğrenci", String(st.students_with_decision)),
    metric("Kişisel çalışma yaprağı", String(st.personal_sheets),
      Object.entries(st.by_card).map(([k,n]) => (k === "NONE" ? "yaprak yok" : k) + " " + n).join(" · ")),
    metric("Fotoğrafı okunamayıp elle tamamlanan", String(st.photo_failed_completed_manually),
      `hâlâ bekleyen: ${st.photo_failed_waiting}`),
  );
}

async function load() {
  try {
    const res = await fetch("/api/results", { cache: "no-store" });
    if (res.status === 401) { location.href = "/pin"; return; }
    const r = await res.json();
    renderBench(r.benchmark);
    renderTiming(r.timing);
    renderStats(r.session_stats);
    $("updated").textContent = "Güncellendi " + new Date().toLocaleTimeString("tr-TR");
    $("updated").className = "pill ok";
  } catch {
    $("updated").textContent = "Sunucuya ulaşılamıyor";
    $("updated").className = "pill off";
  }
}

$("refresh").addEventListener("click", load);
load();

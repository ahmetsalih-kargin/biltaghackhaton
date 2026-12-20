"use strict";

function metrics(host, fields) {
  const grid = document.createElement("div");
  grid.className = "scoreGrid";
  for (const [name, value] of fields) {
    const cell = document.createElement("div");
    const number = document.createElement("strong");
    number.textContent = value;
    cell.append(number, name);
    grid.append(cell);
  }
  host.replaceChildren(grid);
}

function scoreNote(host, text) {
  const p = document.createElement("p");
  p.className = "hint";
  p.textContent = text;
  host.append(p);
}

function renderScore(s, approved) {
  const host = $("paperScore");
  const score = !state.dirty && s?.score;
  if (host.dataset.paper !== s?.paper_id) {
    $("detailMode").open = false;
    host.dataset.paper = s?.paper_id || "";
  }
  $("detailMode").hidden = !score || !s.lines.length;
  $("quickApprove").hidden = !!approved || !!s?.rationale_outcome;
  $("quickApprove").textContent = s?.comparison ? "Kontrol ettim · onayla" : "Hızlı onayla";
  $("quickApprove").disabled = (score?.points == null && !score?.pending_review) || !!approved || !!s?.rationale_outcome;
  renderComparison(s, approved);
  $("openSheet").hidden = !approved || !s.printable;
  const next = typeof batchNextIndex === "function" && approved ? batchNextIndex(batch.current) : -1;
  $("quickNext").hidden = next < 0 || batch.current < 0 || batch.items[batch.current]?.code !== s?.session_code;
  $("quickNext").onclick = () => batchOpen(next);
  if (!score || !s.lines.length) {
    host.textContent = state.dirty ? "Güncel satırlar kaydediliyor…" : "Önce bir çözüm girin.";
    return;
  }
  if (s.count_warning) {
    host.textContent = s.count_warning + " Kontrol adımında sayıyı ve satırları doğrulayın.";
    $("approveBtn").disabled = true;
    $("quickApprove").disabled = true;
    return;
  }
  if (score.pending_review) {
    host.textContent = score.total + " soru okundu. Puan için fotoğraf kontrolü bekleniyor.";
    if (score.excluded || s.rejected_line_count) scoreNote(host, "Puan dışı veya filtrelenmiş satırlar var.");
    return;
  }
  metrics(host, [[s.session_code + (approved ? " · Onaylı" : " · Taslak"),score.points == null ? "—" : score.points + "/100"],
    ["Doğru",score.correct],["Yanlış",score.wrong],["Puan dışı",score.excluded]]);
  const graded = score.correct + score.wrong;
  scoreNote(host, score.mismatch ? "Seçili soru işlemle uyuşmuyor. Puan için önce soruyu düzeltin." :
    score.partial ? `${score.total} sorudan ${graded} tanesi puanlandı: ${score.correct} doğru, ${score.wrong} yanlış. ` +
      `${score.excluded} soru puan dışı olduğu için 100 üzerinden puan verilmez ve sınıf ortalamasına girmez. ` +
      "Okuma hatasıysa satırları düzeltin; değilse ayrıntılı değerlendirmeyi kullanın." :
    score.points == null ? "Puanlanabilir soru yok. Satırları kontrol edin." :
    "Doğru sayısı / soru sayısı × 100. Puan yalnızca bütün sorular puanlanabildiğinde verilir.");
  if (s.rejected_line_count) scoreNote(host, s.rejected_line_count+" satır filtrelendi. Onaylamadan önce kontrol edin.");
}

function renderClass(a) {
  const host = $("classScore");
  if (!a) { host.textContent = "Puan verisi yok."; return; }
  metrics(host, [["Ortalama",a.average == null ? "—" : a.average.toLocaleString("tr-TR")+"/100"],
    ["Puanlı kâğıt",a.graded],["Doğru / yanlış",a.correct+" / "+a.wrong],["Puan dışı soru",a.excluded]]);
  scoreNote(host,"Her geçici kodun son onaylı kararı sayılır. Puanlı kâğıtlar eşit ağırlıklıdır. "+a.review+" kâğıtta puan dışı soru var.");
  const other = a.wrong - Object.values(a.patterns).reduce((n,v)=>n+v,0);
  const sorted = Object.entries(a.patterns).sort((x,y)=>y[1]-x[1]);
  if (other > 0) sorted.push(["Diğer işlem hataları",other]);
  for (const [key,count] of sorted) {
    const row = document.createElement("div");
    row.className = "scoreBar";
    const title = state.config?.cards[key] ? key+" · "+state.config.cards[key].teacher_label : key;
    const bar = document.createElement("progress");
    bar.max = Math.max(1,a.wrong);
    bar.value = count;
    bar.setAttribute("aria-label",title);
    row.append(title,bar,String(count));
    host.append(row);
  }
  scoreNote(host,"Çubuklar yanlış sorulardaki olası hata türlerini gösterir. Kesin tanı için öğrenci gerekçesini inceleyin.");
  renderBatchScores();
}

function renderBatchScores() {
  const host = $("batchScores");
  host.replaceChildren();
  $("reviewTools").hidden = !batch.items.length;
  if (!batch.items.length) return;
  const filtered = $("reviewOnly").checked;
  const flags = batch.items.map(reviewReason);
  const count = flags.filter(Boolean).length;
  $("reviewCount").textContent = count+" / "+batch.items.length+" kâğıt";
  const heading = document.createElement("h3");
  heading.textContent = "Mevcut tarama · "+batch.items.length+" kâğıt";
  host.append(heading);
  const points = batch.items.filter(batchApproved).map(it=>it.session.score?.points).filter(Number.isFinite);
  const avg = points.length ? (points.reduce((x,y)=>x+y,0)/points.length).toLocaleString("tr-TR",{maximumFractionDigits:1}) : "—";
  scoreNote(host,"Onaylı ortalama "+avg+" · "+points.length+" puanlı kâğıt. Taslaklar ortalamaya dahil edilmez.");
  if (filtered && !count) scoreNote(host,"Şu anda ek inceleme gereken kâğıt yok.");
  batch.items.forEach((it,i)=>{
    if (filtered && !flags[i]) return;
    const row = document.createElement("button");
    row.className = "secondary batchScore";
    row.type = "button";
    const score = it.session?.score;
    row.disabled = !it.session;
    row.textContent = (it.code || "Sayfa "+(i+1))+" · "+(score ? (batchApproved(it) ? "Onaylı" : "Taslak")+" · "+
      (it.session.count_warning ? "Soru sayısını kontrol edin" : score.pending_review ? "Kontrol bekliyor" :
        (score.partial ? "Kısmi · "+(score.correct+score.wrong)+"/"+score.total+" puanlandı" :
          score.points == null ? "Puan yok" : score.points+"/100")+" · "+score.correct+" doğru · "+score.wrong+" yanlış · "+score.excluded+" dışarıda") : BATCH_STATUS[it.state]);
    if (flags[i]) row.textContent += " · "+flags[i];
    row.onclick = () => batchOpen(i, filtered);
    host.append(row);
  });
}

// Bu önceliklendirme puanı ve öğretmen onayını değiştirmez.
function reviewReason(it) {
  if (batchApproved(it) || ["waiting","reading"].includes(it.state)) return "";
  const s = it.session;
  if (!s?.score || !s.lines.length) return "Okuma kontrolü";
  if (s.count_warning) return "Soru sayısı";
  if (s.score.pending_review && (s.score.total > 1 || s.comparison?.verification !== "match")) return "Okuma kontrolü";
  if (s.comparison && s.comparison.status !== "agree") return "Puan kontrolü";
  if (s.score.mismatch) return "Soru uyuşmuyor";
  if (it.filteredLines || s.rejected_line_count) return "Filtrelenen satır";
  if (s.score.excluded) return "Puan dışı soru";
  const types = Object.entries(s.score.patterns).filter(([,n])=>n>0);
  if (types.length > 1) return "Birden fazla hata türü";
  return types.length && types[0][1] > 1 ? "Tekrarlanan "+types[0][0] : "";
}

function renderComparison(s, approved) {
  const box = $("aiResult"), gate = $("reviewGate"), check = $("verifyScore");
  const pending = !state.dirty && s?.score?.pending_review;
  const c = !state.dirty && (s?.comparison || (pending && {status:"unavailable", rows:[]}));
  $("scoreEvidence").hidden = !c || !state.previewUrl;
  $("scoreLines").textContent = c ? s.lines.join("\n") : "";
  const revision = c ? s.paper_id+"-"+s.version : "";
  if (box.dataset.revision !== revision) check.checked = false;
  box.dataset.revision = revision;
  box.replaceChildren();
  box.hidden = !c;
  gate.hidden = !c || !!s.count_warning || (!pending && c.status === "agree") || approved || !s.lines.length;
  if (!c) return;
  const labels = {DOGRU:"Doğru",BELIRSIZ:"Belirsiz",YANLIS:"Yanlış"};
  const summary = {
    agree:"İki değerlendirme uyumlu. Fotoğraftaki sayıları yine de kontrol edin.",
    denominator_review:"Yakın okumada paydalar farklı çıktı. Fotoğraftaki işlemle karşılaştırın.",
    whole_review:"Tam kısım için fotoğrafı kontrol edin. İki okuma doğrulanamadı.",
    symbol_review:"Son işaret iki okumada farklı (− veya =). Fotoğrafla karşılaştırın.",
    disagree:"Değerlendirmeler farklı. Onaydan önce fotoğrafı ve işlemi karşılaştırın.",
    edited:"Satırlar değişti. Önceki yapay zekâ puanı kaldırıldı.",
    unavailable:"Okuma kaydı doğrulanamadı. İşlemi kontrol edin.",
    unaligned:"Öneriler sorularla eşleştirilemedi. İşlemi kontrol edin."
  };
  box.className = !pending && c.status === "agree" ? "matched" : "review";
  const title = document.createElement("strong");
  const points = n => n == null ? "puan yok" : n+"/100";
  const checks = {
    whole_added:"İkinci okumada son kesrin solunda bir tam sayı görüldü. Fotoğrafla karşılaştırın.",
    match:"İki okuma aynı. Fotoğraftaki her payı, paydayı ve tam kısmı karşılaştırın.",
    different:"İki okuma farklı. Fotoğrafla karşılaştırıp hatalı satırları düzeltin.",
    uncertain:"İkinci okumada rakamlar net değil. Satırları kontrol edin.",
    unavailable:"İkinci okuma yapılamadı. Satırları kontrol edin."
  };
  const unsupported = s.items.length > 0 && s.items.every(it => it.question_expr === "desteklenmeyen tip");
  if (s.count_warning) {
    title.textContent = "Soru sayısı doğrulanana kadar puan ve onay kapalı.";
  } else if (unsupported) {
    title.textContent = "İşlemler eksik, tanımsız veya kapsam dışında. İki ya da üç terimli kesir işlemlerini kontrol edin.";
  } else if (s.score.excluded > 0 || s.score.partial) {
    title.textContent = "Puan dışı soru var. Poimon AI ve matematik motoru toplam puan vermedi.";
  } else if (pending) {
    title.textContent = checks[c.verification] || "Fotoğraftaki rakamları kontrol edin.";
  } else {
    title.textContent = "Poimon AI önerisi · "+points(c.points)+"   /   Matematik motoru · "+points(s.score.points);
  }
  box.append(title);
  if (c.verification === "symbol" && c.status !== "symbol_review") scoreNote(box,summary.symbol_review);
  if (s.count_warning) return;
  if (unsupported) scoreNote(box,"Yapay zekâ yorumları puana dönüşmez. Öğretmen değerlendirmesi gerekir.");
  else if (!pending || c.status !== "agree") scoreNote(box,summary[c.status]);
  if (!approved && s.score?.patterns?.K3) {
    scoreNote(box,"Son kesrin solunda ayrı bir tam sayı var mı? Fotoğraftaki tam kısmı ve son işareti kontrol edin.");
  }
  c.rows.forEach((row,i)=>{
    if (row.agree && row.ai === "DOGRU") return;
    const label = s.items[i]?.label || String(i+1);
    const outside = s.items[i]?.question_expr === "desteklenmeyen tip";
    const opinion = row.ai === "YANLIS" || /^K[123]$/.test(row.ai) ? "Yanlış" : (labels[row.ai] || row.ai);
    scoreNote(box,"Soru "+label+" · AI "+(outside ? opinion : labels[row.ai] || row.ai)+
      " · Motor "+(outside ? "Kapsam dışı" : labels[row.engine] || row.engine));
  });
  if (!gate.hidden && !check.checked) {
    $("quickApprove").disabled = true;
    document.querySelector('[data-go="s4"]').disabled = true;
    $("approveBtn").disabled = true;
  }
}

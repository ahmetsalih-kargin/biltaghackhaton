"use strict";
// Kimlik bilgisi yalnız bu kapalı kapsamda. Sunucuya sadece mevcut kâğıt için GET yapılır.
(() => {
  const slot = "poimon.progress.v1";
  const dialog = $("progress"), view = $("pgView"), status = $("pgStatus");
  const titles = {K1:"Paydaları da toplama", K2:"Genişletirken payı değiştirmeme", K3:"Bir bütünü aşan toplamda bütünü unutma",
    K4:"Paydaları çıkarma", K5:"Tam kısmı atlama", K6:"Paydayı da çarpma",
    K7:"Böleni ters çevirmeme", K8:"Bir terimi atlama"};
  const labels = {skip:"Değerlendirme dışı", DOGRU:"Doğru", YANLIS:"Yanlış", ...titles};
  const bytes = new TextEncoder();
  let vault, epoch = 0, idle, busy = false;
  const random = n => crypto.getRandomValues(new Uint8Array(n));
  function pack(arr) {
    let str = "";
    for (const x of arr) str += String.fromCharCode(x);
    return btoa(str);
  }
  const unpack = str => Uint8Array.from(atob(str), c => c.charCodeAt(0));
  async function derive(password, salt) {
    const material = await crypto.subtle.importKey("raw", bytes.encode(password), "PBKDF2", false, ["deriveKey"]);
    return crypto.subtle.deriveKey({name:"PBKDF2", salt, iterations:600000, hash:"SHA-256"},
      material, {name:"AES-GCM", length:256}, false, ["encrypt","decrypt"]);
  }
  function lock() {
    epoch++;
    vault = null;
    busy = false;
    clearTimeout(idle);
    view.replaceChildren();
    status.textContent = "";
    dialog.close();
  }
  function resetIdle() {
    clearTimeout(idle);
    idle = setTimeout(lock, 180000);
  }
  for (const event of ["input","click","keydown"]) dialog.addEventListener(event, resetIdle);
  dialog.oncancel = lock;
  $("pgClose").onclick = lock;
  window.addEventListener("pagehide", lock);
  window.addEventListener("storage", e => { if (e.key === slot || e.key === null) lock(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden && dialog.open) lock(); });

  function el(parent, tag, text="", cls="") {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    parent.append(node);
    return node;
  }
  function button(parent, title, task, cls="secondary") {
    const b = el(parent,"button",title,cls);
    b.type = "button";
    b.onclick = async () => {
      if (busy) return;
      const token = epoch;
      busy = true;
      view.inert = true;
      status.textContent = "";
      try { await task(); }
      catch (error) {
        if (epoch === token) status.textContent = error instanceof Notice ? error.message :
          "İşlem tamamlanamadı. Tarayıcı depolama iznini ve boş alanı kontrol edin.";
      } finally {
        if (epoch === token) { busy = false; view.inert = false; }
      }
    };
    return b;
  }
  class Notice extends Error {}
  function field(parent,title,type) {
    const input = el(el(parent,"label",title),"input");
    input.type = type;
    input.autocomplete = "off";
    input.spellcheck = false;
    input.setAttribute("autocorrect","off");
    return input;
  }
  // Kilit içinde önceki şifreli kopyayı karşılaştır. Eski bir sekme yeni veriyi ezemez.
  async function persist(v, people) {
    const iv = random(12);
    const data = await crypto.subtle.encrypt({name:"AES-GCM",iv}, v.key, bytes.encode(JSON.stringify(people)));
    const next = JSON.stringify({salt:pack(v.salt),iv:pack(iv),data:pack(new Uint8Array(data))});
    await navigator.locks.request(slot, () => {
      if (v !== vault) return;
      if (localStorage.getItem(slot) !== v.raw) throw new Notice("Kayıt değişti. Kilitleyip tekrar açın.");
      localStorage.setItem(slot,next);
      Object.assign(v,{people,raw:next});
    });
    return v === vault;
  }
  function open() {
    lock();
    dialog.showModal();
    view.inert = false;
    resetIdle();
    const token = epoch;
    let raw;
    try {
      if (!isSecureContext || !crypto.subtle || !navigator.locks) throw Error();
      raw = localStorage.getItem(slot);
    } catch {
      el(view,"p","Şifreli takip için öğretmen bilgisayarında localhost veya HTTPS ve tarayıcı depolama izni gerekir. Anonim kullanıma devam edebilirsiniz.");
      return;
    }
    const box = el(view,"div","","pgBox");
    el(box,"strong",raw ? "Yerel kayıtları aç" : "Bu tarayıcıda şifreli takip başlat");
    el(box,"p","İsimler ve gelişim geçmişi bu tarayıcıda şifreli kalır. Takip açmadan da çalışabilirsiniz. Fotoğrafta isim ve kişisel bilgi bırakmayın.");
    el(box,"p","Aynı adres ve tarayıcı profilini kullanın. Parola kaybolursa veya site verileri silinirse geçmiş kurtarılamaz. Demo sıfırlama bu kayıtları silmez.");
    const pw = field(view,"Öğretmen parolası","password");
    const again = raw ? null : field(view,"Parolayı tekrarlayın · en az 12 karakter","password");
    button(view,raw ? "Kilidi aç" : "Şifreli kayıt oluştur",async () => {
      if (again && (pw.value.trim().length < 12 || pw.value !== again.value))
        throw new Notice("En az 12 karakter kullanın ve aynı parolayı tekrar girin.");
      let key, salt, people = [];
      try {
        const stored = raw && JSON.parse(raw);
        salt = stored ? unpack(stored.salt) : random(16);
        key = await derive(pw.value,salt);
        if (stored) {
          const decoded = await crypto.subtle.decrypt({name:"AES-GCM",iv:unpack(stored.iv)},key,unpack(stored.data));
          people = JSON.parse(new TextDecoder().decode(decoded));
        }
      } catch {
        pw.value = "";
        throw new Notice("Parola yanlış veya kayıt bozuk. Veriler değiştirilmedi.");
      }
      if (epoch !== token) return;
      const v = vault = {people,raw,key,salt};
      if (raw || await persist(v,people)) draw();
    },"");
    pw.focus();
  }

  // Yalnızca ilgili iki kesirli soru tiplerini paydada say.
  function eligible(expr) {
    const m = /^(\d+)\/(\d+)\+(\d+)\/(\d+)$/.exec(expr.replace(/\s/g,""));
    if (!m) return [];
    const [,a,b,c,d] = m.map(Number);
    if (!b || !d || (b%d && d%b)) return [];
    return ["K1", ...(b!==d ? ["K2"] : []), ...(a*d+c*b>b*d ? ["K3"] : [])];
  }
  function timeline(parent,history) {
    const details = el(parent,"details");
    el(details,"summary","Haftalık ve aylık görünüm");
    const period = el(el(details,"label","Dönem"),"select");
    period.add(new Option("Haftalık","week"));
    period.add(new Option("Aylık","month"));
    const chart = el(details,"div");
    function plot() {
      chart.replaceChildren();
      const groups = new Map();
      for (const h of history) {
        const d = new Date(h.date);
        if (period.value==="week") d.setDate(d.getDate()-(d.getDay()+6)%7);
        const label = period.value==="week" ? d.toLocaleDateString("tr-TR")+" haftası" :
          d.toLocaleDateString("tr-TR",{month:"long",year:"numeric"});
        if (!groups.has(label)) groups.set(label,[]);
        groups.get(label).push(...h.rows);
      }
      for (const [label,rows] of [...groups].reverse()) {
        const count = rows.filter(x=>x.result==="DOGRU").length;
        el(chart,"p",label+" · "+count+"/"+rows.length+" doğru");
        const bar = el(chart,"progress");
        bar.max = rows.length;
        bar.value = count;
        bar.setAttribute("aria-label",label+" doğru oranı");
      }
    }
    period.onchange = plot;
    plot();
  }
  function report(person) {
    const rows = person.history.flatMap(h => h.rows);
    const box = el(view,"section","","pgBox pgReport");
    el(box,"h3",person.name);
    el(box,"p",person.history.length+" çalışma · "+rows.length+" değerlendirilen soru · "+rows.filter(x=>x.result==="DOGRU").length+" doğru");
    for (const [key,title] of Object.entries(titles)) {
      const sets = person.history.map(h=>h.rows.filter(x=>x.topics.includes(key))).filter(x=>x.length);
      const all = sets.flat();
      const hits = set => set.filter(x=>x.result===key).length;
      const stat = el(box,"div","","pgStat");
      el(stat,"strong",key+" · "+title);
      el(stat,"p",all.length ? hits(all)+" / "+all.length+" ilgili soruda gözlendi" : "Henüz ilgili soru yok.");
      if (all.length) {
        const bar = el(stat,"progress");
        bar.max = all.length;
        bar.value = hits(all);
        bar.setAttribute("aria-label",title);
      }
      // Bir çalışmayı iki karşılaştırma dönemine bölme.
      let split = 0, offset = 0;
      for (const set of sets) {
        offset += set.length;
        if (Math.min(10,offset,all.length-offset) >= Math.min(10,split,all.length-split)) split = offset;
      }
      const n = Math.min(10,split,all.length-split);
      if (n<3) {
        el(stat,"p","Karşılaştırma için farklı çalışmalardan en az üçer ilgili soru gerekli.");
        continue;
      }
      const before = hits(all.slice(split-n,split)), now = hits(all.slice(-n));
      const trend = !now ? "Son grupta gözlenmedi" : now<before ? "Azaldı" : now>before ? "Arttı" : "Aynı sıklıkta";
      el(stat,"p","Önceki "+n+" soruda "+before+" → son "+n+" soruda "+now+" · "+trend);
      if (now) el(stat,"small","Öneri · "+key+" çalışma yaprağıyla tekrar edin.");
    }
    el(box,"small","Kayıt sırasına göre eşit büyüklükte iki grup karşılaştırılır. Son grupta hata görülmemesi kalıcı öğrenmeyi kanıtlamaz.");
    timeline(view,person.history);
    if (rows.length) button(view,"İsimsiz rapor yazdır / PDF",()=>window.print());
    const log = el(view,"details");
    el(log,"summary","Çalışma geçmişi ("+person.history.length+")");
    for (const h of [...person.history].reverse()) {
      const row = el(log,"div","","pgRow");
      el(row,"p",new Date(h.date).toLocaleString("tr-TR")+" · "+h.rows.map(x=>x.result==="DOGRU"?"Doğru":x.result==="YANLIS"?"Yanlış":x.result).join(", "));
      if (h.note) el(row,"p",h.note);
      button(row,"Kaydı sil",async () => {
        if (!confirm("Bu çalışma geçmişten silinsin mi?")) return;
        await change(person,{...person, history:person.history.filter(x=>x!==h)});
      },"ghost pgDelete");
    }
    button(log,"Öğrenciyi ve geçmişini sil",async () => {
      if (confirm("Seçili öğrenci ve tüm çalışmaları kalıcı olarak silinsin mi?")) await change(person,null);
    },"ghost pgDelete");
  }
  async function change(person,next) {
    const v = vault;
    const people = v.people.map(p=>p===person ? next : p).filter(Boolean);
    if (await persist(v,people)) draw(next?.id);
  }
  function review(person,s) {
    const v = vault;
    const existing = v.people.find(p=>p.history.some(h=>h.id===s.paper_id));
    if (existing && existing!==person) {
      el(view,"p","Bu çalışma başka bir profilde kayıtlı. Taşımak için önce eski kaydı silin.");
      return;
    }
    const old = person.history.find(h=>h.id===s.paper_id);
    const box = el(view,"section","","pgBox");
    el(box,"h3",s.session_code+" · "+person.name);
    if (old && old.version!==s.version) el(box,"p","Geçmişte eski sürüm var. Sonuçları doğrulayıp bu çalışmayı güncelleyin.");
    el(box,"p","Her sorunun sonucunu kontrol edin. Belirsiz ve kapsam dışı sorular varsayılan olarak sayılmaz.");
    const items = s.items.length ? s.items : [{question_expr:s.diagnosis.paper_question || s.question_expr,diagnosis:s.diagnosis,lines:s.lines}];
    const choices = items.map((item,i)=>{
      const topics = item.diagnosis.arithmetic ? ["YANLIS", ...(item.diagnosis.topics || [])] : eligible(item.question_expr);
      const label = el(box,"label",(item.label || (i+1)+".")+" "+item.lines.join(" "));
      const select = el(label,"select");
      const previous = old?.rows.find(x=>x.index===i);
      const result = old?.version===s.version ? previous?.result : (item.diagnosis.candidate || item.diagnosis.pattern);
      for (const code of topics.length ? ["skip","DOGRU",...topics] : ["skip"]) {
        select.add(new Option(labels[code],code,false,code===result));
      }
      return {topics,select,index:i};
    });
    const note = field(box,"Öğretmen gözlemi · isteğe bağlı","text");
    note.maxLength = 240;
    note.value = old?.note || "";
    const check = field(box,"Öğrenciyi ve soru sonuçlarını doğruladım","checkbox");
    button(box,old ? "Bu çalışmayı güncelle" : "Çalışmayı kaydet",async () => {
      const rows = choices.map(({topics,select,index})=>({topics,result:select.value,index})).filter(x=>x.result!=="skip");
      if (!check.checked || !rows.length) throw new Notice("Öğrenciyi doğrulayın ve en az bir geçerli soru seçin.");
      const res = await api("GET","/api/session/"+s.session_code);
      if (vault!==v) return;
      if (!res.ok || state.dirty || state.session!==s || res.data.paper_id!==s.paper_id ||
          res.data.version!==s.version || res.data.approved_version!==s.version || res.data.selected_card!==s.selected_card)
        throw new Notice("Güncel onay doğrulanamadı. Kâğıdı yeniden açın ve onayı kontrol edin.");
      const entry = {id:s.paper_id,version:s.version,date:old?.date || Date.now(),rows,note:note.value.trim()};
      const history = old ? person.history.map(h=>h===old ? entry : h) : [...person.history,entry];
      await change(person,{...person,history});
      if (v===vault) status.textContent = "Gelişim kaydı bu tarayıcıya kaydedildi.";
    },"");
    box.addEventListener("change",e=>{ if (e.target!==check) check.checked=false; });
  }

  function draw(id) {
    const v = vault;
    view.replaceChildren();
    status.textContent = "";
    const list = el(el(view,"label","Öğrenci"),"select");
    list.add(new Option("Profil seçin",""));
    for (const p of v.people) list.add(new Option(p.name,p.id));
    list.value = id || "";
    list.onchange = () => draw(list.value);
    const add = el(view,"details");
    add.open = !v.people.length;
    el(add,"summary","Yeni öğrenci ekle");
    const name = field(add,"Ad soyad veya takma ad","text");
    name.maxLength = 80;
    button(add,"Profil oluştur",async ()=>{
      const value = name.value.trim().replace(/\s+/g," ").normalize();
      if (!value || v.people.some(p=>p.name.toLocaleLowerCase("tr-TR")===value.toLocaleLowerCase("tr-TR")))
        throw new Notice("Farklı bir ad veya ayırt edici bir takma ad girin.");
      const p = {id:crypto.randomUUID(),name:value,history:[]};
      if (await persist(v,[...v.people,p])) draw(p.id);
    });
    const person = v.people.find(p=>p.id===id);
    if (!person) {
      if (v.people.length) {
        const box = el(view,"section","","pgBox");
        el(box,"h3","Tüm profiller · "+v.people.length+" öğrenci");
        const rows = v.people.flatMap(p=>p.history.flatMap(h=>h.rows));
        for (const [key,title] of Object.entries(titles)) {
          const relevant = rows.filter(x=>x.topics.includes(key));
          if (relevant.length) el(box,"p",title+" · "+relevant.filter(x=>x.result===key).length+"/"+relevant.length+" ilgili soru");
        }
      }
      return;
    }
    const s = state.session;
    if (s?.paper_id && !state.dirty && s.approved_version===s.version) review(person,s);
    else el(view,"p","Yeni çalışma kaydetmek için önce öğretmen ekranında kararı onaylayın.");
    report(person);
  }
  $("progressOpen").onclick = open;
  $("progressAttach").onclick = open;
})();

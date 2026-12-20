# Poimon (KâğıtKöprü AI)

**Her öğrenciye kendi kâğıdında destek.** Arayüz, `static/brand/` içindeki Poimon görsel kimliğini (logo, simge, renkler, ikonlar) kullanır. DM Sans yazı tipi pakette yoktur; yüklü değilse sistem yazı tipi kullanılır.

Öğrencinin kâğıttaki kesir toplama çözümünü, öğretmen onayıyla aynı gün kişisel bir çalışma yaprağına dönüştüren prototip. BİLTAG Hackathon 2026 ("Eğitim Eşitliğinde Yapay Zekâ") için etkinlik sırasında geliştirilmektedir.

**İlke:** Model satırları okur, kurallar (`fractions.Fraction`) hesaplar, öğretmen onaylar.

## Fotoğraftan çift değerlendirme

Varsayılan mod fotoğraftaki işlemi esas alır. Elle girişte yalnız ara adım veya yanıt girilecekse soru ayrıca seçilebilir. Fotoğrafta soru görünmüyorsa satırları öğretmen düzeltir.

Gemini tek çağrıda hem satırları aktarır hem de her soruya 0 veya 100 önerir. Eksik ya da belirsiz yanıt puan dışıdır. Python aynı satırları kendi kurallarıyla değerlendirir. Puan veya örüntü farklıysa, eşleştirme yapılamazsa ya da satırlar değiştirilirse öğretmen karşılaştırması gerekir. Sınıf hesabına yalnız öğretmenin onayladığı motor puanı girer. Aynı okuma hatası iki değerlendirmeyi de etkileyebilir. Fotoğrafla karşılaştırma bu nedenle önemlidir.

## Hızlı değerlendirme

**Çözüm → Kontrol → Sonuçlar** yolunda öğretmen satırları kontrol edip gerekçe seçmeden **Hızlı onayla** düğmesini kullanabilir. Belirsiz, eksik, desteklenmeyen ve seçili soruyla uyuşmayan sonuçlar puan dışıdır. Puan yalnızca kâğıttaki bütün sorular DOGRU veya K1–K3 olarak puanlanabildiğinde verilir: 8 doğru, 2 yanlış için 80/100. Puan dışı soru varsa (örneğin 8 doğru, 2 yanlış, 2 belirsiz) 100 üzerinden puan verilmez; ekranda "12 sorudan 10 tanesi puanlandı" yazar, hızlı onay kapanır ve kâğıt sınıf ortalamasına girmez. Puan dışı soruyu paydadan düşmek 1 doğru + 5 desteklenmeyen soruya 100 verirdi; 0 saymak da sistemin okuyamadığı doğru cevabı cezalandırırdı. Okuma hatasıysa öğretmen satırı düzeltir ve puan çıkar; değilse ayrıntılı değerlendirme kullanılır. Hata türleri olası örüntülerdir. Kişisel yaprak için detaylı inceleme ve gerekçe doğrulaması gerekir.

**Sınıf analizi** aynı sunucudaki geçici kodların son onaylı puanlarının aritmetik ortalamasını gösterir. Her öğrenci için farklı kod kullanın. Kod tekrar kullanılırsa önceki kararı değiştirir. Tarama listesinin kendi ortalaması ayrıca gösterilir. Puanlar öğrenci ismi içermez. Farklı sınıfları aynı oturumda karıştırmayın.

## Mimari

```mermaid
flowchart LR
    A["Öğrenci kâğıdı<br/>(cihazsız çözüm)"] --> B["1 · Fotoğraf<br/>(tarayıcıda küçültülür, üstveri silinir)<br/>veya elle giriş"]
    B --> C["Gemini 3.1 Flash-Lite<br/>satırlar ve ayrı puan önerileri"]
    C --> D["İzinli karakter filtresi<br/>(kenar notu satıra girmez)"]
    D --> E["2 · Yan yana denetim<br/>düzenleme → sürüm +1, onay düşer"]
    E --> F["Kural motoru (Fraction)<br/>K1 / K2 / K3 / Doğru / Belirsiz"]
    F --> Q["3 · Karşılaştırma ve taslak puan"]
    C --> Q
    Q --> S["Hızlı onay ve sınıf analizi"]
    Q --> G["İsteğe bağlı sözlü gerekçe"]
    G --> H["4 · Öğretmen onayı<br/>(eski sürüm → 409)"]
    H --> I["Üret → Doğrula<br/>Gemini önerir, kurallar eler,<br/>cevabı Fraction hesaplar"]
    I --> J["5 · A4 kesir şeritli yaprak<br/>+ öğretmen anahtarı + tahta modu"]
```

- **Öğretmen onayı** puan ve kişisel çalışma yaprağı için zorunludur. Modelin puan önerisi matematik motorunun sonucunu değiştirmez.
- **Veri:** Ham görsel diske ve loga yazılmaz; oturumlar bellekte ve anonimdir (kod: harf + 2 rakam).
- **İsteğe bağlı öğrenci gelişimi** için öğretmen bilgisayarında aynı tarayıcı profiliyle aynı localhost adresini veya HTTPS kullanın. Telefonun düz HTTP bağlantısında yalnız anonim akış çalışır. Öğretmen onayından sonra “Gelişime kaydet” ile profili ve soru sonuçlarını doğrulayın. Değerlendirme dışı sorular sayılmaz. Tekrar kaydetmek aynı çalışmayı günceller. Sonradan değişen kâğıtlar için yeniden onaylayıp kaydı güncelleyin. Geçmiş bağımsız bir öğretmen kaydıdır.
- İsim, gözlem ve soru bazlı sonuçlar yalnız tarayıcının yerel deposunda AES-GCM ile şifrelenir. Parola saklanmaz (PBKDF2-SHA256, 600.000 tur). Fotoğrafa ve işlem alanına isim yazmayın. Gelişim penceresi kapanınca, sekme gizlenince veya üç dakika işlem yapılmayınca kilitlenir. Parola kurtarma ve cihazlar arasında eşitleme yoktur. Geçmişten çalışma veya profil silinebilir. Demo sıfırlama geçmişi korur, site verilerini temizlemek tüm profilleri siler. Ortak bilgisayarda ayrı öğretmen profili kullanın.
- K1 için desteklenen toplamlar, K2 için farklı paydalar, K3 için bir bütünü aşan toplamlar sayılır. Farklı çalışma gruplarında 3–10 ilgili soru karşılaştırılır. Bu bir gözlem özetidir. Tarayıcı testi için Playwright ve Chrome ile `python -m eval.progress_browser` çalıştırın.
- **İnternet yoksa:** Elle giriş, onay kilidi, çalışma yaprağı ve tahta modu çalışmaya devam eder.
- **Toplu soru (bir kâğıtta birden fazla işlem):** Satırlar sorulara bölünür ve her soru kendi işlemine göre ayrı teşhis edilir; 3. adımda soru başına sonuç görünür. Genel öneri en sık hata örüntüsüdür, eşitlikte BELİRSİZ (karar öğretmende). Numarasız yeni soru için önceki işlem bitmiş olmalı ve yeni işlem listede bulunmalıdır. Sonraki sorular numaralıysa ilk işlem liste dışında da olsa korunur. Tek numaralı işlem kendi ifadesine göre değerlendirilir. Gerekçe, onay ve yaprak öğrenci başına tektir. Numaralı sorular ("1)", "2.", "a)") her zaman ayrı soru sayılır ve listedeki 4 soruyla sınırlı değildir; desteklenmeyen tipler (çıkarma, çarpma, bölme, üç terimli toplama, tam sayılı kesirlerle işlem) "desteklenmiyor" diye işaretlenir, teşhis uydurulmaz. *Çok sorulu kâğıtlarda okuma doğruluğu ölçülmedi; 19 Aralık'taki 8 kurmaca defter sayfası denemesinde toplama satırlarının 32/36'sı doğru okundu, yanlışlar sessizdi (ölçüm değil, deneme).*
- **Gemini talimatı 20 Aralık'ta güncellendi** (soru numaraları, işlem işaretleri ve boş sonuçlar korunur). `/results` ekranındaki 30 kâğıtlık ölçüm (R11) **önceki talimatla** yapıldı; yeni talimatla 30 kâğıt yeniden ölçülmedi. Rabia'nın yeni talimatla 8 fotoğraflık denemesi: metin uyumu %85,4, soru bazlı teşhis uyumu %89,6 (deneme, R11 ile karşılaştırılmaz).
- **Toplu tarama (deneme, dal `toplu-tarama`):** 1. adımdaki "Toplu tarama" bölümünden okulun tarayıcısının kaydettiği birden çok JPEG/PNG sayfa birlikte seçilir; sayfalar dakikada en fazla 12 okumayla sırayla okunur ve geçici kod alır (T01, T02…). Bir inceleme sırası oluşur; öğretmen her kâğıdı açıp mevcut akışla tek tek onaylar (karar otomatik değildir). Görseller yalnızca tarayıcı belleğinde tutulur; tarayıcının bilgisayara kaydettiği dosyaları öğretmen siler. Önizlemeye dokununca görsel tam boyuta büyür. Gerekçe ve yol haritası: [`demo/YOL_HARITASI.md`](demo/YOL_HARITASI.md).
- **Soru uyumu:** Kurallar sonucu seçili soruya göre değerlendirir. Öğrencinin ilk satırındaki işlem seçili soruyla uyuşmuyorsa 3. adımda uyarı çıkar; işlem listedeyse "Soruyu … yap" düğmesi okunan satırları koruyarak oturumu doğru soruyla yeniden açar (fotoğraf yeniden çekilmez).

Sahne akışı, kontrol listesi ve yedek plan: [`demo/DEMO.md`](demo/DEMO.md). Örnek yapraklar: [`demo/pdf/`](demo/pdf/). Slayt için mimari şema: [`demo/mimari.svg`](demo/mimari.svg) / `demo/mimari.png`. Yedek demo videosu (çevrimdışı akış): [`demo/video/`](demo/video/).

## Kurulum (Windows, PowerShell)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env   # sonra .env içine GEMINI_API_KEY yazın
```

## Çalıştırma

```powershell
.\start.ps1
```

`start.ps1` sunucuyu `--host 0.0.0.0 --timeout-keep-alive 75` ile başlatır ve telefondan açılacak adresi yazar. Uzun keep-alive süresi gerekli: iPhone kamerası açıkken Safari bekleyen bağlantıyı tutar; sunucu bunu varsayılan 5 sn'de kapatırsa fotoğraf yüklemesi "Load failed" hatası verir. İstemci ayrıca ağ hatasında yüklemeyi bir kez yeniden dener.

- Dizüstünde: `http://localhost:8000`
- Telefondan: `http://<dizüstünün-IP-adresi>:8000` (IP için `ipconfig`). Windows Güvenlik Duvarı ilk açılışta izin isteyebilir; yalnızca **Özel ağ** için izin verin.

**Doğrulanmış ağ düzeni (19 Aralık):** iPhone'da *Kişisel Erişim Noktası* açılır, dizüstü bu ağa bağlanır (adres genelde `172.20.10.x`). Windows ağı **Özel** tanımalıdır; güvenlik duvarı kuralı port 8000'i yalnızca özel ağda ve aynı alt ağdan açar, ortak ağlarda (ör. etkinlik Wi-Fi'si) kapalı tutar. Dizüstünün kendi Mobil Etkin Noktası bu makinede telefona IP adresi veremedi; kullanılmıyor.

**iPhone fotoğrafı:** Safari, canvas'tan ürettiği JPEG'e kendi Exif bloğunu ekler (konum yok). Sunucu Exif içeren her görseli reddettiği için istemci gönderimden önce APP1 (Exif/XMP), APP13 (IPTC) ve yorum bloklarını siler (`stripJpegMetadata`); sunucudaki ret ikinci katman olarak kalır.

## İnternet kesilirse (sahne gösterisi)

Sunucu dizüstünde çalıştığı için **internet kesildiğinde dizüstündeki tarayıcıda (localhost) uygulama çalışmaya devam eder**:
- Üstte sarı bant çıkar: görsel okuma ve YZ önerisi kapalı; elle giriş, onay kilidi, çalışma yaprağı ve tahta modu çalışır.
- Fotoğraf okuma ve alıştırma önerisi zaman aşımı beklemeden hemen elle girişe / çevrimdışı soru havuzuna düşer.
- Telefon dizüstüne ulaşamazsa kırmızı bant çıkar ("Sunucuya ulaşılamıyor"). Hotspot telefondan geliyorsa, hotspot kapanınca telefon–dizüstü bağlantısı da kopar; bu durumda gösteriyi dizüstünde sürdürün.
- Demo öncesi sağ üstteki **"Demoyu sıfırla"** tüm oturumları ve anonim sayacı temizler (süre ölçüm kayıtları silinmez).

## Uç noktalar

| Yol | Açıklama |
| :--- | :--- |
| `GET /api/health?probe=1` | Gemini anahtarı tanımlı mı, hangi model, hangi satır filtresi; `probe=1` ile Gemini sunucusuna TCP yoklaması (API çağrısı yok, kota harcamaz, 10 sn önbellek). |
| `GET /results`, `GET /api/results` | **Sonuç özeti ekranı:** `eval/summary.json` (Rabia, plan §12.1), `eval/timing.csv` ve anonim sayaç. Ölçülmemiş her değer "henüz ölçülmedi" görünür. |
| `POST /api/read?request_version=N` | Ham gövde `image/jpeg` veya `image/png`, en fazla 2 MB (aşarsa 413). Görsel yalnızca bellekte işlenir. |
| `GET /api/config` | Soru ailesi, 4 hazır gerekçe, kart başlıkları. |
| `POST /api/session` | `{session_code: "A07", question_expr}` ile oturum açar (kod: harf + 2 rakam; isim yazılamaz). |
| `PUT /api/session/{code}/lines` | Satırları kaydeder: **sürüm +1, gerekçe/kart/onay düşer**, teşhis yeniden hesaplanır. |
| `POST /api/session/{code}/rationale` | `{version, outcome}` — eski sürümse **409**. |
| `POST /api/session/{code}/approve` | `{version, card, quick}` · Hızlı onay için `quick=true` ve `card="NONE"` gönderilir. Eski sürüm 409 döndürür. K1–K3 için doğrulanmış gerekçe gerekir. |
| `GET /api/session/{code}/print?version=N` | Güncel ve onaylı sürüm değilse **409** (yazdırma kilidi). |
| `DELETE /api/session/{code}`, `POST /api/reset` | Oturum kapatma / demo sıfırlama (yalnızca bellek). |
| `POST /api/session/{code}/exercises` | **Üret → Doğrula:** `{version}` — onaylı K1–K3 kararında Gemini alıştırma önerir; kurallar doğrular (kat payda, sade kesir, ≤12, kart hedefi, nötr metin, bağlam-sayı uyumu, öğrencinin kendi sorusu değil); cevabı Fraction hesaplar. Anahtar/kota/bağlantı yoksa `question_bank.json` veya kurallardan deterministik üretim. Model çalışırken satır değiştiyse öneriler atılır (409). |
| `POST /api/session/{code}/exercise-choice` | `{version, index}` — seçilen öneri yapraktaki "Şimdi kendin dene" bölümüne ve öğretmen anahtarına yerleşir; `index: null` varsayılana döner. |
| `POST /api/timing`, `GET /api/timing/summary` | **A9 süre ölçümü:** Öğretmen ekranındaki "Ölçüm modu"ndan. Tek numaralı kâğıt önce fotoğraf, çift numaralı önce elle (dönüşümlü). "Başlat"tan karar onayına kadar süre, fotoğrafta okuma süresi ve düzeltme sayısı `eval/timing.csv`'ye yazılır (görsel, satır veya isim yok). Özet: yol başına ortanca, eşli kâğıtta fotoğraf − elle farkı. |
| `GET /api/stats` | Anonim eşit erişim sayacı: karar alan öğrenci, kart dağılımı, giriş yolu, fotoğrafı okunamayıp elle tamamlanan / bekleyen. |
| `GET /sheet?code=A07&version=N&view=student\|teacher\|board` | Çalışma yaprağı: tek sayfa A4 öğrenci sayfası, ayrı öğretmen anahtarı, tahta modu. Her açılışta ve yazdırmadan hemen önce kilit yeniden kontrol edilir. |

`status` değerleri: `ok`, `unreadable`, `quota` (429), `unavailable`, `not_configured`. Son dördünde arayüz elle girişe yönlendirir.

## Dosya sahipliği (plan §8)

- **Ahmet:** `app/main.py`, `app/schemas.py`, `app/session_store.py`, `app/timing.py`, `app/netcheck.py`, `app/results.py`, `app/access.py`, `demo/*`, `eval/timing.csv`, `app/vlm_reader.py`, `app/engine_bridge.py`, `app/exercise_gen.py`, `app/cards_data.py`, `static/*`, `README.md`
- **Rabia:** `app/fraction_engine.py`, `app/security_guard.py`, `app/question_bank.json`, `tests/*`, `eval/*` (`eval/timing.csv` hariç), `docs/*`

`app/engine_bridge.py`, Rabia'nın fonksiyonları yazılana kadar aynı imzalı geçici sürümleri kullanır. Gerçek fonksiyon eklendiğinde otomatik olarak ona geçer. Geçici `diagnose` teşhis uydurmaz: her zaman `BELIRSIZ` döner ve kartı öğretmen seçer. Rabia `app/fraction_engine.py` içine `diagnose(question_expr, lines)` yazdığında (plan §8.2) gerçek teşhis devreye girer.

## Yerel ağ güvenliği (`app/access.py`)

- **Telefon PIN'i:** Dizüstünün kendisi dışındaki her cihaz önce 6 haneli PIN girer (`/pin`). PIN, dizüstü ekranının sağ üstünde ve sunucu konsolunda görünür; `.env` içindeki `ACCESS_PIN` ile sabitlenir. Çerez HttpOnly + SameSite=Strict. Hatalı deneme: IP başına 5, toplam 30 / 5 dakika.
- **CSRF:** Durum değiştiren her API isteği `X-KK-Client: 1` başlığı ister; başka bir web sitesi tarayıcı üzerinden demoyu sıfırlayamaz.
- **DNS rebinding:** Host başlığı yalnızca `localhost` veya IP adresi olabilir.
- **Önbellek:** `/api` yanıtları `no-store`: öğrenci satırları tarayıcının diskine yazılmaz.
- **Kota koruması:** Aynı anda en fazla 2, dakikada en fazla `GEMINI_MAX_PER_MIN` model çağrısı; aşılırsa beklemeden elle giriş / çevrimdışı yola düşülür.
- **Entegrasyon güvencesi:** Rabia'nın fonksiyonları hata fırlatsa da sunucu çökmez; doğrulama ve cevap hesabında geçici kurallar ikinci güvence olarak her zaman uygulanır.
- **CSV:** `eval/timing.csv`'ye yalnızca doğrulanmış kod/sayı/sabit değerler yazılır (formül enjeksiyonu yok).

## Testler

```powershell
.venv\Scripts\python -m pytest -q          # 183 test (kurallar, güvenlik, öğretmen akışı, R12–R15 denetimleri)
.venv\Scripts\python demo\canli_test.py --gemini 0 --lan <dizüstü-IP>   # çalışan sunucuya 140+ canlı kontrol
.venv\Scripts\python demo\record_demo.py   # çevrimdışı akışı gerçek hızda kaydeder (Gemini çağırmaz)
.venv\Scripts\python demo\make_pdfs.py     # örnek A4 yaprakları yeniden üretir, tek sayfa kontrolü yapar
```

Ölçüm raporları `eval/` altındadır (R10–R15, Rabia). 30 kurmaca kâğıtlık sonuç `/results` ekranında görünür.

## Veri ilkeleri

- Ham görsel diske ve loga yazılmaz; loglarda yalnızca sayılar tutulur.
- Gemini ücretsiz katmanında gönderilen içerik ürün iyileştirmede kullanılabilir. Bu yüzden yalnızca kurmaca, isimsiz kâğıtlar kullanılır.
- `.env` ve test görselleri depoya girmez (`.gitignore`).

## Fotoğraftan tam puan kontrolü

Tarayıcı en uzun kenarı en fazla 2048 piksel olan JPEG hazırlar. 2 MiB sınırı aşılırsa 1536 ve 1024 pikseli dener. Yüksekliği genişliğinin en az iki katı olan fotoğrafları sola döndürür. Dikey şeritlerde bu seçeneği yüklemeden önce **Soru ve fotoğraf ayarları** içinden kapatabilirsiniz.

Motorun tam puan adayı olarak gördüğü fotoğraf aynı modele ilk yanıt gösterilmeden tekrar gönderilir. Bu işlem ek süre ve kota kullanır. İkinci okuma farklı veya belirsizse ya da yapılamazsa arayüz uyarır. İki okuma aynı hatayı yapabilir. Tam puan için öğretmen fotoğraftaki sayıları kontrol eder, gerekirse satırı düzeltir ve onaylar. Fotoğrafta onay öncesi tam puan yerine `score.pending_review` gelir. Sunucu bu durumda hem hızlı hem ayrıntılı onayda `reviewed=true` ister. Elle girişte ikinci okuma yoktur.

### Bitişik eşittir çizgilerini kontrol etme

Tek satırlık bir fotoğraf `a/b + c/d = e/f - g/h` şeklinde okunduğunda, bazı el yazılarında son işaret iki bitişik çizgiden oluşabilir. Tarayıcı özgün önizlemeyi korur ve yüksek kontrastlı bir kopyayı bellekte hazırlayıp bir ek okuma ister. Bu işlem ek süre ve kota kullanır. İkinci okuma yalnızca son eksi yerine eşittir gördüğünde ve tüm sayılar aynı kaldığında yeni metin önerilir. Öğretmen fotoğrafı kontrol etmeden bu öneriyi onaylayamaz. Gerçek bir çıkarma adımı varsa satırı değiştirebilir. İkinci çağrı başarısız olursa veya başka bir rakam değişirse ilk metin korunur.

`python -m eval.progress_browser` yerel Chrome'da temsili verilerle işaret kontrolünü, ağ hatasını, rakam değişimini ve toplu taramayı sınar. Bu test için Playwright ve Chrome gerekir.

### Son kesrin tam kısmı

Tek bir `a/b + c/d = e/f = g/h` zincirinde ortadaki kesir birden büyük, son kesir birden küçük görünüyorsa, Poimon AI aynı görüntüde son kesrin solunu yeniden inceler. Önceki yanıtı görmez. Yalnızca ayrı bir tam sayı eklenmiş ve geri kalan ifadeler aynı kalmışsa ikinci metin önerilir. Tam sayı hesaplanarak eklenmez. İki okuma uyuşmadığında veya ikinci okuma tamamlanamadığında öğretmen kontrolü gerekir. Bu kontrol de ek model kotası kullanır.

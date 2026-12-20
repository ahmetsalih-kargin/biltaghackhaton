# Teknik ayrıntılar

Bu belge [README](../README.md)'nin devamıdır: değerlendirme kuralları, ağ düzeni, uç noktalar ve güvenlik ayrıntıları.

## Fotoğraftan çift değerlendirme

Varsayılan mod fotoğraftaki işlemi esas alır. Elle girişte yalnız ara adım veya yanıt girilecekse soru ayrıca seçilebilir. Fotoğrafta soru görünmüyorsa satırları öğretmen düzeltir.

Gemini tek çağrıda hem satırları aktarır hem de her soruya 0 veya 100 önerir. Eksik ya da belirsiz yanıt puan dışıdır. Python aynı satırları kendi kurallarıyla değerlendirir. Puan veya örüntü farklıysa, eşleştirme yapılamazsa ya da satırlar değiştirilirse öğretmen karşılaştırması gerekir. Sınıf hesabına yalnız öğretmenin onayladığı motor puanı girer. Aynı okuma hatası iki değerlendirmeyi de etkileyebilir; fotoğrafla karşılaştırma bu nedenle önemlidir.

Fotoğraftan gelen kâğıtta puan 100 ise ya da kâğıtta birden fazla soru varsa, öğretmen "fotoğrafla karşılaştırdım" kutusunu işaretlemeden onay verilemez (`reviewed=true`).

## Hızlı değerlendirme

**Çözüm → Kontrol → Sonuçlar** yolunda öğretmen satırları kontrol edip gerekçe seçmeden **Hızlı onayla** düğmesini kullanabilir. Belirsiz, eksik, desteklenmeyen ve seçili soruyla uyuşmayan sonuçlar puan dışıdır.

Puan yalnızca kâğıttaki bütün sorular puanlanabildiğinde verilir: 8 doğru, 2 yanlış için 80/100. Puan dışı soru varsa (örneğin 8 doğru, 2 yanlış, 2 belirsiz) 100 üzerinden puan verilmez; ekranda "12 sorudan 10 tanesi puanlandı" yazar, hızlı onay kapanır ve kâğıt sınıf ortalamasına girmez. Puan dışı soruyu paydadan düşmek 1 doğru + 5 desteklenmeyen soruya 100 verirdi; 0 saymak da sistemin okuyamadığı doğru cevabı cezalandırırdı. Okuma hatasıysa öğretmen satırı düzeltir ve puan çıkar; değilse ayrıntılı değerlendirme kullanılır.

Hata türleri olası örüntülerdir. Kişisel yaprak için detaylı inceleme ve gerekçe doğrulaması gerekir.

**Sınıf analizi** aynı sunucudaki geçici kodların son onaylı puanlarının aritmetik ortalamasını gösterir. Her öğrenci için farklı kod kullanın; kod tekrar kullanılırsa önceki kararı değiştirir. Puanlar öğrenci ismi içermez.

## Yanılgı kartları

| Kart | Olası yanılgı | Öğrenci yaprağı |
| :--- | :--- | :--- |
| K1 | Paydaları da toplama | Payda neyi adlandırır? |
| K2 | Paydayı değiştirirken payı sabit tutma | Bir yarım kaç çeyrek eder? |
| K3 | Bir bütünü aşan toplamda bütünü unutma | Bir bütünü aşan parçalar nereye gider? |
| K4 | Payları ve paydaları ayrı çıkarma | Hangi parçalar kaldı? |
| K5 | Tam kısımları hesaba katmama | Bütünler ve parçalar |
| K6 | Tam sayıyla çarparken paydayı da çarpma | Aynı miktarı tekrarla |
| K7 | Böleni ters çevirmeden çarpma | İçinde kaç grup var? |
| K8 | Toplamada bir terimi atlama | Üç miktarı birleştir |

K1–K3 toplama sorularında kural motorunun teşhisidir. K4–K8'de motor işlemi doğru/yanlış olarak puanlar ve hatanın biçimine göre **aday** kart önerir; kart öğretmen onayıyla kesinleşir. Paydaları birbirine bölünmeyen toplamalar (ör. `1/2 + 1/3`) şu an desteklenen soru ailesinin dışındadır ve puan dışı kalır.

## Öğrenci gelişimi (isteğe bağlı)

- Öğretmen bilgisayarında aynı tarayıcı profiliyle `localhost` adresini veya HTTPS kullanın. Telefonun düz HTTP bağlantısında yalnız anonim akış çalışır.
- Öğretmen onayından sonra "Gelişime kaydet" ile profili ve soru sonuçlarını doğrulayın. Değerlendirme dışı sorular sayılmaz.
- İsim, gözlem ve soru bazlı sonuçlar yalnız tarayıcının yerel deposunda AES-GCM ile şifrelenir. Parola saklanmaz (PBKDF2-SHA256, 600.000 tur). Pencere kapanınca, sekme gizlenince veya üç dakika işlem yapılmayınca kilitlenir. Parola kurtarma ve cihazlar arası eşitleme yoktur.
- Tarayıcı testi: `python -m eval.progress_browser` (Playwright ve Chrome gerekir).

## Bir kâğıtta birden fazla soru

Satırlar sorulara bölünür ve her soru kendi işlemine göre ayrı değerlendirilir; 3. adımda soru başına sonuç görünür. Numaralı sorular ("1)", "2.", "a)") her zaman ayrı soru sayılır. Gerekçe, onay ve yaprak öğrenci başınadır.

## Toplu tarama (deneme)

1. adımdaki "Toplu tarama" bölümünden okulun tarayıcısının kaydettiği birden çok JPEG/PNG sayfa birlikte seçilir (en fazla 50). Sayfalar dakikada en fazla 12 okumayla sırayla okunur ve geçici kod alır (T01, T02…). Öğretmen her kâğıdı açıp tek tek onaylar; karar otomatik değildir. Görseller yalnızca tarayıcı belleğinde tutulur. Gerekçe ve sonraki adımlar: [yol haritası](yol_haritasi.md).

## Fotoğraf işleme ve ek okumalar

- Tarayıcı en uzun kenarı en fazla 2048 piksel olan JPEG hazırlar; 2 MiB aşılırsa 1536 ve 1024 pikseli dener. Yüksekliği genişliğinin en az iki katı olan fotoğrafları döndürür (**Soru ve fotoğraf ayarları** içinden kapatılabilir).
- Safari'nin eklediği Exif bloğu dahil APP1 (Exif/XMP), APP13 (IPTC) ve yorum blokları gönderilmeden silinir (`stripJpegMetadata`); sunucu Exif içeren görseli ayrıca reddeder.
- **Tam puan adayı:** Motor tam puan görürse fotoğraf, ilk yanıt gösterilmeden aynı modele tekrar gönderilir. İkinci okuma farklı veya belirsizse arayüz uyarır. Onay öncesi tam puan yerine `score.pending_review` gelir.
- **Bitişik eşittir çizgileri:** `a/b + c/d = e/f - g/h` biçiminde okunan tek satırda yüksek kontrastlı kopya ile bir ek okuma istenir. Yalnızca son eksi yerine eşittir görülür ve tüm sayılar aynı kalırsa yeni metin önerilir; öğretmen fotoğrafı kontrol etmeden onaylayamaz.
- **Son kesrin tam kısmı:** `a/b + c/d = e/f = g/h` zincirinde ortadaki kesir birden büyük, son kesir birden küçükse son kesrin solu yeniden incelenir. Tam sayı hesaplanarak eklenmez; okumalar uyuşmazsa öğretmen kontrolü gerekir.

Bu ek okumalar ek süre ve model kotası kullanır.

## Ağ düzeni ve çalıştırma

`start.ps1` sunucuyu `--host 0.0.0.0 --timeout-keep-alive 75` ile başlatır ve telefondan açılacak adresi yazar. Uzun keep-alive gerekli: iPhone kamerası açıkken Safari bekleyen bağlantıyı tutar; sunucu bunu varsayılan 5 sn'de kapatırsa yükleme "Load failed" verir. İstemci ağ hatasında yüklemeyi bir kez yeniden dener.

- Dizüstünde: `http://localhost:8000`
- Telefondan: `http://<dizüstünün-IP-adresi>:8000`. Windows Güvenlik Duvarı'nda yalnızca **Özel ağ** için izin verin.

Denenmiş düzen: iPhone'da *Kişisel Erişim Noktası* açılır, dizüstü bu ağa bağlanır (adres genelde `172.20.10.x`). Windows ağı **Özel** tanımalıdır; güvenlik duvarı kuralı port 8000'i yalnızca özel ağda ve aynı alt ağdan açar, ortak ağlarda kapalı tutar.

### İnternet kesilirse

Sunucu dizüstünde çalıştığı için dizüstündeki tarayıcıda (`localhost`) uygulama çalışmaya devam eder:
- Üstte sarı bant çıkar: görsel okuma ve yapay zekâ önerisi kapalı; elle giriş, onay kilidi, çalışma yaprağı ve tahta modu çalışır.
- Fotoğraf okuma ve alıştırma önerisi beklemeden elle girişe / çevrimdışı soru bankasına düşer.
- Telefon dizüstüne ulaşamazsa kırmızı bant çıkar ("Sunucuya ulaşılamıyor").

### Sorun giderme

| Durum | Ne yapılır? |
| :--- | :--- |
| Fotoğraf okunamadı / kota doldu (429) | Ekran elle girişe yönlendirir; satırı elle yazın. |
| Telefon sunucuya bağlanamıyor | Dizüstünde `localhost` üzerinden devam edin; ağın **Özel** olduğunu kontrol edin. |
| Telefon PIN istiyor | Dizüstü ekranının sağ üstündeki PIN'i girin. |
| Sonuçta "öğretmen kontrolü" isteniyor | Gemini önerisi ile kural motoru uyuşmadı, tam puan adayı ya da çok sorulu fotoğraf. Fotoğrafla karşılaştırıp kutuyu işaretleyin. |
| Elle girişte "Satırdaki işlem … seçili soru …" uyarısı | Uyarıdaki **"Soruyu … yap"** düğmesine basın. |
| Sunucu yeniden başlatıldı | Oturumlar bellekteydi, sıfırlanır; çözümü yeniden alın. Telefon PIN'i tekrar sorar. |

## Uç noktalar

| Yol | Açıklama |
| :--- | :--- |
| `GET /api/health?probe=1` | Gemini anahtarı tanımlı mı, hangi model, hangi satır filtresi; `probe=1` ile Gemini sunucusuna TCP yoklaması (API çağrısı yok). |
| `GET /results`, `GET /api/results` | Sonuç özeti: `eval/summary.json`, `eval/timing.csv` ve anonim sayaç. Ölçülmemiş her değer "henüz ölçülmedi" görünür. |
| `POST /api/read?request_version=N` | Ham gövde `image/jpeg` veya `image/png`, en fazla 2 MB (aşarsa 413). Görsel yalnızca bellekte işlenir. |
| `GET /api/config` | Soru ailesi, hazır gerekçeler, kart başlıkları. |
| `POST /api/session` | `{session_code: "A07", question_expr}` ile oturum açar (kod: harf + 2 rakam; isim yazılamaz). |
| `PUT /api/session/{code}/lines` | Satırları kaydeder: **sürüm +1, gerekçe/kart/onay düşer**, teşhis yeniden hesaplanır. |
| `POST /api/session/{code}/rationale` | `{version, outcome}`; eski sürümse **409**. |
| `POST /api/session/{code}/approve` | `{version, card, quick, reviewed}`. Eski sürüm 409. Kişisel kart için doğrulanmış gerekçe gerekir. |
| `GET /api/session/{code}/print?version=N` | Güncel ve onaylı sürüm değilse **409** (yazdırma kilidi). |
| `DELETE /api/session/{code}`, `POST /api/reset` | Oturum kapatma / demo sıfırlama (yalnızca bellek; sıfırlama yalnızca dizüstünden). |
| `POST /api/session/{code}/exercises` | **Üret → Doğrula:** Gemini kart hedefine uygun alıştırma önerir; kurallar doğrular, cevabı `Fraction` hesaplar. Anahtar/kota/bağlantı yoksa `question_bank.json` veya kurallardan üretim; K4–K8 için çevrimdışı banka. |
| `POST /api/session/{code}/exercise-choice` | `{version, index}`: seçilen öneri yapraktaki "Şimdi kendin dene" bölümüne ve öğretmen anahtarına yerleşir. |
| `POST /api/timing`, `GET /api/timing/summary` | Süre ölçümü: "Başlat"tan onaya kadar süre `eval/timing.csv`'ye yazılır (görsel, satır veya isim yok). |
| `GET /api/stats` | Anonim sayaç: karar alan öğrenci, kart dağılımı, giriş yolu. |
| `GET /sheet?code=A07&version=N&view=student\|teacher\|board` | Çalışma yaprağı: A4 öğrenci sayfası, öğretmen anahtarı, tahta modu. Her açılışta ve yazdırmadan önce kilit yeniden kontrol edilir. |

`status` değerleri: `ok`, `unreadable`, `quota` (429), `unavailable`, `not_configured`. Son dördünde arayüz elle girişe yönlendirir.

## Yerel ağ güvenliği (`app/access.py`)

- **Telefon PIN'i:** Dizüstü dışındaki her cihaz önce 6 haneli PIN girer (`/pin`). PIN dizüstü ekranında ve sunucu konsolunda görünür; `.env` içindeki `ACCESS_PIN` ile sabitlenebilir. Çerez HttpOnly + SameSite=Strict. Hatalı deneme: IP başına 5, toplam 30 / 5 dakika.
- **CSRF:** Durum değiştiren her API isteği `X-KK-Client: 1` başlığı ister.
- **DNS rebinding:** Host başlığı yalnızca `localhost` veya IP adresi olabilir.
- **İçerik güvenliği:** Sıkı CSP (satır içi betik yok), `frame-ancestors 'none'`, `/api` yanıtları `no-store`, JSON gövdesi en fazla 32 KB.
- **Kota koruması:** Aynı anda en fazla 2, dakikada en fazla `GEMINI_MAX_PER_MIN` model çağrısı; aşılırsa beklemeden elle giriş / çevrimdışı yola düşülür.
- **Dayanıklılık:** Kural motoru veya filtre hata verse de sunucu çökmez; izinli karakter filtresi ve cevap doğrulaması her zaman ikinci güvence olarak uygulanır.
- **CSV:** `eval/timing.csv`'ye yalnızca doğrulanmış kod/sayı/sabit değerler yazılır (formül enjeksiyonu yok).

Tehdit modeli: [tehdit_modeli.md](tehdit_modeli.md). Gönüllü onay metni: [gonullu_onay.md](gonullu_onay.md).

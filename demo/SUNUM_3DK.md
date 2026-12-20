# Poimon — 3 dakikalık sunum + soru-cevap

**Format:** 3 dk sunum + 2 dk soru-cevap (soru-cevap esneyebilir).
**Ana cümle:** "Yapay zekâ okur ve önerir. Kurallar hesaplar. Öğretmen karar verir."
**Kural:** Yalnızca kaynağı depoda olan rakam söylenir. "%100", "hiç hata yapmaz", "tamamen güvenli" denmez.

Konuşmacı dağılımı bir öneridir. Prova sırasında değiştirilebilir. Süre hedefleri kronometreyle prova edilmeli.

---

## Sahneye çıkmadan (2 dk)

- Sunucu açık. Dizüstünde `localhost:8000` açık, **Demoyu sıfırla** yapıldı.
- Telefon PIN'i girildi, sağ üstte **"Görsel okuma hazır"** yazıyor.
- Masada **K2 hatalı kurmaca kâğıt** var (ör. `1/2 + 1/4 = 1/4 + 1/4 = 2/4`).
  - Doğru çözülmüş kâğıt kullanmayın. Tam puan adayında ikinci okuma yapılır, bekleme uzar ve öğretmen kontrolü istenir.
- İkinci sekmede `demo/pdf/K2_ogrenci.pdf` açık. Üçüncü sekmede yedek video hazır.

---

## Akış (3:00)

### 0:00–0:20 · Problem — Rabia
*Ekran: Poimon açılış ekranı. Elde kareli defter kâğıdı.*

> "Kalabalık bir sınıfta öğretmen kırk kâğıt topluyor. Kesir toplamada iki öğrenci aynı yanlış cevabı yazabiliyor, ama biri paydaları da topluyor, öteki payı genişletmeyi unutuyor. Kâğıda 'yanlış' yazmak ikisine de yardım etmiyor. Öğrencinin elinde cihaz da yok, sadece kâğıdı var."

### 0:20–0:35 · Çözüm ve fotoğraf — Ahmet
*Telefonda **Poimon AI · Fotoğraf çek veya seç** → K2 kâğıdı. Okuma sürerken konuşun.*

> "Poimon öğretmenin telefonunda çalışıyor. Öğretmen kâğıdın fotoğrafını çekiyor. Fotoğraf telefonda küçültülüyor ve konum bilgisi gönderilmeden siliniyor."

### 0:35–1:35 · Canlı akış — Ahmet
*Okunan satır ekranda görününce:*

> "Gemini el yazısını satır satır okuyor ve bir öneri veriyor. Ama kararı vermiyor. Kararı Python'un kesir aritmetiğiyle çalışan kural motoru veriyor. İkisi farklı düşünürse öğretmen kontrolü zorunlu oluyor."

*Ekranda **Sonuçları gör →**. K2 ve iki değerlendirmenin karşılaştırması görünür.*

> "Burada öğrenci paydayı eşitlemiş ama payı değiştirmemiş. Sistem bunu bir teşhis olarak değil, öğretmene bir soru olarak sunuyor: 'Bunu nasıl yaptın, anlatır mısın?'"

*Sırasıyla tıklayın:*
1. **Detaylı incele** → **Karara geç →**
2. **Aynı kuralı tekrarladı** → **K2** → **Onayla**
3. **Çalışma yaprağına geç →** → **Çalışma yaprağını aç**

> "Öğretmen onaylayınca öğrenciye özel bir çalışma yaprağı çıkıyor. Kesir şeritleri var. Not, puan ya da 'yanlış' kelimesi yok. Cevaplar sadece öğretmen anahtarında."

### 1:35–1:55 · Kritik an — Ahmet
*Öğretmen ekranına dönün → **Satırları düzelt** → bir rakamı değiştirin. "Onay düştü, yazdırma kilitlendi" bandı çıkar.*

> "Yapay zekâ yanlış okuyabilir. Öğretmen satırı düzelttiği an eski onay geçersiz oluyor ve eski sürümden yaprak çıkamıyor."

### 1:55–2:35 · Neden güvenilir, neden eşitlik — Rabia
*Ekran: **Sınıf analizi** sekmesi.*

> "Kırk kâğıdı tek tek çekmek zorunda değilsiniz. Toplu tarama ve hızlı onayla sınıf ortalaması ile en sık hata türleri çıkıyor. Sistem bir soruyu puanlayamıyorsa puan uydurmuyor, öğretmene soruyor. Öğrenci isimleri sunucuya ve yapay zekâya gitmiyor. İsterseniz sadece öğretmenin bilgisayarında şifreli tutuluyor. İnternet giderse elle giriş, onay ve çalışma yaprağı çalışmaya devam ediyor, çünkü sunucu sınıftaki bilgisayarda."

### 2:35–3:00 · Kapanış — Rabia
> "Bugün kesir toplamayla başladık. Sırada çıkarma ve okulun tarayıcısıyla toplu tarama var. Kısacası: yapay zekâ okur ve önerir, kurallar hesaplar, öğretmen karar verir. Her öğrenciye kendi kâğıdında destek. Teşekkürler."

**Süre aşılıyorsa ilk kesilecekler:**
1. Kritik an (1:35–1:55). Soru-cevaba saklanır: "Yanlış okursa ne olur?"
2. Sınıf analizi ekranı. Cümle kalır, ekran gösterilmez.

---

## Canlı akış ters giderse

| Durum | Ne yapılır, ne denir |
| :--- | :--- |
| Okuma uzun sürüyor | Konuşmaya devam edin. "Mobil veride okuma birkaç saniye sürebiliyor." |
| Okunamadı / kota | "Bu yüzden elle giriş her zaman açık." Satırı elle yazın. |
| İki değerlendirme farklı | "İşte tam bu durumda öğretmen kontrolü zorunlu oluyor." Fotoğrafla karşılaştırma kutusunu işaretleyip devam edin. |
| Telefon bağlanmıyor | Dizüstünde `localhost` üzerinden elle girişle devam edin. |
| Uygulama açılmıyor | Yedek videoyu açın, basılı K2 yaprağını gösterin. |

---

## Soru-cevap kartları

Cevaplar 15–20 saniyelik. Süre esnerse **"Göstereyim mi?"** satırındaki canlı gösteri yapılabilir.

| Soru | Kısa cevap | Göstereyim mi? / Kaynak |
| :--- | :--- | :--- |
| **Yapay zekâ mı puan veriyor?** | "Hayır. Gemini satırları okuyor ve bir öneri veriyor. Puanı kesir kurallarıyla çalışan motor hesaplıyor. İkisi uyuşmazsa öğretmen kontrolü zorunlu. Sınıf ortalamasına yalnızca öğretmenin onayladığı puan giriyor." | README "Fotoğraftan çift değerlendirme" |
| **Yanlış okursa ne olur?** | "Fotoğraf ve okunan satır yan yana duruyor. Öğretmen düzeltince eski onay düşüyor, yazdırma kilitleniyor. Tam puan adayı kâğıtlar ikinci kez okunuyor ve öğretmen kontrolü olmadan onaylanamıyor." | Kritik an gösterisi |
| **Okuma ne kadar doğru?** | "Eski talimatla 30 kurmaca kâğıtta işlemin tamamı 21 kâğıtta birebir aktarıldı. Net kâğıtlarda 12'de 11, zor kâğıtlarda 10'da 5. Talimatı bu sonuçlara göre geliştirdik." | `eval/summary.md` (R11, eski talimat). ⚠ Rabia'nın yeni ölçümü (30'da 29) sonuç dosyası depoya eklenince söylenebilir. |
| **Ne kadar hızlı?** | "30 kâğıtlık ölçümde model çağrısının ortancası 1,79 saniye. Fotoğraf çekimi ve öğretmenin kararı buna dahil değil. Telefonla mobil veride bir denemede yaklaşık 13 saniye sürdü." | `eval/summary.md`, DEMO.md §1.1. Bu ölçümler eski talimatla ve ikinci okuma yokken yapıldı. |
| **45–50 kişilik sınıfta öğretmen her öğrenciyle konuşacak mı?** | "Gerekmiyor. Hızlı değerlendirme varsayılan. Gerekçe sorma ve kişisel yaprak isteğe bağlı. Öğretmen sadece inceleme gerektiren kâğıtları filtreleyip bakabiliyor." | Toplu tarama + **Sınıf analizi** |
| **Fotoğraf ve öğrenci bilgisi nereye gidiyor?** | "Ham fotoğraf diske ve günlüğe yazılmıyor. Ölçtüğümüz konumlarda görsel kalıntısı bulmadık. Öğrenci ismi sunucuya ve yapay zekâya gitmiyor, sadece öğretmenin tarayıcısında şifreli duruyor. Ücretsiz katmanda görsel Google'a gittiği için demoda sadece kurmaca, isimsiz kâğıt kullanıyoruz." | `eval/artifact_report.txt` (R12), README |
| **Konum bilgisi?** | "Tarayıcıdan geçen 33 yüklemenin hiçbirinde konum bilgisi yoktu. Konum etiketi taşıyan görseli sunucu reddediyor." | `eval/exif_report.txt` (R13) |
| **Başkası bağlanabilir mi?** | "Telefon PIN'le bağlanıyor. Port sadece özel ağda açık. PIN'siz istekler reddediliyor. Kendi güvenlik testimizde bulduğumuz açıkları kapattık." | README "Yerel ağ güvenliği" |
| **İnternet yoksa?** | "Görsel okuma ve yapay zekâ önerisi kapanıyor. Elle giriş, kurallar, onay kilidi ve çalışma yaprağı çalışıyor, öneriler hazır soru bankasından geliyor." | Göstereyim: dizüstünde Wi-Fi'yi kapatın (M7, `KONUSMA_AHMET.md`) |
| **Çıkarma, çarpma?** | "Şu an kesir toplama destekleniyor. Desteklenmeyen işlemi sistem 'desteklenmiyor' diye işaretliyor, teşhis ya da puan uydurmuyor. Kural motoru konuya özel, okuma ve onay katmanları ortak. Çıkarma sıradaki adım." | `YOL_HARITASI.md` |
| **Bir kâğıtta bazı sorular puanlanamazsa?** | "Puan vermiyoruz. Ekranda örneğin '6 sorudan 1'i puanlandı' yazıyor. Okuma hatasıysa öğretmen düzeltiyor, puan çıkıyor. Puanlanamayan soruyu yok saysak tek doğruya 100 verirdik. Sıfır saysak, sistemin okuyamadığı doğru cevabı cezalandırırdık." | README "Hızlı değerlendirme" |
| **Optik okuyucu ya da okulun tarayıcısı?** | "Yol haritasında. Gerekçemiz hız değil: tarayıcı daha düzgün görüntü veriyor ve telefonu olmayan öğretmen de kullanabiliyor." | `YOL_HARITASI.md` (M9) |
| **Maliyet?** | "Demoda Gemini'nin ücretsiz katmanını kullanıyoruz. Okul ölçeğinde maliyeti henüz ölçmedik." | "Ölçmedik" demek doğru cevap. |
| **Fotoğraf mı hızlı, elle giriş mi?** | "Bunu henüz ölçmedik." | `eval/summary.md` |
| **Öğretmenlerle denediniz mi?** | Yalnızca gerçekten yapıldıysa anlatın. Yapılmadıysa: "Henüz değil. İlk adım bir okulda pilot." | — |

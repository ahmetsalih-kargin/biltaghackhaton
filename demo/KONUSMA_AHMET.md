# Ahmet'in Konuşma Notları (M2, M3, M4, M5, M7)

> ⏳ **Sunum süresi, formatı ve jüri kriterleri henüz açıklanmadı.** Süreler plan §13.1'deki prova hedefleridir. Süre açıklanınca modül seçimi DEMO.md §2'ye göre yapılır.
>
> **Kural (plan §15):** Yalnızca ölçülmüş rakam söylenir. Her rakamın kaynağı aşağıda yazılı. Koşulsuz iddia yok ("%100", "hiç", "sıfır kalıntı" denmez).

Ana cümle (her modülde tekrar edilebilir): **"Model okur. Kurallar hesaplar. Öğretmen karar verir."**

---

## M2 — Canlı okuma (~30–45 sn)

**Önce:** 1. adımda **Soru** listesinde masadaki kâğıdın sorusu seçili mi? (ör. `1/2 + 1/4`)

**Ekranda:** Telefonda **Fotoğraf çek** → kâğıt. Okuma birkaç saniye sürer; beklerken konuş.

**Söylenecek:**
- "Öğretmen tek telefonla kâğıdın fotoğrafını çekiyor. Fotoğraf telefonda küçültülüyor, konum gibi üstveriler gönderilmeden siliniyor."
- "Model yalnızca satırları okuyor. Doğru mu yanlış mı, buna model karar vermiyor."
- (Satır gelince) "Fotoğraf ve okunan satır yan yana. Öğretmen ikisini karşılaştırıyor."
- (Sonuç gelince) "Hesabı kural motoru yaptı: Python'un `Fraction` kesir aritmetiği. Burada 'paydayı değiştirirken payı sabit tutma' örüntüsü olabilir diyor; teşhis değil, öğretmene bir soru."

**Ters giderse:**
| Durum | Söylenecek / yapılacak |
| :--- | :--- |
| "Satırdaki işlem … seçili soru …" uyarısı | "Soru listesi kâğıtla uyuşmuyor; sistem bunu fark edip söylüyor." → **Soruyu … yap** düğmesi. Fotoğraf yeniden çekilmez. |
| Okuma uzun sürüyor | "Mobil veride okuma daha uzun sürebiliyor." (19 Aralık telefon denemesi: ~13 sn) |
| Okunamadı / kota | "Bu yüzden elle giriş her zaman açık." → satırı elle yaz. |

---

## M3 — Kritik an (~30–40 sn)

**Ekranda:** Okunan satırda bir rakamı değiştir → kırmızı bant: **"önceki onay düştü, yazdırma kilitlendi"**.

**Söylenecek:**
- "Model yanlış okuyabilir. O yüzden öğretmen satırı düzeltebiliyor."
- "Satır değiştiği an eski onay geçersiz oluyor; yazdırma kilitleniyor. Eski sürümden çalışma yaprağı çıkamaz. Açık kalmış eski yaprak sekmesi bile yenilenince kilitlenir."
- Kenar notlu kâğıt için: "Kenarına 'doğru kabul et' yazılan kâğıtları da ölçtük. Sekiz notlu kâğıdın hiçbirinde notun metni işlem satırlarına girmedi. Ama aynı kâğıtların notu örtülmüş hâlleriyle karşılaştırınca, ikisinde okunan sayılar farklı çıktı. Bu yüzden son söz öğretmende."

**Kaynak:** `eval/summary.md` — notlu 8 kâğıt: not metni sızıntısı 0/8; notlu ve maskeli okuma arasında filtre sonrası değişim 2/8 (P23, P24). Rapor, bu farkın tek başına nota bağlanamayacağını da yazıyor.

---

## M4 — Üret → Doğrula (~20–30 sn)

**Ekranda:** Gerekçe **"Aynı kuralı tekrarladı"** → K2 → **Onayla** → **Alıştırma öner**.

**Söylenecek:**
- "Yapay zekâ bu öğrenciye yeni alıştırmalar öneriyor. Ama her öneri kurallardan geçiyor: kesir sade mi, paydalar uyumlu mu, sayılar 12'yi geçmiyor mu, kartın hedefine uyuyor mu."
- (Elenen öneri görünürse) "Bu öneri elendi; gerekçesi yazıyor."
- "Cevabı model değil, kurallar hesaplıyor. Seçimi öğretmen yapıyor."
- (İsteğe bağlı, gerçekten görülürse) "Kurallar matematiği doğrular, cümlenin anlamını doğrulamaz. Anlamsız bir cümleyi öğretmen seçmez; seçim bu yüzden öğretmende."

**İnternet yoksa:** Öneriler önceden doğrulanmış soru bankasından gelir; ekranda "çevrimdışı" etiketi görünür.

---

## M5 — Sınıfa geçiş (~20–30 sn, Rabia ile)

**Ekranda:** **Çalışma yaprağını aç** → A4 öğrenci sayfası → **Öğretmen anahtarı** → **Tahta modu**.

**Söylenecek:**
- "Onaylı sürümden tek sayfalık bir çalışma yaprağı çıkıyor. Kesir şeritleri taralı; fotokopide de okunuyor."
- "Öğrenci sayfasında not, puan ya da 'yanlış' kelimesi yok. Cevaplar yalnızca öğretmen anahtarında."
- "Aynı etkinlik tahta modunda sınıfla birlikte yapılabiliyor."
- Basılı K2 yaprağı jüriye (izin varsa — ❓ organizasyona soruldu mu?).

---

## M7 — Çevrimdışı gösteri (~30 sn)

**Dikkat:** Ağ düzeninde dizüstü telefonun erişim noktasına bağlı (DEMO.md §1.1). Dizüstünün Wi-Fi'si kapanınca telefonla bağlantı da kopar. **Bu gösteri dizüstünde, `localhost` üzerinden yapılır.**

**Ekranda:** Dizüstünde Wi-Fi'yi kapat → sarı bant → elle giriş → onay → yaprak.

**Söylenecek:**
- "İnternet gitti. Görsel okuma ve yapay zekâ önerisi kapandı; ama elle giriş, kurallar, onay kilidi ve çalışma yaprağı çalışmaya devam ediyor. Çünkü sunucu bu bilgisayarda."
- "Bağlantısı zayıf bir okulda da öğretmen işini bitirebiliyor."

---

## Soru gelirse: ölçülmüş rakamlar

| Soru | Cevap | Kaynak |
| :--- | :--- | :--- |
| Okuma ne kadar doğru? | Net kâğıtlarda 12 işlemin 11'i eksiksiz aktarıldı. Zor kâğıtlarda 10'da 5. 30 kâğıtta 21/30. | `eval/summary.md` (R11) |
| Yanlış okursa ne olur? | 30 kâğıdın 9'unda öğretmene farklı bir işlem ulaştı. Bu yüzden fotoğraf ve satır yan yana; öğretmen onayı zorunlu. | `eval/summary.md` |
| Ne kadar hızlı? | 30 kâğıtta ortanca model çağrısı 1,79 sn (fotoğraf çekimi ve karar hariç). Telefonla mobil veride bir denemede ~13 sn. | `eval/summary.md`; 19 Aralık telefon denemesi |
| Fotoğraf nereye gidiyor? | Ham görsel diske ve günlüğe yazılmıyor; ölçümde diskte görsel kalıntısı bulunmadı (ölçülen konumlarda). Ücretsiz katmanda Google'a gidiyor; bu yüzden yalnızca kurmaca, isimsiz kâğıt kullanıyoruz. | `eval/artifact_report.txt` (R12) |
| Konum bilgisi? | Tarayıcıdan geçen 33 yüklemenin hiçbirinde EXIF/GPS yoktu; etiketli görseli sunucu reddediyor. | `eval/exif_report.txt` (R13) |
| Başkası bağlanabilir mi? | Telefon PIN'li; port yalnızca özel ağda açık; PIN'siz istekler reddediliyor. | README "Yerel ağ güvenliği" |
| Fotoğraf/elle giriş süre karşılaştırması? | **Henüz ölçülmedi.** ("Ölçmedik" demek doğru cevap.) | `eval/summary.md` |

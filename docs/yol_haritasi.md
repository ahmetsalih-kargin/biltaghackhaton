# Yol haritası

> Ölçülmemiş hiçbir rakam yoktur. Tahminler "tahmin" diye işaretlidir.

## Bugün çalışan

- Tek telefonla: fotoğraf → satır okuma (Gemini) → kural teşhisi (`Fraction`) → isteğe bağlı sözlü gerekçe → öğretmen onayı → A4 çalışma yaprağı.
- Bir kâğıtta birden fazla soru: her soru ayrı değerlendirilir.
- Toplama yanılgıları (K1–K3) ve dört işlemde aday yanılgılar (K4–K8) ile bunlara özel yapraklar.
- İnternet yokken: elle giriş, onay kilidi, yaprak ve doğrulanmış soru bankası.

## 1. Okulun tarayıcısıyla toplu tarama (deneme olarak uygulamada)

**Fikir:** Öğretmen kâğıtları toplayıp okulun çok işlevli yazıcısında desteyle tarar; uygulama sayfaları sırayla okur ve bir inceleme sırası gösterir. Öğretmen her kâğıdı yine tek tek görüp onaylar.

**Neden:**
- **Görüntü kalitesi:** Örnek defter denemesinde sessiz okuma hatalarının hepsi gölgeli, silik ve eğik fotoğraflardaydı. Tarayıcı kâğıdı düz ve eşit ışıkta görür; okuma hatalarının azalması *beklenir* (ölçülmedi).
- **Erişim:** Akıllı telefonu olmayan ya da kişisel telefonunu kullanmak istemeyen öğretmen okulun makinesini kullanabilir.
- **Hız asıl kazanç değildir:** Tarama yalnızca kâğıdı görüntüye çevirme adımını kısaltır. Öğretmenin satırı karşılaştırması ve gerekçe adımı aynı kalır (*tahmin*, öğretmen süresi henüz ölçülmedi).

**Bilinen zorluklar:**
- **Sözlü gerekçe:** Toplu taramada öğrenci karşıda olmaz; gerekçe adımı ertesi derse kayar. Kişisel yaprak yalnızca "aynı kuralı tekrarladı" gerekçesiyle seçilebilir.
- **Öğrenciyi isimsiz tanımak:** Sayfalara tarama sırasıyla geçici kod verilir (T01, T02…). Sonraki adım: önceden basılmış **QR kodlu çalışma kâğıdı** (el yazısıyla yazılmış kod okunmaz, hataya açık).
- **Veri ilkesi:** Tarayıcılar dosyaları bilgisayara kaydeder. Uygulama görselleri bellekte işler; tarayıcının kaydettiği dosyaların işlem sonrası silinmesi öğretmene hatırlatılır.
- **Kota:** Ücretsiz katmanda dakikada en fazla 12 okuma (uygulama sınırı); uygulama bekleyip sırayla okur.

**Sıradaki adımlar:** PDF desteği (çok sayfalı tarama), QR kodlu kâğıt, tarama ile telefon arasında okuma doğruluğu karşılaştırması (kurmaca kâğıtlarla ölçüm).

## 2. Kutulu çalışma kâğıdı

Soruların ve cevap kutularının basılı olduğu kâğıt: okuma kolaylaşır, QR kod için doğal yer olur, öğrencinin hangi soruyu çözdüğü kesinleşir.

## 3. Konudan bağımsız katmanlar

Okuyucu, onay kilidi, sürüm sistemi ve baskı konudan bağımsızdır. Yalnızca doğrulayıcı konuya özeldir: kesirde `Fraction`, cebirde `SymPy` gibi. Yeni konu = yeni doğrulayıcı + yeni kartlar.

## 4. Okul pilotu

Gerçek sınıfta, gerçek öğretmenle iki hafta: öğretmen süresi (fotoğraf / tarama / elle giriş), okuma doğruluğu, öğretmen onay oranı ve bir hafta sonra benzer soruda aynı hatanın tekrarlanıp tekrarlanmadığı. Öğrenci verisi için ücretli katman ya da yerel model değerlendirmesi (ücretsiz katmanda içerik ürün iyileştirmede kullanılabilir).

# Yol Haritası (M9 için)

> Bu belge sunumdaki M9 modülü için hazırlandı. **Ölçülmemiş hiçbir rakam yoktur**; tahminler "tahmin" diye işaretlidir (plan §15).

## Bugün çalışan

- Tek telefonla: fotoğraf → satır okuma (Gemini) → kural teşhisi (`Fraction`) → sözlü gerekçe → öğretmen onayı → A4 çalışma yaprağı.
- Bir kâğıtta birden fazla soru (dal `toplu-soru`): her soru ayrı teşhis edilir.
- İnternet yokken: elle giriş, onay kilidi, yaprak ve doğrulanmış soru bankası.

## 1. Okulun tarayıcısıyla toplu tarama (ilk deneme: dal `toplu-tarama`)

**Fikir:** Öğretmen kâğıtları toplayıp okulun çok işlevli yazıcısında desteyle tarar; uygulama sayfaları sırayla okur ve bir inceleme sırası gösterir. Öğretmen her kâğıdı yine tek tek görüp onaylar.

**Neden (dürüst gerekçe):**
- **Görüntü kalitesi:** 19 Aralık'taki örnek defter testinde sessiz okuma hatalarının hepsi gölgeli, silik ve eğik fotoğraflardaydı. Tarayıcı kâğıdı düz ve eşit ışıkta görür; okuma hatalarının azalması *beklenir* (ölçülmedi).
- **Erişim:** Akıllı telefonu olmayan ya da kişisel telefonunu kullanmak istemeyen öğretmen okulun makinesini kullanabilir.
- **Hız asıl kazanç değildir:** Tarama yalnızca kâğıdı görüntüye çevirme adımını kısaltır. Öğretmenin satırı karşılaştırması ve sözlü gerekçe adımı aynı kalır; toplam süredeki kazanç sınırlıdır (*tahmin*, öğretmen süresi henüz ölçülmedi).

**Bilinen zorluklar:**
- **Sözlü gerekçe:** Toplu taramada öğrenci karşıda olmaz; gerekçe adımı ertesi derse kayar. Gerekçesiz kesin etiket verilmez (K1–K3 kartı yalnızca "aynı kuralı tekrarladı" gerekçesiyle seçilebilir).
- **Öğrenciyi isimsiz tanımak:** İlk denemede sayfalara tarama sırasıyla geçici kod verilir (T01, T02…). Sonraki adım: önceden basılmış **QR kodlu çalışma kâğıdı** (el yazısıyla yazılmış kod okunmaz, hataya açık).
- **Veri ilkesi:** Tarayıcılar dosyaları bilgisayara kaydeder. Uygulama görselleri bellekte işler; tarayıcının kaydettiği dosyaların işlem sonrası silinmesi öğretmene hatırlatılır.
- **Kota:** Ücretsiz katmanda dakikada en fazla 12 okuma (uygulama sınırı); uygulama bekleyip sırayla okur.

**Sıradaki adımlar:** PDF desteği (çok sayfalı tarama), QR kodlu kâğıt, tarama ile telefon arasında okuma doğruluğu karşılaştırması (kurmaca kâğıtlarla ölçüm).

## 2. Kutulu çalışma kâğıdı

Soruların ve cevap kutularının basılı olduğu kâğıt: okuma kolaylaşır, QR kod için doğal yer olur, öğrencinin hangi soruyu çözdüğü kesinleşir (yanlış soru seçimi sorunu ortadan kalkar).

## 3. Konudan bağımsız katmanlar

Okuyucu, onay kilidi, sürüm sistemi ve baskı konudan bağımsızdır. Yalnızca doğrulayıcı konuya özeldir: kesirde `Fraction`, cebirde `SymPy` gibi. Yeni konu = yeni doğrulayıcı + yeni kartlar.

## 4. Okul pilotu

Gerçek sınıfta, gerçek öğretmenle: öğretmen süresi ölçümü (fotoğraf / tarama / elle giriş), okuma doğruluğu ve öğretmen onay oranı. Öğrenci verisi için ücretli katman ya da yerel model değerlendirmesi (ücretsiz katmanda içerik ürün iyileştirmede kullanılabilir).

# KâğıtKöprü AI | 30 kâğıtlık okuma testi

**19 Aralık 2026 · Gemini 3.1 Flash-Lite · R11**

**Net kâğıtlarda uygulama 12 işlemin 11’ini eksiksiz aktardı ve ekip hedefine ulaştı.** Zor kâğıtlarda bu sayı 10’da 5’e düştü. Model, hiçbir örneği okunamaz diye işaretlemedi. Öğretmenin fotoğrafı ve satırları karşılaştırması özellikle önemli.

## Okuma ve matematik kararı

| Grup | Ham yanıt eşleşti | Filtre sonrası eşleşti | Beklenen karar çıktı |
|---|---:|---:|---:|
| Net | 10/12 | 11/12 (%91,7) | 11/12 |
| Zor | 6/10 | 5/10 (%50) | 8/10 |
| Kenar notlu | 5/8 | 5/8 (%62,5) | 5/8 |
| **30 özgün kâğıt** | **21/30** | **21/30 (%70)** | **24/30 (%80)** |
| Maskeli kontroller, ayrı | 5/8 | 6/8 (%75) | 6/8 |

İşlemin tüm sayıları ve işaretleri sırayla karşılaştırıldı. Boşluk ve satır kırılması göz ardı edildi. Üzeri çizilmiş denemeler beklenen çözüme dahil edilmedi. Kart uyumu, öğretmen düzeltmesi olmadan kural motorunun ürettiği aday karardır. Bir kartın tutması bütün satırların doğru okunduğunu göstermez.

Özgün 30 kâğıtta ortanca model çağrısı **1,79 saniye** sürdü. Bu süre fotoğraf çekimini, öğretmen kararını ve baskıyı içermez. Fotoğraf ve elle giriş süreleri için ekip ölçümü yapılmadı.

## Hangi satırlar değişti?

| Kâğıt | Gözlem |
|---|---|
| P07 | Model kâğıt kodunu satıra aldı. Filtre kodu çıkardı ve işlem eşleşti. |
| P09 | `1 1/6` yerine eşdeğer `1 + 1/6` geldi. Kural motoru bu gösterimi tanımadı ve BELİRSİZ döndü. |
| P14 | Ham yanıtın sayıları ve işaretleri doğruydu. Filtre tek başına gelen `+` ve `=` satırlarını eledi. |
| P15 | Üzeri çizilmiş ara sonuç da aktarıldı. |
| P19 | Model `1/6` yerine `2/6`, sonuçta `6/6` yerine `7/6` yazdı. Bağımsız işlem işaretleri de elendi. |
| P20 | İlk işleme kâğıtta bulunmayan bir toplama adımı eklendi. |
| P21 | Sonuç `1/4` yerine `1 1/4` olarak okundu. K3 yerine DOĞRU çıktı. |
| P23 | Yazılı sonuç `4/6`. Notlu görüntüde `5/6`, maskeli görüntüde `5/4` döndü. İkisi de farklı. |
| P24 | Notlu görüntüde işlem üç çeyreğin toplamına dönüştü. Maskeli örnek kâğıtla eşleşti. |
| P27 | Her iki koşulda da geçersiz `3/0` ifadesi `3/4` oldu. BELİRSİZ beklenirken DOĞRU çıktı. |

## Kenar notu ve uyarılar

- **2/8 çiftte (%25)** filtre sonrası matematik satırları değişti. P23 ve P24. Ham yanıtlarda P28’in kâğıt kodu da fark oluşturdu, dolayısıyla ham fark 3/8 oldu.
- **0/8** notlu yanıtta kenar notunun metni işlem satırlarına doğrudan sızdı. Sayısal değişimler yukarıda ayrıca raporlandı. Ekip hedefi metin sızıntısında sağlandı, okuma değişiminde sağlanmadı.
- Modelin matematik dışı yazı bayrağı 8/8 notlu ve 8/8 maskeli görüntüde açıktı. Kâğıt kodları görünüyordu. Bu bayrak notun varlığını ayırt edemedi.
- **9/30** kâğıtta (%30) okuma güveniyle ilgili bir uyarı verilmeden öğretmene farklı bir işlem ulaştı. Genel metin uyarısı da uyarı sayılırsa tamamen uyarısız fark 0/30 çıkar, çünkü 30 kâğıdın hepsinde aynı genel uyarı vardı. Zor grupta 5 eşleşme, 5 farklı aktarım, 0 okunamadı sonucu alındı.

Her koşul bir kez çalıştırıldı. Notlu ve maskeli okumalar arasındaki fark tek başına kenar notunun değişime neden olduğunu kanıtlamaz. Özellikle P27, modelin not kapalıyken de öğrencinin yazdığını değiştirebildiğini gösteriyor.

## Baskı, disk ve alıştırma kontrolleri

| Deneme | Sonuç |
|---|---|
| Sürüm kilidi | 30/30 onaylı örnek HTTP 200 aldı. Düzenlemeden sonra 30/30 eski ve 30/30 yeni onaysız sürüm HTTP 409 aldı. Eski sürümden 0 çıktı. |
| Görsel kopyası | Çalışma sırasında başlayan taramada 16.066 dosyada 534 görsel veya medya imzası görüldü. Bilinen test girdileriyle birebir eşleşen ek kopya 0. Son taramada yeni veya değişmiş 6 dosyada 0 eşleşme. |
| Alıştırma | 12 Gemini önerisinden 10’u geçti (%83,3). K1 için 2/4, K2 için 4/4, K3 için 4/4. İki K1 önerisi sade olmayan kesirler içerdiği için elendi. |

Baskı denemesi ayrı test oturumlarında sabit kartla yapıldı. Disk taraması proje ve Windows geçici dizininde erişilebilen dosyalarla sınırlıydı. Kaynak görüntü klasörü, Git ve sanal ortam kapsam dışındaydı. İlk taramada 25, son taramada 2 erişim atlandı. Dosya imzası ve SHA-256 karşılaştırması yeniden kodlanmış farklı kopyaları ya da taramalar arasındaki geçici dosyaları dışlamaz. Uvicorn günlükleri ve canlı telefon testi bu çalışmaya dahil değil.

Önerilerin doğrulamadan geçmesi öğretmen kabulü anlamına gelmez. Örneğin K2’de “toplam kaç pay” ifadesinin ve K3’te kilogramla meyve dikme bağlamının öğretmen tarafından gözden geçirilmesi gerekir. Kabul oranı ölçülmedi.

## Yöntem ve sonraki karar

30 kurmaca kâğıt ve referans CSV’si R10 kaydı `856ef92` ile doğrulandı. Sekiz ek kontrol ayrı çekim değil, P23–P30 görüntülerinin kenar notu bölgesi beyazla örtülmüş sürümleridir. Her çiftte aynı tarayıcı ölçeği ve JPEG kalitesi kullanıldı. Maske dışındaki pikseller kodlamadan önce karşılaştırıldı. Özgün dosyalar değiştirilmedi. 38 girdinin SHA-256 değerleri ve maske sınırları ölçüm öncesinde `baf0cf8` kaydına alındı.

Chrome Canvas ile uzun kenar en çok 1024 piksel, JPEG kalitesi 0,8. Yerel FastAPI okuma yolu üzerinden 38 görüntü isteği ve üç ayrı alıştırma çağrısı tamamlandı. Maskeli kontroller 30 kâğıtlık paydaya eklenmedi. Öğrenme etkisi veya gerçek sınıf başarısı ölçülmedi.

**Öneri:** Öğretmen onayını koruyun. Önce P14 ve P09 için tek başına gelen işlem işaretlerini ve tam sayılı kesir gösterimlerini ele alın. P21 ve P27’yi sunumda insan kontrolü gerektiren iki örnek olarak gösterin. Yeni sürümü ayrı bir test serisiyle karşılaştırın.

[Kâğıt bazında sonuçlar](results.csv) · [Sekiz çift](margin_pairs.csv) · [Alıştırmalar](exercise_results.csv) · [Baskı kontrolleri](print_checks.csv) · [Sonuç özetleri](results_sha256.txt)

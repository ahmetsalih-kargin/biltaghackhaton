# KâğıtKöprü AI • Tehdit modeli

**R7 · 19 Aralık 2026 · Rabia · Prototip**

Korunan varlıklar öğrenciye ait olabilecek görüntü ve konum bilgileri, Gemini API anahtarı, işlem satırları, öğretmen onayı ve basılı çıktıdır.

**Veri akışı**

Öğretmenin tarayıcısı → yerel FastAPI sunucusu → Gemini → satır filtresi ve kesir motoru → öğretmen onayı → çalışma yaprağı. Görsel buluta çıkar. Prototipte yalnızca isimsiz, kurmaca örnekler kullanılır.

| Tehdit ve etkisi | Uygulanan kontrol | Kanıt ve kalan iş |
|---|---|---|
| **Kenar notu** modelin okuduğu işlemi değiştirebilir. | `security_guard.py` izin dışı metin içeren satırı reddeder. Öğretmen fotoğrafı satırlarla karşılaştırır. | **Kısmi.** R6 testinde komut elendi. R4’te D06a ve D06b için model uyarısız 3/4 ve 5/7 döndürdü. Kadrajlar farklıydı. R11’de aynı görüntünün notlu ve maskeli sürümlerini karşılaştır. |
| **Eski onay** düzenlenen çözüm için yanlış kart bastırabilir. | `session_store.py` düzenlemede onayı ve kartı kaldırır. Baskı için sürüm ve onay eşleşmelidir. | **Doğrulandı.** Yerel API denemesinde onaylı sürüm 200, düzenleme sonrası eski ve yeni onaysız sürümler 409 döndürdü. Eşzamanlı işlem testi R15’te. |
| **Disk veya log kalıntısı** görüntüyü ya da notu açığa çıkarabilir. | `main.py` ham gövdeyi bellekte işler, tamponu temizler ve okuma günlüğüne satır içeriğini yazmaz. | **Kısmi.** R6’da sahte model yanıtındaki not loga geçmedi. 2 MiB sınırını 1 bayt aşan istek 413 aldı. R12’de işlem sırasında ve sonrasında proje, geçici dizin ve logları tara. |
| **EXIF/GPS** çekim konumunu buluta taşıyabilir. | `static/app.js` tarayıcıda canvas üzerinden yeni JPEG üretir. Doğrudan API çağrısı bu adımı atlayabilir. | **Açık.** R13’te konum etiketli bir test görseliyle sunucu girişini ve Gemini’ye gidecek baytları karşılaştır. Üstveri kalırsa gönderimi engelle veya temizle. |
| **Anahtarın Git’e girmesi** yetkisiz kullanıma yol açabilir. | Anahtar yerel `.env` dosyasındadır. Git bu dosyayı dışlar. `.env.example` yalnızca şablondur. | **Kısmi.** `git check-ignore .env` doğrulandı. Yerel geçmişte bu dosya yolu bulunmadı. R14’te diğer dosyalar dahil geçmişi anahtar kalıplarıyla tara. Sızıntı varsa anahtarı iptal et ve yenile. |

**Sunumda vurgulanacak sınır**

Filtre, matematik gibi görünen hatalı bir okumayı ayırt edemeyebilir. Bu yüzden öğretmen işlem satırlarını kontrol edip güncel sürümü onaylamadan çalışma yaprağı basılamaz.

**Kanıtlar** · [R4 ölçümleri](../eval/dev_results.csv) · [Filtre testleri](../tests/test_security_lock.py) · [Onay kilidi testi](../tests/test_fraction_rules.py)

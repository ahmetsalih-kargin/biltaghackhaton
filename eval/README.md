# Ölçüm ve denetimler

Bu klasör, Poimon'un okuma doğruluğunu ölçen ve güvenlik/gizlilik iddialarını sınayan betikleri ve sonuçlarını içerir. Bütün denemeler **kurmaca, isimsiz kâğıtlarla** yapıldı. Kâğıt görselleri depoya girmez; yalnızca SHA-256 özetleri vardır.

Kodlar (R4, R9, R11–R15) geliştirme sırasındaki iş adımlarının numaralarıdır.

## Okuma doğruluğu

| Dosya | İçerik |
| :--- | :--- |
| [`summary.md`](summary.md), `summary.json` | **R11:** 30 kurmaca kâğıtlık okuma testi. Net, zor ve kenar notlu gruplar; ham ve filtre sonrası eşleşme, kart uyumu, süre. `/results` ekranı bu dosyadan beslenir. |
| `results.csv`, `ground_truth.csv`, `margin_pairs.csv` | R11 kâğıt bazlı sonuçlar, beklenen metinler, kenar notu maskeli/maskesiz karşılaştırma. |
| `r11_calls.jsonl`, `r11_inputs.js`, `r11_report.py`, `r11_integrity.py` | Kayıtlı model yanıtları ve bunlardan raporu API çağırmadan yeniden üreten betikler. |
| `run_30_benchmark.py` | 30 kâğıtlık ölçümü yeniden çalıştırır (`--send` ile Gemini'ye gönderir). |
| `*_sha256.txt`, `manifest_sha256.txt` | Girdi görsellerinin ve sonuç dosyalarının özetleri (sonradan değiştirilmediklerini doğrulamak için). |
| [`dev_summary.md`](dev_summary.md), `dev_results.csv`, `dev_ground_truth.csv` | **R4:** İlk okuma denemesi (6 kâğıt, 7 görsel). |

## Güvenlik ve gizlilik denetimleri

| Dosya | Denetim |
| :--- | :--- |
| `artifact_scan.py`, `artifact_report.txt`, `artifact_results.json`, `scan_during.json`, `scan_after.json` | **R12:** Ham görüntü veya not diske ya da loga kalıyor mu? İşlem sırasında ve sonrasında disk taraması. |
| `exif_audit.py`, `exif_report.txt`, `exif_results.json` | **R13:** Konum (GPS) ve Exif üstverisi sunucuya ulaşıyor mu? |
| `r14_secret_scan.py`, `secret_scan.txt` | **R14:** API anahtarı depoya, geçmişe veya istemciye sızıyor mu? |
| `r15_offline_race.py`, `offline_race_report.txt`, `offline_race_results.json` | **R15:** İnternet kesintisi, çift tıklama ve geciken yanıtlarda onay kilidi bozuluyor mu? |
| `print_checks.csv` | Düzenlemeden sonra eski sürümün yazdırılması reddediliyor mu (409)? |
| `check_neutral_language.py`, `neutral_language.txt` | **R9:** Öğrenciye giden metinlerde yargılayıcı dil var mı? |
| `exercise_results.csv` | Üretilen alıştırmaların kurallarla elenme sonuçları. |
| `progress_browser.py` | Öğrenci gelişimi ve fotoğraf kontrollerinin tarayıcı testi (Playwright ve Chrome). |

Betikler proje kökünden `python -m eval.<betik>` ile çalışır; ayrıntılar her dosyanın başındadır.

## Sınırlar

R11 ölçümü, Gemini okuma talimatı güncellenmeden önce yapıldı. Gerçek öğrenci kâğıtlarında doğruluk, öğretmen süresi ve öğrenmeye etki henüz ölçülmedi.

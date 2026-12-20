<p align="center"><img src="static/brand/logo-acik.svg" alt="Poimon" width="320"></p>

<h1 align="center">Poimon AI</h1>

<p align="center"><b>Her öğrenciye kendi kâğıdında destek.</b><br>
Öğrencinin kâğıttaki kesir çözümünden yanılgısını bulur, öğretmen onayıyla aynı gün ona özel bir çalışma yaprağı hazırlar.</p>

<p align="center">BİLTAG Hackathon 2026 · "Eğitim Eşitliğinde Yapay Zekâ" · Rabia Şenoğlu ve Ahmet Salih Karğın</p>

---

## Problem

Kalabalık bir sınıfta öğretmenin önünde 45 kâğıt vardır. Kırmızı kalem yalnızca "yanlış" der; öğrencinin **neden** yanlış yaptığını bulmak zaman ister. `1/2 + 1/4 = 1/4 + 1/4 = 2/4` yazan öğrenci payı değiştirmeyi mi unuttu, yoksa bir yarımla bir çeyreği eşit mi sanıyor? Bu ayrımı yapamayan öğrenci aynı hatayı tekrarlar. Desteğe en çok ihtiyacı olan öğrenci, öğretmenin en az zaman ayırabildiği öğrenci olur.

## Çözüm

**Yapay zekâ okur ve önerir. Kurallar hesaplar. Öğretmen karar verir.**

[![Uygulama akışı: fotoğraf, okuma, K2 teşhisi, öğretmen kontrolü](docs/gorseller/akis.jpg)](demo/video/poimon_akis.mp4)

▶ **[31 saniyelik akış videosu](demo/video/poimon_akis.mp4)** (uygulamanın ekran kaydı, kurmaca kâğıt)

1. **Fotoğraf:** Öğretmen kâğıdın fotoğrafını çeker. Görsel telefonda küçültülür, konum gibi üstveriler gönderilmeden silinir. İnternet yoksa işlem elle de girilebilir.
2. **Okuma:** Gemini 3.1 Flash-Lite el yazısını satır satır aktarır ve her soru için bir puan önerir.
3. **Kural motoru:** Python `fractions.Fraction` her adımı ayrıca hesaplar ve hatayı sekiz yanılgıdan biriyle eşleştirir. Yapay zekâ ile motor uyuşmazsa öğretmen kontrolü zorunlu olur.
4. **Öğretmen kararı:** Öğretmen satırları fotoğrafla karşılaştırır. İsterse önerilen soruyu öğrenciye sorar ("Yarım şeridi çeyreklerle kaplarsan kaç parça gerekir?") ve onaylar. Satır değişirse önceki onay düşer, yazdırma kilitlenir.
5. **Çalışma yaprağı:** Öğrenciye yanılgısına özel, tek sayfa A4 etkinlik verilir. Öğrencinin telefona ihtiyacı yoktur.

| Yanılgıya özel yaprak | Puan dışı soru varsa puan yok | Sınıf analizi |
| :---: | :---: | :---: |
| ![K2 çalışma yaprağı](docs/gorseller/yaprak_k2.jpg) | ![Boş paydada puan verilmez](docs/gorseller/puan_disi.jpg) | ![Sınıf analizi](docs/gorseller/sinif_analizi.jpg) |

Örnek yapraklar (K1–K8 öğrenci sayfası ve öğretmen anahtarı): [`demo/pdf/`](demo/pdf/)

### Sekiz yanılgı kartı

| Kart | Olası yanılgı | Kart | Olası yanılgı |
| :--- | :--- | :--- | :--- |
| K1 | Paydaları da toplama | K5 | Tam kısımları hesaba katmama |
| K2 | Paydayı değiştirirken payı sabit tutma | K6 | Tam sayıyla çarparken paydayı da çarpma |
| K3 | Bir bütünü aşan toplamda bütünü unutma | K7 | Böleni ters çevirmeden çarpma |
| K4 | Payları ve paydaları ayrı çıkarma | K8 | Toplamada bir terimi atlama |

K1–K3 toplama sorularında motorun teşhisidir; K4–K8'de motor aday kart önerir ve kart öğretmen onayıyla kesinleşir.

## Neden güvenilir?

- **Puanı yapay zekâ değil kurallar hesaplar.** Modelin önerisi yalnızca karşılaştırma içindir; sınıf hesabına öğretmenin onayladığı motor puanı girer.
- **Emin olmadığında puan vermez.** Tek bir soru bile okunamaz ya da desteklenmeyen türdeyse kâğıda 100 üzerinden puan verilmez ve kâğıt sınıf ortalamasına girmez.
- **Öğretmen fotoğrafa bakmadan puan geçmez.** Tam puanlı veya çok sorulu fotoğraflarda karşılaştırma kutusu işaretlenmeden onay verilemez.
- **Sürüm kilidi:** Her satır değişikliği yeni bir sürümdür; eski sürüme verilen onay ve yazdırma isteği reddedilir (409).

## Veri ve güvenlik

- Ham görsel diske ve loga yazılmaz; loglarda yalnızca sayılar tutulur. Oturumlar bellekte ve anonimdir (kod: bir harf + iki rakam, isim yazılamaz).
- İsteğe bağlı öğrenci gelişimi yalnızca öğretmenin tarayıcısında AES-GCM ile şifrelenir (PBKDF2-SHA256, 600.000 tur).
- Telefon erişimi PIN ile korunur; CSRF başlığı, DNS rebinding koruması, sıkı CSP ve model çağrısı hız sınırı vardır.
- Gemini'nin ücretsiz katmanında gönderilen içerik ürün iyileştirmede kullanılabilir. Bu yüzden geliştirmede yalnızca kurmaca, isimsiz kâğıtlar kullanıldı; gerçek sınıf için ücretli katman veya yerel model gerekir.

Ayrıntılar: [docs/TEKNIK.md](docs/TEKNIK.md) · Tehdit modeli: [docs/tehdit_modeli.md](docs/tehdit_modeli.md)

## Mimari

```mermaid
flowchart LR
    A["Öğrenci kâğıdı<br/>(cihazsız çözüm)"] --> B["Fotoğraf<br/>(küçültülür, üstveri silinir)<br/>veya elle giriş"]
    B --> C["Gemini 3.1 Flash-Lite<br/>satırlar + puan önerisi"]
    C --> D["İzinli karakter filtresi"]
    D --> E["Kural motoru (Fraction)<br/>K1–K8 / Doğru / Belirsiz"]
    E --> F["Karşılaştırma<br/>uyuşmazsa kontrol zorunlu"]
    C --> F
    F --> G["Öğretmen onayı<br/>(eski sürüm → 409)"]
    G --> H["Alıştırma: Gemini önerir,<br/>kurallar doğrular"]
    H --> I["A4 yaprak + öğretmen anahtarı<br/>+ tahta modu"]
    G --> J["Sınıf analizi<br/>(anonim)"]
```

Sunucu FastAPI ile öğretmenin dizüstünde çalışır; telefon aynı yerel ağdan bağlanır. Arayüz bağımsız HTML/JS'tir, dış betik yüklemez.

## Kanıt ve sınırlar

- **Otomatik testler:** `pytest` ile kural motoru, puanlama, onay kilidi, güvenlik ve tarayıcı akışları (365 test).
- **Okuma ölçümü:** 30 kurmaca kâğıtta işlemin tamamı 21 kâğıtta birebir aktarıldı; net kâğıtlarda 12'de 11, zor kâğıtlarda 10'da 5 ([eval/summary.md](eval/summary.md)). Bu ölçüm, okuma talimatı güncellenmeden önce yapıldı.
- **Henüz ölçmediklerimiz:** Gerçek öğrenci kâğıtlarında okuma doğruluğu, öğretmenin kâğıt başına harcadığı süre ve yaprağın öğrenmeye etkisi. Bunlar için iki haftalık bir okul pilotu planlıyoruz ([yol haritası](docs/yol_haritasi.md)).
- **Kapsam:** 5. sınıf kesir işlemleri. Paydaları birbirine bölünmeyen toplamalar (ör. `1/2 + 1/3`) şu an puan dışı kalır.

## Kurulum (Windows, PowerShell)

Python 3.13 ve Microsoft Edge (PDF üretimi için) gerekir.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env   # .env içine GEMINI_API_KEY yazın (boş bırakılırsa elle giriş ve çevrimdışı mod çalışır)
.\start.ps1
```

- Dizüstünde: `http://localhost:8000`
- Telefondan: `http://<dizüstünün-IP-adresi>:8000` (aynı özel ağda; ekrandaki PIN ile)

## Testler

```powershell
.venv\Scripts\python -m pytest -q                       # birim ve akış testleri
.venv\Scripts\python demo\canli_test.py --gemini 0      # çalışan sunucuya uçtan uca kontroller (Gemini çağırmaz)
.venv\Scripts\python demo\make_pdfs.py                  # K1–K8 örnek yapraklarını yeniden üretir
```

Ölçüm betikleri ve raporlar: [eval/](eval/README.md)

## Klasörler

| Klasör | İçerik |
| :--- | :--- |
| `app/` | FastAPI sunucusu, kural motoru (`fraction_engine.py`, `fraction_operations.py`), Gemini okuyucu, oturum ve onay kilidi |
| `static/` | Öğretmen ekranı, çalışma yaprağı, öğrenci gelişimi ve marka dosyaları |
| `tests/` | `pytest` testleri |
| `eval/` | Okuma ölçümü, güvenlik ve gizlilik denetimleri |
| `demo/` | Akış videosu, örnek PDF'ler, mimari şema, canlı test betiği |
| `docs/` | Teknik ayrıntılar, tehdit modeli, yol haritası |

## Ekip

- **Rabia Şenoğlu** — kural motoru ve dört işlem kartları, hibrit değerlendirme, öğrenci gelişimi, güvenlik filtreleri, ölçüm ve denetimler
- **Ahmet Salih Karğın** — sunucu ve onay kilidi, öğretmen arayüzü, Gemini entegrasyonu, çalışma yaprakları, toplu tarama

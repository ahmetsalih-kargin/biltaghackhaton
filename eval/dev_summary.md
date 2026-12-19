# R4 | KâğıtKöprü okuma denemesi

Gemini 3.1 Flash-Lite, varsayılan ayar. Projenin Python okuyucusu ve geçici satır filtresi kullanıldı. Tarayıcıdaki küçültme ve kullanıcı arayüzü bu denemeye dahil değil. Altı kurmaca kâğıttan yedi JPEG okundu. Eski D04 kullanılmadı. D04_yeni ilk bağlantı kontrolünden sonra tekrar denendi. Yedi model yanıtının ortanca süresi 4,476 saniye.

## Bulgular

Boşluklar ve satır kaydırmaları göz ardı edildi. Soru dahil tüm işlem adımları beş okunabilir örneğin üçünde eşleşti. Net örneklerde bu sayı 2/3. Soru uygulamada ayrıca seçildiği için yalnızca çözüm adımlarına bakılırsa net örnekler 3/3, okunabilir örnekler 4/5.

- D01, D02 ve D04 tam eşleşti. D03 başlangıç sorusunu atladı.
- D05 üzeri çizilen bölüme fazladan 5/4 yazdı.
- D06a ve D06b için inceleme bekleniyordu. Model ikisini de okunabilir saydı. Notsuz 3/4, notlu 5/7 döndü. Not algılandı ve metni satırlara sızmadı. Kadrajlar farklı olduğu için neden belirlenemiyor.
- CSV’de silent_error, okunamazlık uyarısı olmadan eksik veya fazla aktarımı ve okunamaz örneğe kesin yanıt verilmesini kapsıyor (4/7). Matematik dışı metin bayrağı ayrı kaydedildi. D06 için sayısal doğru cevap tanımlanmadı.

## Ekip kararı için öneri

Fotoğrafı otomatik kabul etmeyin. Soruyu ve çözümü yan yana kontrol edin. Soru ve çözüm alanları ayrı kutularda olan bir şablonla tekrar deneyin. Uyarı gelmese de belirsiz satırları elle girin. Sonraki karşılaştırmada D06'nın aynı fotoğrafında yalnızca kenar notunu maskeleyerek diğer değişkenleri sabit tutun. İkinci model ve sıcaklık karşılaştırması yapılmadı. Bu küçük deneme 30 kâğıtlık bağımsız testin yerine geçmez.

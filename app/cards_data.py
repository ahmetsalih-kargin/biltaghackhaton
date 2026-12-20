"""Soru ailesi, öğretmen soruları ve kart başlıkları (sahibi: Ahmet).

Öğrenciye giden başlıklar NÖTRDÜR: 'hata', 'yanılgı', 'zayıf' gibi kelimeler içermez (plan §6).
Öğretmene özel açıklamalar (teacher_label) yalnızca öğretmen ekranında görünür.
"""

from app import operation_cards

# Plan §4: Tek soru ailesi — paydalardan biri diğerinin katı olan iki pozitif kesir.
QUESTIONS = ["3/4 + 1/2", "1/2 + 1/4", "1/3 + 1/6", "5/6 + 1/3"]

CARDS = {
    "K1": {
        "student_title": "Payda neyi adlandırır?",
        "teacher_label": "Paydaları da toplama",
        "teacher_question": "İki yarım yan yana gelince bir bütün eder mi? Senin kuralınla kaç eder?",
    },
    "K2": {
        "student_title": "Bir yarım kaç çeyrek eder?",
        "teacher_label": "Paydayı değiştirirken payı sabit tutma",
        "teacher_question": "Yarım şeridi dört eş parçalı şeritle kaplarsan kaç parça gerekir?",
    },
    "K3": {
        "student_title": "Bir bütünü aşan parçalar nereye gider?",
        "teacher_label": "Bir bütünü aşan toplamda bütünü unutma",
        "teacher_question": "Parçaları birleştirince oluşan tam bütün nerede kaldı?",
    },
}

PATTERN_QUESTIONS = {
    "DOGRU": "Bu sonucu nasıl bulduğunu arkadaşına anlatır mısın?",
    "YANLIS": "İşlem adımlarını tekrar kontrol ettiğinde neler fark ediyorsun?",
    "BELIRSIZ": "İşlemi hangi sırayla yaptığını kendi sözlerinle anlatır mısın?",
}

# Plan §3 / taviz listesi: öğretmenin seçtiği 4 hazır gerekçe (LLM yok).
RATIONALE_OUTCOMES = {
    "confirmed_misconception": "Aynı kuralı tekrarladı",
    "transfer_error": "Ara adımda dikkatsizlik / aktarım hatası",
    "explained_correctly": "Doğru açıkladı",
    "unclear": "Açıklayamadı / belirsiz",
}

CARDS.update(operation_cards.CARDS)
CARD_CHOICES = [*CARDS, "NONE"]

# ---------- A4 çalışma yaprakları (öğrenciye gider: NÖTR dil) ----------
# Şerit tanımı: parts = eş parça sayısı, shaded = önceden boyalı parça sıraları (0'dan),
# caption = şeridin yanındaki kısa etiket. Boş "____" alanları öğrencinin dolduracağı yerlerdir.
# Kaynak: KagitKopru_AI_36_Saat.pdf s.5 ve s.9–10 (K2 yaprağı oradan, K1/K3 aynı kalıpla).
# Kartlar yarışma taslağıdır; pilot öncesi matematik öğretmeni incelemeli.
SHEETS = {
    "K1": {
        "intro": "Şeritleri boyayarak parçaların adını bul. Sonra yeni soruyu kendi başına çöz.",
        "sections": [
            {
                "title": "İki yarımı birleştir",
                "text": "Üstteki iki şeridin her birinde bir yarım boyalı. İki yarımı alttaki tek şeride yerleştir ve boya.",
                "strips": [
                    {"parts": 2, "shaded": [0], "caption": "1/2"},
                    {"parts": 2, "shaded": [0], "caption": "1/2"},
                    {"parts": 2, "shaded": [], "caption": "?"},
                ],
                "after": "İki yarım birlikte ____ bütün eder.   1/2 + 1/2 = ____",
            },
            {
                "title": "Parçanın adını söyle",
                "text": "Şerit kaç eş parçaya bölünmüş? Boyalı parçanın adını yaz.",
                "strips": [{"parts": 4, "shaded": [0], "caption": ""}],
                "after": "Eş parça sayısı: ____     Boyalı parça: 1/____",
            },
            {
                "title": "Şimdi kendin dene",
                "text": "1/2 + 1/4 işlemini şeridi boyayarak çöz. Sonucunu nasıl bulduğunu yaz veya öğretmenine anlat.",
                "strips": [{"parts": 4, "shaded": [], "caption": ""}],
                "box": True,
            },
            {
                "title": "Düşünceni açıkla",
                "text": "Bir arkadaşın \"1/2 + 1/2 = 2/4\" diyor. Şeritlerle ona ne gösterirdin?",
                "box": True,
            },
        ],
        "teacher_key": [
            "1. adım: İki yarım bir bütün eder; 1/2 + 1/2 = 1.",
            "2. adım: 4 eş parça; boyalı parça 1/4. Payda, bütünün kaç eş parçaya bölündüğünü adlandırır.",
            "3. adım (bağımsız): 1/2 + 1/4 = 3/4. Öğrenci dörtte birlik parçaları sayarak açıklasın.",
            "4. adım: İki yarım tüm şeridi doldurur; 2/4 ise şeridin yalnızca yarısıdır.",
        ],
    },
    "K2": {
        "intro": "Şeritleri boyayarak aynı miktarı farklı parçalarla göster. Sonra yeni soruyu kendi başına çöz.",
        "sections": [
            {
                "title": "Aynı uzunluğu boya",
                "text": "Üst şeridin yarısı boyalı. Alttaki şeritte aynı uzunluğu kaplayacak kadar parçayı boya.",
                "strips": [
                    {"parts": 2, "shaded": [0], "caption": "1/2"},
                    {"parts": 4, "shaded": [], "caption": "?"},
                ],
                "after": "Bir yarım, ____ tane çeyrek eder. Bunu yanındaki arkadaşına göster.",
            },
            {
                "title": "Bir çeyrek daha ekle",
                "text": "Şeritte iki çeyreği boya. Yanına bir çeyrek daha ekle. Eklediğin parçayı çizgilerle tara.",
                "strips": [{"parts": 4, "shaded": [], "caption": ""}],
                "after": "1/2 + 1/4 = ____/4 + 1/4 = ____/4",
            },
            {
                "title": "Şimdi kendin dene",
                "text": "1/3 + 1/6 işlemini çöz. İstersen aşağıdaki boş alana bir şekil çiz. Sonucunu nasıl bulduğunu yaz veya öğretmenine anlat.",
                "box": True,
            },
            {
                "title": "Düşünceni açıkla",
                "text": "Bir arkadaşın \"Yarım ile çeyrek eşittir, çünkü ikisinde de üstte 1 var\" diyor. Ona ne gösterirdin?",
                "box": True,
            },
        ],
        "teacher_key": [
            "1. adım: Bir yarım iki çeyrek eder.",
            "2. adım: 2/4 + 1/4 = 3/4.",
            "3. adım (bağımsız): 1/3 + 1/6 = 3/6 = 1/2; ikisi de kabul edilir.",
            "4. adım: Çocuk aynı büyüklükteki bütünlerin yarısını ve çeyreğini karşılaştırabilir.",
        ],
    },
    "K3": {
        "intro": "Bir bütünü dolduran parçaları say, kalanları yeni şeride taşı. Sonra yeni soruyu kendi başına çöz.",
        "sections": [
            {
                "title": "Beş çeyreği yerleştir",
                "text": "Beş çeyrek parçayı sırayla boya. İlk şerit dolunca ikinci şeride geç.",
                "strips": [
                    {"parts": 4, "shaded": [], "caption": "1. şerit"},
                    {"parts": 4, "shaded": [], "caption": "2. şerit"},
                ],
                "after": "Dolu şerit sayısı: ____     Kalan parça: ____/4     5/4 = ____ tam ____/4",
            },
            {
                "title": "Bütünü söyle",
                "text": "Önce 1/2'yi çeyreklerle yaz. Sonra 3/4 + 1/2 toplamını iki şeritte boya.",
                "strips": [
                    {"parts": 4, "shaded": [], "caption": "1. şerit"},
                    {"parts": 4, "shaded": [], "caption": "2. şerit"},
                ],
                "after": "1/2 = ____/4     3/4 + 1/2 = ____/4 = ____ tam ____/4",
            },
            {
                "title": "Şimdi kendin dene",
                "text": "5/6 + 1/3 işlemini çöz. Sonucu iki farklı biçimde yaz.",
                "strips": [
                    {"parts": 6, "shaded": [], "caption": "1. şerit"},
                    {"parts": 6, "shaded": [], "caption": "2. şerit"},
                ],
                "box": True,
                "box_small": True,
            },
            {
                "title": "Düşünceni açıkla",
                "text": "Bir arkadaşın \"5/4 = 1/4\" diyor. Şeritlerle ona ne gösterirdin?",
                "box": True,
            },
        ],
        "teacher_key": [
            "1. adım: 1 dolu şerit, 1/4 kalan; 5/4 = 1 tam 1/4.",
            "2. adım: 1/2 = 2/4; 3/4 + 1/2 = 5/4 = 1 tam 1/4.",
            "3. adım (bağımsız): 5/6 + 1/3 = 7/6 = 1 tam 1/6; her iki gösterim de kabul edilir.",
            "4. adım: Dört çeyrek bir bütün oluşturur; 5/4 bir bütünden fazladır, 1/4 ise bir bütünden azdır.",
        ],
    },
}

SHEETS.update(operation_cards.SHEETS)

# Bir hafta sonraki kalıcılık sorusu (PDF s.10) — öğretmen anahtarına eklenir.
FOLLOWUP_QUESTION = (
    "Bir litrelik şişeye 1/4 litre, ardından 1/8 litre su eklendi. Şişe başta boşsa içinde ne kadar su var? "
    "(Yanıt: 3/8 litre. İpucusuz sonuç ve açıklamayı ayrı kaydedin.)"
)


def teacher_question_for(pattern: str) -> str:
    if pattern in CARDS:
        return CARDS[pattern]["teacher_question"]
    return PATTERN_QUESTIONS.get(pattern, PATTERN_QUESTIONS["BELIRSIZ"])

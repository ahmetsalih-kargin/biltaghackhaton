"""Soru ailesi, öğretmen soruları ve kart başlıkları (sahibi: Ahmet).

Öğrenciye giden başlıklar NÖTRDÜR: 'hata', 'yanılgı', 'zayıf' gibi kelimeler içermez (plan §6).
Öğretmene özel açıklamalar (teacher_label) yalnızca öğretmen ekranında görünür.
"""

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
    "DOGRU": "Neden paydaları eşitlediğini arkadaşına tek cümleyle anlatır mısın?",
    "BELIRSIZ": "İşlemi hangi sırayla yaptığını kendi sözlerinle anlatır mısın?",
}

# Plan §3 / taviz listesi: öğretmenin seçtiği 4 hazır gerekçe (LLM yok).
RATIONALE_OUTCOMES = {
    "confirmed_misconception": "Aynı kuralı tekrarladı",
    "transfer_error": "Ara adımda dikkatsizlik / aktarım hatası",
    "explained_correctly": "Doğru açıkladı",
    "unclear": "Açıklayamadı / belirsiz",
}

CARD_CHOICES = ["K1", "K2", "K3", "NONE"]


def teacher_question_for(pattern: str) -> str:
    if pattern in CARDS:
        return CARDS[pattern]["teacher_question"]
    return PATTERN_QUESTIONS.get(pattern, PATTERN_QUESTIONS["BELIRSIZ"])

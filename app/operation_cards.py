"""Kesin aritmetikten ayrı, öğretmenin doğrulayacağı örüntüler ve yerel içerik."""
from fractions import Fraction
import re

from app.fraction_operations import evaluate

# Tamamlanmış iki taraflı eşitlikte, yalnızca görülen izden öneri üret.
_F = r"([0-9]+) */ *([0-9]+)"
_M = r"(?:([0-9]+) +(?:tam +)?)?" + _F
_SIGNS = str.maketrans({"−": "-", "×": "*", "x": "*", "X": "*", "÷": ":"})


def evidence(question, lines, diagnosis):
    """İlgili izleme konuları ve varsa tek bir kart adayı."""
    q = question.translate(_SIGNS)
    topics = []
    matches = []
    final = diagnosis.final_value
    wrong = diagnosis.pattern == "YANLIS" and len(lines) == 1 and lines[0].count("=") == 1
    value = evaluate(final)[0] if wrong else None

    def consider(code, hit):
        topics.append(code)
        if wrong and hit:
            matches.append(code)

    m = re.fullmatch(_F + r" *- *" + _F, q)
    if m:
        a, b, c, d = map(int, m.groups())
        if b > d and a > c:
            consider("K4", re.sub(" ", "", final or "") == f"{a-c}/{b-d}")

    m = re.fullmatch(_M + r" *([+-]) *" + _M, q)
    if m:
        w, a, b, op, v, c, d = m.groups()
        sign = 1 if op == "+" else -1
        if int(w or 0) + sign * int(v or 0):
            consider("K5", value == Fraction(int(a), int(b)) + sign * Fraction(int(c), int(d)))

    for order in (_F + r" *\* *([0-9]+)", r"([0-9]+) *\* *" + _F):
        m = re.fullmatch(order, q)
        if m:
            numbers = list(map(int, m.groups()))
            a, b, n = numbers if order.startswith(_F) else numbers[1:] + numbers[:1]
            if n > 1 and a:
                consider("K6", re.sub(" ", "", final or "") == f"{a*n}/{b*n}")

    m = re.fullmatch(_F + r" *: *" + _F, q)
    if m:
        a, b, c, d = map(int, m.groups())
        if a and c != d:
            consider("K7", value == Fraction(a*c, b*d))

    m = re.fullmatch(_F + r" *\+ *" + _F + r" *\+ *" + _F, q)
    if m:
        a, b, c, d, e, f = map(int, m.groups())
        if a and c and e:
            parts = [Fraction(a, b), Fraction(c, d), Fraction(e, f)]
            consider("K8", value in [sum(parts) - term for term in parts])

    info = {"topics": topics}
    if len(matches) == 1:
        code = matches[0]
        info.update(candidate=code, reason=CARDS[code]["teacher_label"] +
                    " olasılığı var. Öğrenciye nasıl düşündüğünü sorun.")
    return info


CARDS = {}
SHEETS = {}
BANK = {}


def register(code, title, label, probe, intro, parts, shaded, action, fill, reflect,
             key1, key2, key4, examples):
    CARDS[code] = dict(student_title=title, teacher_label=label, teacher_question=probe)
    BANK[code] = examples
    default, follow = examples[:2]
    SHEETS[code] = dict(
        intro=intro,
        sections=[
            dict(title="Şeritte göster", text=action,
                 strips=[dict(parts=parts, shaded=list(range(n)), caption="") for n in shaded]),
            dict(title="Adımları tamamla", text=fill, box=True, box_small=True),
            dict(title="Şimdi kendin dene", text=f"{default} = ____", box=True),
            dict(title="Düşünceni açıkla", text=reflect, box=True, box_small=True),
        ],
        teacher_key=["1. adım — " + key1, "2. adım — " + key2,
                     f"3. adım — {default} = {evaluate(default)[0]}", "4. adım — " + key4],
        followup=f"Bir hafta sonra ipucu vermeden sorunuz. {follow} = {evaluate(follow)[0]}. Yöntemini açıklamasını isteyin.")


register("K4", "Hangi parçalar kaldı?", "Payları ve paydaları ayrı çıkarma",
         "Bir yarımı altıda birlerle nasıl gösterirsin? Parça çıkarınca parçaların boyu değişir mi?",
         "Aynı boydaki parçaları kullanarak kalan miktarı göster.",
         6, [5], "Boyalı kısımdan yarım bütün kadarını çiz. Kaç altıda bir kaldı?",
         "1/2 = ____/6. Ardından 5/6 - 1/2 = ____/6 işlemini tamamla.",
         "Kalan parçaları neden hâlâ altıda bir diye adlandırıyorsun?",
         "Üç parçayı çizince iki parça kalır.", "1/2 = 3/6, kalan 2/6.",
         "Parça sayısı değişir, her bir parçanın büyüklüğü aynı kalır.",
         ["7/8 - 1/4", "5/6 - 1/3", "9/10 - 2/5", "7/9 - 1/3", "11/12 - 1/4", "5/8 - 1/2"])

register("K5", "Bütünler ve parçalar", "Tam kısımları hesaba katmama",
         "Şeritte tam dolu olan bölümü işleminde nerede gösterdin?",
         "Önce bütünleri, ardından kalan parçaları say.",
         4, [4, 1], "Alt şeride iki çeyrek daha boya. İki şeritteki toplamı söyle.",
         "1 1/4 + 2/4 = 1 + ____/4 = ____",
         "Tüm boyalı alanı tek bir kesirle nasıl yazarsın?",
         "Bir bütün ve üç çeyrek.", "1 + 3/4 = 1 3/4.", "Dört çeyrek ve üç çeyrek 7/4 eder.",
         ["2 1/5 + 3/5", "1 3/4 - 1/4", "1 2/7 + 1 3/7", "2 4/5 - 2/5", "1 3/8 + 2/8", "3 1/6 + 2/6"])

register("K6", "Aynı miktarı tekrarla", "Tam sayıyla çarparken paydayı da çarpma",
         "İki kez bir çeyrek aldığında miktar artar mı? Şeritte gösterir misin?",
         "Çarpmayı eş gruplarla modelle.",
         6, [1], "Bir altıda bir boyalı. Aynı büyüklükte iki parça daha boya.",
         "1/6 + 1/6 + 1/6 = 3 × 1/6 = ____/6",
         "1/6 ile 3/18 aynı miktarı gösterir mi? Üç tane 1/6 ile karşılaştır.",
         "Üç parça boyalı.", "3/6 = 1/2.", "3/18, 1/6 ile eşdeğer. Üç katı 3/6 olur.",
         ["2/7 × 3", "4 × 1/8", "3/8 × 2", "2 × 2/5", "1/4 × 3", "2/9 × 4"])

register("K7", "İçinde kaç grup var?", "Böleni ters çevirmeden çarpma",
         "Bir yarımın içinde kaç çeyrek var? Bu sayıyı bölme işlemiyle nasıl bulursun?",
         "Bölmede, belirli bir miktarın içine kaç grup sığdığını araştır.",
         8, [6], "Boyalı kısmı ikişer parçalık gruplara ayır. Her grup bir çeyrek eder.",
         "3/4 ÷ 1/4 = 3/4 × ____ = ____",
         "Bulduğun grup sayısını 1/4 ile çarparsan hangi miktara dönersin?",
         "Üç grup oluşur.", "3/4 × 4 = 3.", "3 × 1/4 = 3/4.",
         ["2/3 ÷ 1/6", "3/5 ÷ 2/5", "5/8 ÷ 1/4", "4/9 ÷ 2/3", "3/4 ÷ 1/2", "2/5 ÷ 1/10"])

register("K8", "Üç miktarı birleştir", "Toplamada bir terimi atlama",
         "Yazdığın toplamda üç kesrin her birini işaretleyebilir misin?",
         "Her kesri şeritte farklı bir taramayla göster.",
         8, [1], "Boyalı parçanın yanına iki sekizde bir, sonra üç sekizde bir daha ekle.",
         "1/8 + 2/8 + 3/8 = ____/8 + 3/8 = ____/8",
         "Son iki kesri önce toplarsan sonuç nasıl değişir?",
         "Altı parça işaretlenir.", "3/8 + 3/8 = 6/8.", "1/8 + 5/8 de 6/8 eder.",
         ["1/9 + 2/9 + 4/9", "1/6 + 1/3 + 1/6", "1/5 + 2/5 + 1/5", "2/7 + 1/7 + 3/7", "1/4 + 1/8 + 3/8", "1/10 + 3/10 + 2/10"])


def propose(card, avoid):
    """İlk iki soru yaprak ve kalıcılık kontrolü için ayrılır."""
    proposals = []
    for expr in BANK[card][2:]:
        if expr.translate(_SIGNS).replace(" ", "") == avoid.translate(_SIGNS).replace(" ", ""):
            continue
        answer = str(evaluate(expr)[0])
        proposals.append(dict(expr=expr, answer=answer, answer_mixed=answer, context="",
                              source="offline", valid=True, operation_card=card))
    return dict(source="offline", message="Kartınıza uygun yerel alıştırmalar.", elapsed_ms=0,
                proposals=proposals[:3], valid_count=len(proposals[:3]), rejected_count=0)

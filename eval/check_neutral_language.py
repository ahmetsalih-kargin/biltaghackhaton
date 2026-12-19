"""R9: Proje kökünden python -m eval.check_neutral_language ile çalıştırın."""
import json
from pathlib import Path

from app import cards_data, exercise_gen, security_guard, session_store


def student_fields(payload):
    for key in ("student_heading", "student_title", "intro"):
        yield key, payload[key]
    yield "üst bilgi", (
        f"Etkinlik kodu {payload['card']} • Sürüm {payload['version']} • "
        f"Kod {payload['session_code']} • Malzeme: kalem ve bu sayfa"
    )
    for i, section in enumerate(payload["sections"], 1):
        for key in ("title", "text", "after"):
            if section.get(key):
                yield f"{i}.{key}", section[key]
        for j, strip in enumerate(section.get("strips", []), 1):
            if strip.get("caption"):
                yield f"{i}.şerit{j}", strip["caption"]
            yield f"{i}.açıklama{j}", (
                f"{strip['parts']} eş parçalı şerit, {len(strip.get('shaded', []))} parça boyalı"
            )


def main():
    bank = json.loads(exercise_gen.BANK_PATH.read_text(encoding="utf-8"))
    if set(bank) != {"K1", "K2", "K3"} or any(len(pool) != 5 for pool in bank.values()):
        raise ValueError("K1, K2 ve K3 için beşer soru bekleniyor.")
    findings, counts = [], []
    for i, (card, pool) in enumerate(bank.items(), 1):
        code = f"R0{i}"
        question = cards_data.QUESTIONS[0]
        session_store.start(code, question)
        version = session_store.set_lines(code, [question, "4/6"], "manual")["version"]
        session_store.set_rationale(code, version, "confirmed_misconception")
        session_store.approve(code, version, card)
        samples = []
        for j, item in enumerate(pool, 1):
            samples.append((f"soru {j}", item["context"]))
        proposals = [exercise_gen._check(item, card) for item in pool]
        if not all(p["valid"] for p in proposals):
            raise ValueError(f"{card} için geçersiz öneri. Soru bankasını kontrol edin.")
        session_store.store_proposals(code, version, proposals)
        for index in [None, *range(len(pool))]:
            session_store.choose_exercise(code, version, index)
            payload = session_store.printable_payload(code, version)
            label = "varsayılan" if index is None else f"yaprak {index+1}"
            if index is not None and not any(
                pool[index]["context"] in s["text"] for s in payload["sections"]
            ):
                raise ValueError(f"{card} {label} içine soru yerleştirilemedi.")
            for field, value in student_fields(payload):
                # Sabit şablonun ayraçları ve cevap boşlukları sözcük değildir.
                samples.append((f"{label} / {field}", value.replace("•", " ").replace("____", " ")))
        session_store.close(code)
        start = len(findings)
        for label, text in samples:
            _, reasons = security_guard.check_student_text(text)
            if "çok uzun" in reasons:
                # Uzunluk denetimi erken döner. Kelime taraması atlanmasın.
                folded = security_guard._fold(text)
                reasons.extend(w for w, pattern in security_guard._WORDS.items() if pattern.search(folded))
            findings.extend((card, label, reason) for reason in reasons)
        counts.append(f"{card} | 1 varsayılan yaprak | 5 soru | 5 uyarlanmış yaprak | "
                      f"{len(samples)} alan | {len(findings)-start} bulgu")
    hits = sum(reason in security_guard._WORDS for _, _, reason in findings)
    report = [
        "KâğıtKöprü AI • R9 | Öğrenci metinlerinde nötr dil kontrolü",
        "",
        f"Yasaklı sözcük eşleşmesi: {hits} | Diğer filtre uyarıları: {len(findings)-hits}",
        *counts, "",
        "Taranan içerik",
        "3 varsayılan yaprak, 15 çevrimdışı soru ve bu sorularla üretilen 15 yaprak.",
        "Başlıklar, üst bilgiler, yönergeler, cevap alanlarının metinleri, şerit etiketleri",
        "ve erişilebilirlik açıklamaları tarandı. Tahta aynı bölümleri kullanır.",
        "Alan sayıları tekrarları içerir. Öğretmen anahtarı ve canlı Gemini önerileri kapsam dışıdır.",
        "",
        "Yöntem",
        "check_student_text ile Türkçe harfler, ekler ve aralıklı yazımlar denetlendi.",
        "Şablondaki • ayraçları ve cevap çizgileri taramada boşluk sayıldı.",
        "Aranan ifadeler: " + ", ".join(security_guard._WORDS) + ".",
        "Bu kontrol, listede bulunmayan dolaylı etiketlemeleri veya tüm kişi adlarını saptayamaz.",
        "", "Bulgular",
        *([f"{c} | {label} | {reason}" for c, label, reason in findings] or
          ["Taranan metinlerde yasaklı sözcük veya başka filtre uyarısı bulunmadı."]),
        "", "Tekrar çalıştırma: python -m eval.check_neutral_language",
    ]
    Path(__file__).with_name("neutral_language.txt").write_text(
        "\n".join(report) + "\n", encoding="utf-8-sig"
    )
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())

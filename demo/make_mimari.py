"""Slayt için mimari şema (Poimon renkleri): demo/mimari.svg ve demo/mimari.png.

Kullanım (C:\\kagitkopru içinde):
    .venv\\Scripts\\python demo\\make_mimari.py
PNG için Edge (headless) kullanılır; yalnızca yerel dosya açılır.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from html import escape
from pathlib import Path

DEMO = Path(__file__).resolve().parent
W, H = 1600, 900
INK, MOR, YESIL, KAGIT = "#201D50", "#5143DB", "#007E61", "#FAF9F4"
LEYLAK, NANE, SOLUK = "#B1AFFF", "#63E6BB", "#5B5878"
FONT = "'DM Sans','Segoe UI',Arial,sans-serif"

ROLE = {  # renk, etiket, açık zemin
    "giris": (SOLUK, "GİRİŞ", "#FFFFFF"),
    "yz": (MOR, "YAPAY ZEKÂ", "#F1F0FF"),
    "kural": (INK, "KURAL · DETERMİNİSTİK", "#FFFFFF"),
    "ogretmen": (YESIL, "ÖĞRETMEN", "#EAF8F2"),
    "cikti": (INK, "ÇIKTI", "#FFFFFF"),
}
ROW1 = [
    ("giris", "Öğrenci kâğıdı", ["Cihazsız, kâğıt üzerinde", "kesir toplama çözümü"]),
    ("giris", "Fotoğraf / elle giriş", ["Tarayıcıda küçültülür,", "üstveri (Exif) silinir"]),
    ("yz", "Gemini okur, önerir", ["Satırları aktarır ve puan", "önerir; karar vermez"]),
    ("kural", "Güvenlik filtresi", ["İşlem dışı yazı ve kenar", "notu satıra girmez"]),
    ("ogretmen", "Öğretmen denetler", ["Satırı düzeltirse sürüm +1,", "eski onay düşer"]),
]
ROW2 = [
    ("kural", "Kural motoru", ["Fraction ile hesap; öneriyle", "uyuşmazsa kontrol zorunlu"]),
    ("ogretmen", "Hızlı ya da detaylı", ["Hızlı onay veya isteğe", "bağlı sözlü gerekçe"]),
    ("ogretmen", "Öğretmen onayı", ["Son söz öğretmenin;", "eski sürüm → reddedilir"]),
    ("yz", "Üret → Doğrula", ["Gemini alıştırma önerir,", "kurallar eler, cevabı hesaplar"]),
    ("cikti", "A4 çalışma yaprağı", ["Kesir şeritleri, öğretmen", "anahtarı, tahta modu"]),
]
BOX_W, BOX_H, GAP, X0 = 262, 172, 44, 61
Y1, Y2 = 250, 520


def box(x: int, y: int, role: str, title: str, lines: list[str], step: int) -> str:
    color, label, fill = ROLE[role]
    out = [f'<g><rect x="{x}" y="{y}" width="{BOX_W}" height="{BOX_H}" rx="18" fill="{fill}" '
           f'stroke="{color}" stroke-width="3"/>',
           f'<rect x="{x}" y="{y}" width="{BOX_W}" height="38" rx="18" fill="{color}"/>',
           f'<rect x="{x}" y="{y + 20}" width="{BOX_W}" height="18" fill="{color}"/>',
           f'<text x="{x + 18}" y="{y + 26}" font-size="14" font-weight="700" letter-spacing="1.2" '
           f'fill="#FFFFFF">{step} · {escape(label)}</text>',
           f'<text x="{x + 18}" y="{y + 76}" font-size="23" font-weight="700" fill="{INK}">{escape(title)}</text>']
    for i, line in enumerate(lines):
        out.append(f'<text x="{x + 18}" y="{y + 110 + i * 25}" font-size="17" fill="{SOLUK}">{escape(line)}</text>')
    out.append("</g>")
    return "\n".join(out)


def arrow(x1: float, y1: float, x2: float, y2: float) -> str:
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{INK}" stroke-width="3" '
            f'marker-end="url(#ok)"/>')


def build() -> str:
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="{FONT}" role="img" aria-label="Poimon mimarisi: yapay zekâ okur ve önerir, kurallar hesaplar, öğretmen karar verir">',
             '<title>Poimon nasıl çalışır?</title>',
             f'<defs><marker id="ok" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
             f'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{INK}"/></marker></defs>',
             f'<rect width="{W}" height="{H}" fill="{KAGIT}"/>',
             f'<text x="{X0}" y="92" font-size="44" font-weight="700" fill="{INK}">Poimon nasıl çalışır?</text>',
             f'<text x="{X0}" y="140" font-size="26" fill="{SOLUK}">Yapay zekâ okur ve önerir. Kurallar hesaplar. '
             f'<tspan fill="{YESIL}" font-weight="700">Öğretmen karar verir.</tspan></text>']
    # Lejant
    lx = 1010
    for role, text in (("yz", "Yapay zekâ"), ("kural", "Kurallar"), ("ogretmen", "Öğretmen")):
        color = ROLE[role][0]
        parts.append(f'<rect x="{lx}" y="114" width="22" height="22" rx="6" fill="{color}"/>'
                     f'<text x="{lx + 32}" y="132" font-size="19" fill="{INK}">{text}</text>')
        lx += 190
    step = 1
    for i, (role, title, lines) in enumerate(ROW1):
        x = X0 + i * (BOX_W + GAP)
        parts.append(box(x, Y1, role, title, lines, step))
        step += 1
        if i < len(ROW1) - 1:
            parts.append(arrow(x + BOX_W + 4, Y1 + BOX_H / 2, x + BOX_W + GAP - 6, Y1 + BOX_H / 2))
    # Satır 1'in sonundan satır 2'nin başına dönüş oku
    last_x = X0 + 4 * (BOX_W + GAP) + BOX_W / 2
    first_x = X0 + BOX_W / 2
    ymid = (Y1 + BOX_H + Y2) / 2
    parts.append(f'<path d="M{last_x} {Y1 + BOX_H + 4} L{last_x} {ymid} L{first_x} {ymid} L{first_x} {Y2 - 8}" '
                 f'fill="none" stroke="{INK}" stroke-width="3" marker-end="url(#ok)"/>')
    for i, (role, title, lines) in enumerate(ROW2):
        x = X0 + i * (BOX_W + GAP)
        parts.append(box(x, Y2, role, title, lines, step))
        step += 1
        if i < len(ROW2) - 1:
            parts.append(arrow(x + BOX_W + 4, Y2 + BOX_H / 2, x + BOX_W + GAP - 6, Y2 + BOX_H / 2))
    # Alt bant: doğrulanmış güvenceler
    facts = ["Ham görsel ve öğrenci ismi sunucuda tutulmaz",
             "İnternet yoksa: elle giriş + soru bankası",
             "Telefon erişimi PIN'li, yalnızca özel ağda"]
    fy, fw = 770, (W - 2 * X0 - 2 * 24) / 3
    for i, fact in enumerate(facts):
        fx = X0 + i * (fw + 24)
        parts.append(f'<rect x="{fx}" y="{fy}" width="{fw}" height="64" rx="14" fill="#FFFFFF" stroke="{LEYLAK}" '
                     f'stroke-width="2"/><circle cx="{fx + 30}" cy="{fy + 32}" r="9" fill="{NANE}"/>'
                     f'<text x="{fx + 52}" y="{fy + 39}" font-size="19" fill="{INK}">{escape(fact)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    svg = build()
    (DEMO / "mimari.svg").write_text(svg, encoding="utf-8")
    edge = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p)), None)
    if not edge:
        print("SVG yazıldı; Edge bulunamadığı için PNG üretilmedi.")
        return
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "mimari.html"
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>html,body{{margin:0}}</style>{svg}',
                        encoding="utf-8")
        subprocess.run([edge, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={Path(tmp) / 'profile'}", f"--window-size={W},{H}",
                        f"--screenshot={DEMO / 'mimari.png'}", page.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    print("Yazıldı:", DEMO / "mimari.svg", DEMO / "mimari.png")


if __name__ == "__main__":
    main()

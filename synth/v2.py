"""Version-2 variation, added after the first real CVs (report notes §10b).

Real CVs had things the first generator never printed, and the fine-tuned model failed on them:
projects / theses / awards next to the jobs, quoted titles, DD/MM/YYYY dates, "EKİ 2024 –" with
nothing after the dash, "Yaz 2025", a job with only a duration ("4 yıl"), an e-mail broken over
two lines in a narrow sidebar, Europass-style "Şehir: X | Ülke: Y" lines and CEFR grids.

Everything here draws from its own random generator (`python -m synth.generate --v2`), so the
version-1 data (seed 0, the frozen test benchmark) is reproduced exactly when --v2 is off.
"""

from __future__ import annotations

import random

from synth import pools as P
from turkish import MONTHS, MONTHS_SHORT, tr_upper

V2_TEMPLATES = ["compact", "europass", "sidebar_bottom", "stacked"]
# Only with --template (kept out of the random pool so the seed-1 v2 data is reproduced exactly).
EXTRA_TEMPLATES = ["europass_labels"]

PROJECT_NAMES = {
    "software": ["Kelime Tahmin Oyunu", "Masaüstü Simülatörü", "Seyahat Rotası Öneri Uygulaması", "Kütüphane Otomasyonu",
                 "Online Sınav Sistemi", "Hava Durumu Mobil Uygulaması", "Bitirme Projesi: Akıllı Otopark Sistemi"],
    "data": ["Müşteri Kaybı Tahmin Modeli", "Twitter Duygu Analizi", "Ev Fiyatı Tahmini", "Trafik Kazası Veri Analizi",
             "Bitirme Projesi: Görüntüden Nesne Tespiti", "Satış Tahmin Panosu"],
    "marketing": ["Sosyal Medya Kampanya Analizi", "Marka Bilinirliği Araştırması", "E-posta Pazarlama Otomasyonu",
                  "Bitirme Projesi: Yerel Marka için Dijital Strateji"],
    "finance": ["Hisse Senedi Portföy Analizi", "KOBİ Nakit Akışı Modeli", "Kredi Risk Skorlama Çalışması",
                "Bitirme Projesi: Enflasyon ve Faiz İlişkisi"],
    "mechanical": ["Güneş Takip Sistemi Tasarımı", "3B Baskı ile Prototip Üretimi", "Isı Değiştirici Optimizasyonu",
                   "Bitirme Projesi: Elektrikli Araç Şasi Tasarımı", "Robot Kol Kontrolü"],
    "hr": ["Çalışan Bağlılığı Anketi", "İşe Alım Süreci İyileştirme Projesi", "Oryantasyon Programı Tasarımı",
           "Bitirme Projesi: Uzaktan Çalışma ve Verimlilik"],
}
PROJECT_BULLETS = [
    "{tool} kullanarak kullanıcı etkileşimini artıran bir uygulama geliştirdim.",
    "Beş kişilik proje ekibinin koordinasyonunu üstlendim.",
    "{tool} ile veri toplama ve ön işleme adımlarını gerçekleştirdim.",
    "Proje sonuçlarını bölüm jürisine sunarak tam puan aldım.",
    "Tasarımdan prototipe kadar tüm süreci yürüttüm.",
    "{tool} ve {tool2} kullanılarak geliştirildi.",
    "Kullanıcı testleri yapılarak arayüz iyileştirildi.",
    "Literatür taraması yaparak yöntem karşılaştırması hazırladım.",
]
THESIS_TITLES = [
    "{q0}İşletmelerin Çevresel Performanslarının Sürdürülebilirlik Göstergelerine Göre Değerlendirilmesi{q1}",
    "{q0}Derin Öğrenme ile Türkçe Metinlerde Duygu Analizi{q1}",
    "{q0}KOBİ'lerde Dijital Dönüşüm: Bir Alan Araştırması{q1}",
    "{q0}Magnezyum Alaşımlarında Seramik Kaplamaların Korozyon Davranışı{q1}",
    "{q0}Uzaktan Çalışmanın Çalışan Bağlılığına Etkisi{q1}",
    "{q0}Borsa İstanbul'da Volatilite Tahmini: GARCH Modelleri{q1}",
]
CONFERENCES = ["Uluslararası Yönetim ve Sosyal Bilimler Kongresi", "Ulusal Bilgisayar Mühendisliği Sempozyumu",
               "Uluslararası Mühendislik Araştırmaları Kongresi", "Ekonomi ve Finans Kongresi"]
AWARDS = ["Yüksek Onur Öğrencisi", "Onur Öğrencisi", "Dekanlık Onur Listesi", "Başarılı Stajyer Ödülü",
          "TEKNOFEST Finalisti", "Hackathon Birinciliği", "Akademik Başarı Ödülü"]
HEADINGS = {
    "projects": ["Projeler", "Teknik ve Araştırma Projeleri", "Kişisel Projeler", "Akademik Projeler"],
    "publications": ["Akademik Çalışmalar", "Yayınlar", "Bildiriler", "Tezler ve Bildiriler"],
    "awards": ["Onur ve Ödüller", "Ödüller", "Başarılar"],
}
CEFR = ["A2", "B1", "B2", "C1", "C2"]
ONGOING_V2 = ["", "Devam ediyor", "Halen", "Günümüz", "Hâlen"]


# ---------------------------------------------------------------- profile (content)

def augment(profile: dict, rng: random.Random, template: str) -> dict:
    """Add unlabeled sections and the rarer date forms; adjusts the label where a date form needs it."""
    lab, ext = profile["label"], profile["extra"]
    field = ext["field"]
    spec = P.FIELDS[field]
    tools = lab["skills"] or spec["skills"]
    fill = lambda t: t.format(tool=rng.choice(tools), tool2=rng.choice(tools))

    student = not lab["workExperience"] or len(lab["workExperience"]) <= 2

    def end_year(e: dict) -> int:
        return 2026 if e["endDate"] in ("present", "") else int(e["endDate"][:4])

    def start_year(e: dict) -> int:
        return int(e["startDate"][:4]) if e["startDate"] else end_year(e) - 4

    uni = next((e for e in lab["education"] if e["degree"] != "HighSchool"), lab["education"][0])
    ext["projects"] = []
    if rng.random() < (0.7 if student else 0.35):
        for name in rng.sample(PROJECT_NAMES[field], rng.randint(1, 3)):
            if rng.random() < 0.3:
                name = f"{name} ({rng.choice(['Bitirme Projesi', 'Grup Projesi', 'Kişisel Proje', 'Ders Projesi'])})"
            y = rng.randint(start_year(uni) + 1, max(start_year(uni) + 1, min(end_year(uni), 2026)))
            ext["projects"].append({
                "name": name,
                "year": y if rng.random() < 0.6 else None,
                "bullets": [fill(b) for b in rng.sample(PROJECT_BULLETS, rng.randint(1, 3))],
                "link": f"https://example.com/proje/{rng.randint(10, 999)}" if rng.random() < 0.3 else "",
            })

    has_grad = any(e["degree"] in ("Master", "PhD") for e in lab["education"])
    ext["publications"] = []
    if rng.random() < (0.6 if has_grad else 0.08):
        q0, q1 = rng.choice([("“", "”"), ('"', '"'), ("‘", "’")])
        top = lab["education"][0] if has_grad else uni
        kind = {"PhD": "Doktora Tezi", "Master": "Yüksek Lisans Tezi"}.get(top["degree"], "Lisans Bitirme Tezi")
        ext["publications"].append({"head": f"{kind} – {top['school']}", "year": end_year(top),
                                    "text": f"Tez Başlığı: {rng.choice(THESIS_TITLES).format(q0=q0, q1=q1)}"})
        if rng.random() < 0.5:
            ext["publications"].append({
                "head": f"{rng.randint(2, 12)}. {rng.choice(CONFERENCES)}",
                "year": rng.randint(start_year(top) + 1, max(start_year(top) + 1, end_year(top))),
                "text": f"Sözlü Bildiri: {rng.choice(THESIS_TITLES).format(q0=q0, q1=q1)}"})

    ext["awards"] = []
    if rng.random() < 0.25:
        for a in rng.sample(AWARDS, rng.randint(1, 2)):
            ext["awards"].append({"name": a, "year": rng.randint(start_year(uni) + 1, max(start_year(uni) + 1, end_year(uni))),
                                  "by": uni["school"] if rng.random() < 0.6 else ""})

    ext["birth"] = ""
    if rng.random() < (0.8 if template.startswith("europass") else 0.2):
        d, m, y = rng.randint(1, 28), rng.randint(1, 12), rng.randint(1975, 2004)
        ext["birth"] = rng.choice([f"{d:02d}/{m:02d}/{y}", f"{d:02d}.{m:02d}.{y}", f"{MONTHS[m - 1]} {y}"])

    # Per-job printed date overrides: a duration instead of dates, or "Yaz 2025" for a summer internship.
    ext["work_dates"] = [None] * len(lab["workExperience"])
    for i, w in enumerate(lab["workExperience"]):
        s, e = w["startDate"], w["endDate"]
        if i > 0 and e != "present" and len(s) >= 4 and len(e) >= 4 and rng.random() < 0.08:
            years = max(1, int(e[:4]) - int(s[:4]))
            ext["work_dates"][i] = f"{years} yıl" if rng.random() < 0.7 else f"{years} yıl {rng.randint(1, 11)} ay"
            w["startDate"] = w["endDate"] = ""
        elif s[:4] == e[:4] and s[5:7] in ("06", "07") and rng.random() < 0.35:
            ext["work_dates"][i] = f"{rng.choice(['Yaz', 'Yaz Dönemi', 'YAZ'])} {s[:4]}"
            w["startDate"] = w["endDate"] = s[:4]

    if template.startswith("europass"):  # Europass prints CEFR grids; the label keeps the overall level
        for x in lab["languages"]:
            x["level"] = "Ana dil" if x["language"] == "Türkçe" else rng.choice(CEFR)
        if not any(x["language"] == "Türkçe" for x in lab["languages"]) and rng.random() < 0.7:
            lab["languages"].insert(0, {"language": "Türkçe", "level": "Ana dil"})
    return profile


# ---------------------------------------------------------------- view model (print form)

def fmt_date(d: str, style: str, ongoing: str, day: int) -> str:
    if not d:
        return ""
    if d == "present":
        return ongoing
    if len(d) == 4:
        return d
    y, m = d.split("-")
    mi = int(m)
    return {
        "name": f"{MONTHS[mi - 1]} {y}", "short": f"{MONTHS_SHORT[mi - 1]} {y}",
        "short_upper": f"{tr_upper(MONTHS_SHORT[mi - 1])} {y}", "slash": f"{m}/{y}", "dot": f"{m}.{y}",
        "iso": f"{y}-{m}", "dmy": f"{day:02d}/{m}/{y}", "dmy_dot": f"{day:02d}.{m}.{y}",
    }[style]


def _split_link(link: str, rng: random.Random) -> list[str]:
    """'www.linkedin.com/in/elif-irem-aksoy' -> ['www.linkedin.com/in/', 'elif-irem-aksoy'] (narrow column)."""
    cut = link.rfind("/") + 1
    return [link[:cut], link[cut:]] if 0 < cut < len(link) and rng.random() < 0.6 else [link]


def apply(cv: dict, profile: dict, rng: random.Random) -> dict:
    """Overwrite the version-1 view model with version-2 print choices."""
    lab, ext = profile["label"], profile["extra"]
    style = rng.choice(["dmy", "dmy", "dmy_dot", "short_upper", "name", "slash", "short"])
    ongoing = rng.choice(ONGOING_V2)
    sep = rng.choice([" – ", " - ", " — "])
    first_day = rng.random() < 0.6  # Europass prints 01/MM/YYYY for month-only dates
    collapse = rng.random() < 0.7    # "2021" instead of "2021 – 2021"

    def dates(s, e):
        day = lambda: 1 if first_day else rng.randint(1, 28)
        if collapse and s and s == e:
            return fmt_date(s, style, ongoing, day())
        a, b = fmt_date(s, style, ongoing, day()), fmt_date(e, style, ongoing, day())
        if e == "present" and not b:
            return f"{a}{sep.rstrip()}"  # "EKİ 2024 –": open range means ongoing
        return f"{a}{sep}{b}" if a and b else a or b

    for e, x in zip(cv["edu"], lab["education"]):
        e["dates"] = dates(x["startDate"], x["endDate"])
        e["city"] = x["location"]
    for w, x, override in zip(cv["work"], lab["workExperience"], ext["work_dates"]):
        w["dates"] = override or dates(x["startDate"], x["endDate"])
        w["city"] = x["location"]

    email = cv["email"]
    cut = email.index("@") + 1
    cv.update({
        "v2": True,
        "projects": ext["projects"], "publications": ext["publications"], "awards": ext["awards"],
        "birth": ext["birth"],
        "h": {**cv["h"], **{k: (tr_upper(v) if cv["h"]["work"].isupper() else v)
                             for k, v in ((k, rng.choice(v)) for k, v in HEADINGS.items())}},
        "extras_after_work": rng.random() < 0.6,
        "bullet_char": rng.choice(["ul", "•", "-", "", "–"]),
        "email_parts": [email[:cut], email[cut:]],
        "name_parts": cv["name"].rsplit(" ", 1) if " " in cv["name"] else [cv["name"]],
        "city_fmt": rng.choice(["Şehir: {c} | Ülke: Türkiye", "{c}, Türkiye", "{c}"]),
        "link_parts": [_split_link(l, rng) for l in cv["links"]],
        "lang_items": lab["languages"],
        "europass_logo": rng.random() < 0.7,
        "cefr_note": rng.random() < 0.5,
    })
    if rng.random() < 0.3:  # e-mail on one line after all
        cv["email_parts"] = [email]
    return cv

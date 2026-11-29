"""Rule-based generator of synthetic Turkish CV profiles.

A profile is {"id", "label", "extra"}:
- "label" follows the extraction schema in prompts.py, except that work entries carry the
  description text as a list of lines ("description") instead of "descriptionLines". The line
  pointers depend on the extracted text, so they are filled in after rendering + extraction.
- "extra" holds things that are printed but not labeled (summary, certificates, hobbies) and
  the printed form of some labeled values (e.g. "Kadıköy, İstanbul" for currentLocation "İstanbul").

Dates in the label are normalized ("2019-09", "2019", "present"); the renderer decides how
they are printed ("Eylül 2019", "09/2019", "Halen", ...).
"""

from __future__ import annotations

import random

from synth import pools as P
from turkish import ascii_fold, tr_lower, tr_upper

NOW = (2026, 11)  # (year, month) used as "today" for ongoing entries
DEGREE_WORDS = {"HighSchool": "Lise", "Associate": "Önlisans", "Bachelor": "Lisans",
                "Master": "Yüksek Lisans", "PhD": "Doktora"}


def _ym(year: int, month: int, precision: str) -> str:
    return f"{year:04d}" if precision == "year" else f"{year:04d}-{month:02d}"


def _add_months(year: int, month: int, n: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + n
    return total // 12, total % 12 + 1


def _before_now(ym: tuple[int, int]) -> bool:
    return ym < NOW


def _name(rng: random.Random) -> tuple[str, str, str]:
    first = rng.choice(P.FIRST_NAMES_F if rng.random() < 0.5 else P.FIRST_NAMES_M)
    if rng.random() < 0.12:
        first = f"{first} {rng.choice(P.SECOND_NAMES)}"
    last = rng.choice(P.SURNAMES)
    return first, last, f"{first} {last}"


def _email(rng: random.Random, first: str, last: str) -> str:
    f = tr_lower(ascii_fold(first.split()[0]))
    l = tr_lower(ascii_fold(last))
    user = rng.choice([f"{f}.{l}", f"{f}{l}", f"{f[0]}{l}", f"{f}_{l}", f"{f}.{l}{rng.randint(1, 99)}",
                       f"{f}{l}{rng.randint(80, 99)}"])
    domain = rng.choices(["gmail.com", "hotmail.com", "outlook.com", "yandex.com", "icloud.com", "yahoo.com"],
                         [55, 15, 12, 8, 5, 5])[0]
    return f"{user}@{domain}"


def _phone(rng: random.Random) -> str:
    op = rng.choice([530, 531, 532, 533, 535, 536, 537, 538, 539, 541, 542, 543, 544, 545, 546, 505, 506, 507, 551, 552, 553, 554, 555])
    a, b, c = rng.randint(100, 999), rng.randint(10, 99), rng.randint(10, 99)
    fmt = rng.choice([
        "+90 {op} {a} {b} {c}", "0{op} {a} {b} {c}", "0 ({op}) {a} {b} {c}", "+90 ({op}) {a} {b}{c}",
        "0{op}{a}{b}{c}", "+90{op}{a}{b}{c}", "0{op}-{a}-{b}-{c}", "+90 {op} {a} {b}{c}",
    ])
    return fmt.format(op=op, a=a, b=b, c=c)


def _links(rng: random.Random, first: str, last: str, field: str) -> list[str]:
    handle = tr_lower(ascii_fold(first.split()[0] + last))
    prefix = rng.choice(["", "", "https://", "https://www.", "www."])
    links = []
    if rng.random() < 0.7:
        links.append(f"{prefix}linkedin.com/in/{handle}")
    if field in ("software", "data") and rng.random() < 0.6:
        links.append(f"{prefix.replace('www.', '')}github.com/{handle}")
    if rng.random() < 0.08:
        links.append(f"{prefix}{handle}.dev" if field == "software" else f"{prefix}{handle}.com")
    return links


def _education(rng: random.Random, field: str, grad_year: int, months: bool) -> list[dict]:
    """Education entries, newest first. grad_year is the bachelor/associate graduation year."""
    prec = "month" if months else "year"
    spec = P.FIELDS[field]
    entries = []
    gpa_style = rng.choice(["4", "4", "100", "none", "none"])

    def gpa() -> str:
        if gpa_style == "none" or rng.random() < 0.3:
            return ""
        if gpa_style == "100":
            return f"{rng.randint(65, 95)}/100" if rng.random() < 0.7 else f"{rng.randint(65, 95)}"
        g = rng.uniform(2.3, 3.95)
        return rng.choice([f"{g:.2f}/4.00", f"{g:.2f} / 4.00", f"{g:.2f}/4", f"{g:.2f}".replace(".", ",") + "/4,00", f"{g:.2f}"])

    with_loc = rng.random() < 0.45
    associate = rng.random() < 0.08
    uni, uni_city = rng.choice(P.UNIVERSITIES)

    # Graduate degrees (after the bachelor).
    m_start = grad_year + rng.choice([0, 0, 1, 2])
    if not associate and _before_now((m_start, 9)) and rng.random() < 0.3:
        m_uni, m_city = rng.choice(P.UNIVERSITIES) if rng.random() < 0.5 else (uni, uni_city)
        m_end = m_start + 2
        ongoing = not _before_now((m_end, 6))
        if rng.random() < 0.15 and m_end + 1 < NOW[0]:
            p_start, p_end = m_end, m_end + rng.randint(4, 5)
            p_ongoing = not _before_now((p_end, 6))
            entries.append({
                "school": m_uni, "degree": "PhD", "major": rng.choice(spec["masters"]),
                "startDate": _ym(p_start, 9, prec), "endDate": "present" if p_ongoing else _ym(p_end, 6, prec),
                "gpa": gpa(), "location": m_city if with_loc else "",
            })
        entries.append({
            "school": m_uni, "degree": "Master", "major": rng.choice(spec["masters"]),
            "startDate": _ym(m_start, 9, prec), "endDate": "present" if ongoing else _ym(m_end, 6, prec),
            "gpa": gpa(), "location": m_city if with_loc else "",
        })

    if associate:
        city = rng.choice(P.CITIES)
        entries.append({
            "school": f"{uni.replace(' Üniversitesi', '')} Üniversitesi {rng.choice(P.VOCATIONAL_SCHOOLS)}",
            "degree": "Associate", "major": rng.choice(["Bilgisayar Programcılığı", "Muhasebe ve Vergi Uygulamaları",
                                                        "Makine", "Halkla İlişkiler", "İşletme Yönetimi"]),
            "startDate": _ym(grad_year - 2, 9, prec), "endDate": _ym(grad_year, 6, prec),
            "gpa": gpa(), "location": uni_city if with_loc else "",
        })
    else:
        years = 5 if rng.random() < 0.25 else 4  # many Turkish universities have a prep year
        ongoing = not _before_now((grad_year, 6))
        entries.append({
            "school": uni, "degree": "Bachelor", "major": rng.choice(spec["majors"]),
            "startDate": _ym(grad_year - years, 9, prec), "endDate": "present" if ongoing else _ym(grad_year, 6, prec),
            "gpa": gpa(), "location": uni_city if with_loc else "",
        })

    if rng.random() < 0.45:
        city = rng.choice(P.CITIES)
        kind = rng.choice(P.HIGH_SCHOOL_KINDS)
        name = rng.choice([f"{city} {kind}", f"{rng.choice(P.SURNAMES)} {kind}", f"Atatürk {kind}", f"Cumhuriyet {kind}"])
        hs_end = grad_year - (2 if associate else 4) - rng.choice([0, 0, 1])
        entries.append({
            "school": name, "degree": "HighSchool", "major": "",
            "startDate": _ym(hs_end - 4, 9, prec) if rng.random() < 0.6 else "", "endDate": _ym(hs_end, 6, prec),
            "gpa": f"{rng.randint(70, 99)}/100" if gpa_style != "none" and rng.random() < 0.3 else "",
            "location": city if with_loc else "",
        })
    return entries


def _bullets(rng: random.Random, field: str, skills: list[str], n: int, used: set[str]) -> list[str]:
    """n bullet lines, preferring templates not yet used in this CV (repeats only when the pool runs out)."""
    spec = P.FIELDS[field]
    tools = [s for s in skills if s in spec["skills"]] or spec["skills"]
    fresh = [b for b in spec["bullets"] if b not in used]
    pool = rng.sample(fresh, min(n, len(fresh)))
    pool += rng.sample([b for b in spec["bullets"] if b not in pool], n - len(pool))
    used.update(pool)
    return [tpl.format(tool=rng.choice(tools)) + rng.choice(["", "", "", "."]) for tpl in pool]


def _work(rng: random.Random, field: str, grad_year: int, skills: list[str], months: bool) -> list[dict]:
    """Work entries, newest first."""
    spec = P.FIELDS[field]
    prec = "month" if months else "year"
    with_loc = rng.random() < 0.5
    desc_style = rng.choice(["bullets", "bullets", "bullets", "sentence", "none"])
    jobs = []
    used: set[str] = set()

    def entry(company, position, start, end, ongoing):
        if desc_style == "none" or rng.random() < 0.1:
            desc = []
        elif desc_style == "sentence":
            desc = [" ".join(b.rstrip(".") + "." for b in _bullets(rng, field, skills, rng.randint(1, 2), used))]
        else:
            desc = _bullets(rng, field, skills, rng.randint(2, 5), used)
        return {
            "company": company, "position": position,
            "startDate": _ym(*start, prec), "endDate": "present" if ongoing else _ym(*end, prec),
            "location": rng.choice(P.CITIES[:6]) if with_loc else "", "description": desc,
        }

    # Internships in the summers before graduation.
    for k in range(rng.choice([0, 1, 1, 2])):
        y = grad_year - 1 - k
        start = (y, rng.choice([6, 7]))
        end = _add_months(*start, rng.choice([1, 2]))
        if _before_now(end):
            jobs.append(entry(rng.choice(spec["companies"]), rng.choice(spec["intern"]), start, end, False))

    # Full-time jobs after graduation.
    cur = _add_months(grad_year, 6, rng.randint(1, 8))
    n_jobs = 0
    while _before_now(cur) and n_jobs < 5:
        dur = rng.randint(8, 48)
        end = _add_months(*cur, dur)
        ongoing = not _before_now(end) or (rng.random() < 0.15 and n_jobs >= 1)
        level = "junior" if n_jobs < 2 and cur[0] - grad_year < 4 else "senior"
        jobs.append(entry(rng.choice(spec["companies"]), rng.choice(spec[level]), cur, end, ongoing))
        n_jobs += 1
        if ongoing:
            break
        cur = _add_months(*end, rng.randint(0, 6))

    jobs.reverse()
    return jobs


def _capitalize(s: str) -> str:
    return tr_upper(s[:1]) + s[1:]


def random_profile(rng: random.Random, cv_id: str) -> dict:
    field = rng.choices(list(P.FIELD_WEIGHTS), list(P.FIELD_WEIGHTS.values()))[0]
    spec = P.FIELDS[field]
    first, last, name = _name(rng)
    grad_year = rng.randint(2006, NOW[0] + 1)  # some are still students
    months = rng.random() < 0.8

    skills = rng.sample(spec["skills"], rng.randint(4, min(12, len(spec["skills"]))))
    if rng.random() < 0.3:
        skills += rng.sample(["Microsoft Office", "Takım Çalışması", "Problem Çözme", "Zaman Yönetimi", "Liderlik",
                              "Etkili İletişim", "Proje Yönetimi", "Jira"], rng.randint(1, 3))

    level_style = rng.choice(P.LEVEL_STYLES)
    langs = []
    if rng.random() < 0.4:
        langs.append({"language": "Türkçe", "level": "Anadil"})
    others = ["İngilizce"] if rng.random() < 0.95 else []
    if rng.random() < 0.35:
        others += [rng.choices(P.LANGUAGES[1:], P.LANGUAGE_WEIGHTS[1:])[0]]
    for lang in dict.fromkeys(others):
        langs.append({"language": lang, "level": rng.choice(level_style) if rng.random() < 0.9 else ""})

    city = rng.choices(P.CITIES, P.CITY_WEIGHTS)[0]
    has_loc = rng.random() < 0.75
    loc_text = ""
    if has_loc:
        district = rng.choice(P.DISTRICTS.get(city, [""]))
        loc_text = rng.choice([city, f"{city}, Türkiye", f"{district}, {city}" if district else city,
                               f"{district} / {city}" if district else f"{city} / Türkiye"])

    education = _education(rng, field, grad_year, months)
    work = _work(rng, field, grad_year, skills, months)
    years = max(1, NOW[0] - grad_year)

    label = {
        "basicInfo": {
            "name": name if rng.random() < 0.8 else tr_upper(name),  # printed as written
            "email": _email(rng, first, last),
            "phone": _phone(rng) if rng.random() < 0.95 else "",
            "currentLocation": city if has_loc else "",
            "headline": rng.choice(spec["headlines"]) if work and rng.random() < 0.65 else "",
            "links": _links(rng, first, last, field),
        },
        "skills": skills,
        "languages": langs,
        "education": education,
        "workExperience": work,
    }
    extra = {
        "field": field,
        "locationText": loc_text,
        "summary": _capitalize(rng.choice(P.SUMMARIES).format(years=years, field_word=P.FIELD_WORDS[field]))
        if work and rng.random() < 0.6 else "",
        "certificates": rng.sample(P.CERTIFICATES[field], rng.randint(1, 2)) if rng.random() < 0.35 else [],
        "hobbies": rng.sample(P.HOBBIES, rng.randint(2, 4)) if rng.random() < 0.3 else [],
        "references": rng.random() < 0.25,  # prints "Referanslar: İstenildiğinde verilecektir."
    }
    return {"id": cv_id, "label": label, "extra": extra}


def task_labels(label: dict) -> dict[str, dict]:
    """Split a full label into the three task outputs of prompts.py (work keeps description text)."""
    return {
        "basic": {"basicInfo": label["basicInfo"], "skills": label["skills"], "languages": label["languages"]},
        "education": {"education": label["education"]},
        "work": {"workExperience": label["workExperience"]},
    }

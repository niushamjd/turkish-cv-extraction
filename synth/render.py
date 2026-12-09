"""Render a profile to PDF: profile -> view model (printed strings) -> Jinja2 HTML -> PyMuPDF Story.

All print-time variation (date format, headings, separators, colours, template) is drawn from
the CV's own random generator, so the same seed always gives the same PDF.
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Callable

import pymupdf as fitz
from jinja2 import Environment, FileSystemLoader

from synth import v2 as V2
from synth.v2 import EXTRA_TEMPLATES, V2_TEMPLATES
from turkish import MONTHS, MONTHS_SHORT, tr_upper

TEMPLATE_DIR = Path(__file__).parent / "templates"
TEMPLATES = ["banner", "classic", "sidebar", "timeline"]  # version 1: fixed, so seed-0 data stays reproducible
ALL_TEMPLATES = TEMPLATES + V2_TEMPLATES  # random pool with --v2
_env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=True, trim_blocks=True, lstrip_blocks=True)

HEADINGS = {
    "contact": ["İletişim", "İletişim Bilgileri", "Kişisel Bilgiler"],
    "summary": ["Hakkımda", "Özet", "Profil", "Kariyer Hedefi", "Profesyonel Özet"],
    "work": ["İş Deneyimi", "Deneyim", "Profesyonel Deneyim", "İş Tecrübesi", "Çalışma Deneyimi"],
    "education": ["Eğitim", "Eğitim Bilgileri", "Öğrenim", "Eğitim Durumu"],
    "skills": ["Yetenekler", "Beceriler", "Teknik Beceriler", "Yetkinlikler", "Bilgisayar Bilgisi"],
    "languages": ["Yabancı Diller", "Diller", "Dil Bilgisi"],
    "certificates": ["Sertifikalar", "Sertifikalar ve Kurslar", "Kurslar ve Sertifikalar"],
    "hobbies": ["Hobiler", "İlgi Alanları"],
    "references": ["Referanslar"],
}
ONGOING = ["Halen", "Devam ediyor", "Günümüz", "Present", "Hâlen", "Devam Ediyor"]
GPA_PREFIX = ["GNO: ", "Not Ortalaması: ", "Ortalama: ", "GPA: ", "Genel Not Ortalaması: "]
ACCENTS = ["#1f3a5f", "#2e5e4e", "#6b2737", "#333333", "#3b4a8c", "#7a4b00", "#005f73"]


def fmt_date(d: str, style: str, ongoing: str) -> str:
    if not d:
        return ""
    if d == "present":
        return ongoing
    if len(d) == 4:
        return d
    y, m = d.split("-")
    mi = int(m)
    return {
        "name": f"{MONTHS[mi - 1]} {y}",
        "short": f"{MONTHS_SHORT[mi - 1]} {y}",
        "slash": f"{m}/{y}",
        "dot": f"{m}.{y}",
        "iso": f"{y}-{m}",
        "slash_noz": f"{mi}/{y}",
    }[style]


def view_model(profile: dict, rng: random.Random) -> dict:
    lab, ext = profile["label"], profile["extra"]
    b = lab["basicInfo"]
    date_style = rng.choice(["name", "name", "short", "slash", "slash", "dot", "iso", "slash_noz"])
    ongoing = rng.choice(ONGOING)
    sep = rng.choice([" - ", " – ", " — ", " / ", " – "])
    upper = rng.random() < 0.4
    h = {k: rng.choice(v) for k, v in HEADINGS.items()}
    if upper:
        h = {k: tr_upper(v) for k, v in h.items()}

    def rng_dates(s, e):
        s, e = fmt_date(s, date_style, ongoing), fmt_date(e, date_style, ongoing)
        return f"{s}{sep}{e}" if s and e else s or e

    degree_style = rng.choice(["comma", "paren", "lines"])
    degree_words = {"HighSchool": "Lise", "Associate": "Önlisans", "Bachelor": "Lisans",
                    "Master": "Yüksek Lisans", "PhD": "Doktora", "Other": ""}
    gpa_prefix = rng.choice(GPA_PREFIX)
    edu = []
    for e in lab["education"]:
        word = degree_words[e["degree"]]
        if not e["major"]:
            degree_line = word if e["degree"] != "HighSchool" or rng.random() < 0.5 else ""
        elif degree_style == "comma":
            degree_line = f"{e['major']}, {word}"
        elif degree_style == "paren":
            degree_line = f"{e['major']} ({word})"
        else:
            degree_line = f"{word} – {e['major']}"
        edu.append({
            "school": e["school"], "degree_line": degree_line,
            "dates": rng_dates(e["startDate"], e["endDate"]),
            "gpa": f"{gpa_prefix}{e['gpa']}" if e["gpa"] else "", "location": e["location"],
        })

    work = [{
        "company": w["company"], "position": w["position"],
        "dates": rng_dates(w["startDate"], w["endDate"]), "location": w["location"],
        "bullets": w["description"],
    } for w in lab["workExperience"]]

    lvl_fmt = rng.choice(["{l}: {v}", "{l} – {v}", "{l} ({v})", "{l} - {v}"])
    langs = [lvl_fmt.format(l=x["language"], v=x["level"]) if x["level"] else x["language"] for x in lab["languages"]]

    contact = [x for x in [b["email"], b["phone"], ext["locationText"]] + b["links"] if x]
    students_first = not work or rng.random() < 0.15
    return {
        "name": b["name"],
        "headline": b["headline"],
        "contact": contact,
        "contact_labels": rng.random() < 0.4,
        "email": b["email"], "phone": b["phone"], "location": ext["locationText"], "links": b["links"],
        "summary": ext["summary"],
        "h": h,
        "edu": edu,
        "work": work,
        "skills": lab["skills"],
        "skills_inline": rng.random() < 0.5,
        "skills_sep": rng.choice([", ", " • ", " | ", ", "]),
        "langs": langs,
        "certs": ext["certificates"],
        "hobbies": ext["hobbies"],
        "references": ext["references"],
        "order": ["edu", "work"] if students_first else ["work", "edu"],
        "accent": rng.choice(ACCENTS),
        "font": rng.choice(["sans-serif", "sans-serif", "serif"]),
        "size": rng.choice([9.5, 10, 10.5, 11]),
        "bullet_char": rng.choice(["ul", "ul", "•", "-", "▪"]),
    }



def html_to_pdf(html: str, path: Path, margin: float = 40, max_pages: int = 6) -> int:
    """Lay out HTML on A4 pages with PyMuPDF; returns the page count."""
    story = fitz.Story(html)
    writer = fitz.DocumentWriter(str(path))
    page = fitz.paper_rect("a4")
    where = page + (margin, margin, -margin, -margin)
    n, more = 0, 1
    while more:
        if n >= max_pages:
            writer.close()
            raise LayoutError(f"layout did not finish within {max_pages} pages")
        dev = writer.begin_page(page)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
        n += 1
    writer.close()
    # Story embeds whole fonts (~150 KB per CV); keep only the glyphs used.
    with fitz.open(path) as doc:
        doc.subset_fonts()
        doc.save(str(path) + ".tmp", garbage=4, deflate=True)
    Path(str(path) + ".tmp").replace(path)
    return n


class LayoutError(RuntimeError):
    """Raised when content cannot be laid out (e.g. a table cell taller than a page)."""


# Templates built as one big table row: MuPDF cannot split a row across pages, so they must fit on one.
ONE_PAGE = {"sidebar", "banner", "sidebar_bottom"}


def render_pdf(profile: dict, path: Path, rng: random.Random, template: str | None = None,
               accept: Callable[[Path], bool] | None = None, v2_rng: random.Random | None = None) -> dict:
    """Render to `path`. A layout that fails is retried with smaller fonts (which moves the page
    breaks), then with the other multi-page templates; the returned dict says what was used.
    With `v2_rng` (profile already passed through synth.v2.augment) the version-2 print choices
    and templates are used.
    `accept(path)` can reject a finished PDF: MuPDF's Story occasionally drops a block at a page
    break without any error, which only a check of the text against the label reveals."""
    template = template or rng.choice(TEMPLATES)
    cv = view_model(profile, rng)
    if v2_rng:
        cv = V2.apply(cv, profile, v2_rng)
    size = cv["size"]
    attempts = [(template, s) for s in (size, size - 0.5, size - 1, size - 1.5)]
    pool = ALL_TEMPLATES if v2_rng else TEMPLATES
    attempts += [(t, size) for t in pool if t not in ONE_PAGE and t != template]
    for tpl, size in attempts:
        html = _env.get_template(f"{tpl}.html").render(cv={**cv, "size": size})
        try:
            pages = html_to_pdf(html, path, max_pages=6)
        except LayoutError:
            continue
        if tpl in ("sidebar", "sidebar_bottom") and pages > 1:
            continue
        if accept and not accept(path):
            continue
        return {"template": tpl, "pages": pages, "font_size": size, "html": html}
    raise LayoutError(f"{profile['id']}: no template could lay this CV out")

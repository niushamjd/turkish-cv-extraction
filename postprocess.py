"""Rule-based clean-up of model output: dates to "YYYY-MM"/"YYYY"/"present", degrees to the schema labels.

The prompts already ask for these formats, but small models often copy the printed form
("Eylül 2019", "07/2018", "Lisans"). These rules only change the format of a value the model
already extracted; they never add information. Scored separately (method name + "+norm"),
so the raw and the cleaned numbers can both be reported.

    python -m postprocess results/vlm-qwen2.5vl-3b            # writes results/vlm-qwen2.5vl-3b+norm/
    python -m evaluate results/vlm-qwen2.5vl-3b+norm
"""

from __future__ import annotations

import argparse
import copy
import json
import re
from pathlib import Path

from turkish import MONTHS, MONTHS_SHORT, ascii_fold, tr_lower

PRESENT = ("present", "halen", "devam", "günümüz", "gunumuz", "şu an", "su an", "hâlâ", "hala",
           "current", "now", "ongoing")

# month word -> number; full names, 3-letter forms and ASCII-folded spellings ("Subat", "Agu")
_MONTH = {}
for i, (full, short) in enumerate(zip(MONTHS, MONTHS_SHORT), 1):
    for w in (full, short):
        _MONTH[tr_lower(w)] = i
        _MONTH[ascii_fold(tr_lower(w))] = i
for i, w in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                       "september", "october", "november", "december"], 1):
    _MONTH[w] = _MONTH[w[:3]] = i

_YEAR = r"((?:19|20)\d\d)"
_ISO = re.compile(rf"^{_YEAR}-(\d{{1,2}})$")                              # 2019-9, 2019-09
_NUM_MY = re.compile(rf"^(\d{{1,2}})\s*[/.\-]\s*{_YEAR}$")                # 09/2019, 9.2019
_NUM_DMY = re.compile(rf"^\d{{1,2}}\s*[/.\-]\s*(\d{{1,2}})\s*[/.\-]\s*{_YEAR}$")  # 01/09/2019
_WORD_MY = re.compile(rf"^([^\W\d_]+)\.?\s*,?\s*{_YEAR}$")                # Eylül 2019, Eyl. 2019
_ANY_YEAR = re.compile(rf"{_YEAR}")


def _ym(year: str, month: int | str) -> str:
    month = int(month)
    return f"{year}-{month:02d}" if 1 <= month <= 12 else year


def normalize_date(v):
    """'Eylül 2019' / '09/2019' / '01.09.2019' -> '2019-09'; 'Halen' -> 'present'; '2019' stays.
    A value without a recognisable date (e.g. '4 yıl') is returned unchanged."""
    if not isinstance(v, str) or not v.strip():
        return v
    s = tr_lower(v.strip().strip("-–— "))
    if not s or any(p in s for p in PRESENT):
        return "present" if s else v
    if re.fullmatch(_YEAR, s):
        return s
    if m := _ISO.match(s):
        return _ym(m[1], m[2])
    if m := _NUM_DMY.match(s):
        return _ym(m[2], m[1])
    if m := _NUM_MY.match(s):
        return _ym(m[2], m[1])
    if (m := _WORD_MY.match(s)) and (m[1] in _MONTH or ascii_fold(m[1]) in _MONTH):
        return _ym(m[2], _MONTH.get(m[1]) or _MONTH[ascii_fold(m[1])])
    if len(years := _ANY_YEAR.findall(s)) == 1:     # "Yaz 2025", "2025 Bahar" -> year only
        return years[0]
    return v


DEGREES = ("HighSchool", "Associate", "Bachelor", "Master", "PhD", "Other")
# checked in order: "yüksek lisans" and "önlisans" both contain "lisans"
_DEGREE_RULES = [
    ("PhD", ("doktora", "phd", "ph.d", "doctor")),
    ("Master", ("yüksek lisans", "yükseklisans", "yuksek lisans", "yukseklisans", "master", "mba",
                "msc", "m.sc", "m.s.", "tezli", "tezsiz")),
    ("Associate", ("önlisans", "ön lisans", "onlisans", "on lisans", "associate", "meslek yüksekokulu", "myo")),
    ("Bachelor", ("lisans", "bachelor", "bsc", "b.sc", "b.s.", "licence")),
    ("HighSchool", ("lise", "high school", "highschool")),
]


def normalize_degree(v):
    """'Yüksek Lisans' -> 'Master', 'Lisans' -> 'Bachelor', 'Lise' -> 'HighSchool', ...
    Unknown values (e.g. a major put into the degree field) are returned unchanged."""
    if not isinstance(v, str) or not v.strip() or v in DEGREES:
        return v
    s = tr_lower(v)
    for label, keys in _DEGREE_RULES:
        if any(re.search(rf"(?<!\w){re.escape(k)}", s) for k in keys):
            return label
    return v


def normalize_prediction(task: str, pred):
    """A copy of one task's parsed prediction with dates and degrees normalized (None stays None)."""
    if not isinstance(pred, dict):
        return pred
    pred = copy.deepcopy(pred)
    key = {"education": "education", "work": "workExperience"}.get(task)
    for entry in (pred.get(key) or []) if key else []:
        if not isinstance(entry, dict):
            continue
        for f in ("startDate", "endDate"):
            if f in entry:
                entry[f] = normalize_date(entry[f])
        if task == "education" and "degree" in entry:
            entry["degree"] = normalize_degree(entry["degree"])
    return pred


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path, help="results/<method>")
    ap.add_argument("--out", type=Path, help="default: <src>+norm")
    args = ap.parse_args()
    out = args.out or args.src.with_name(args.src.name + "+norm")
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in sorted(args.src.glob("*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        r["prediction"] = {t: normalize_prediction(t, p) for t, p in r["prediction"].items()}
        r["method"] = out.name
        r.setdefault("meta", {})["postprocess"] = "postprocess.py (dates, degrees)"
        (out / f.name).write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        n += 1
    print(f"{n} results -> {out}")


if __name__ == "__main__":
    main()

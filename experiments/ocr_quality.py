"""How much does the OCR path lose compared to the PDF text layer?

For scanned copies made by synth/scan.py, compares OCR output to the original text layer:
- CER: character error rate of the OCR text in reading order vs. the text-layer lines
  (whitespace removed), so recognition and ordering errors both count.
- label recall: share of labeled values (same list as the generator's grounding check)
  that are still found in the OCR text -> upper bound for any model working from OCR.
- pointer alignment: share of CVs whose descriptionLines can still be built from OCR lines.

    python -m experiments.ocr_quality data/synth --level light --n 100
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from extract import extract_lines
from synth.labels import AlignmentError, description_pointers
from synth.profiles import task_labels
from turkish import normalize_pdf_text


def _flat(lines: list[str]) -> str:
    return re.sub(r"\s+", "", normalize_pdf_text("".join(lines)))


def label_values(label: dict) -> list[tuple[str, str]]:
    b = label["basicInfo"]
    vals = [("name", b["name"]), ("email", b["email"]), ("phone", b["phone"]), ("headline", b["headline"])]
    vals += [("link", x) for x in b["links"]] + [("skill", x) for x in label["skills"]]
    vals += [("language", x["language"]) for x in label["languages"]] + [("level", x["level"]) for x in label["languages"]]
    for e in label["education"]:
        vals += [("school", e["school"]), ("major", e["major"]), ("gpa", e["gpa"])]
    for w in label["workExperience"]:
        vals += [("company", w["company"]), ("position", w["position"])]
        vals += [("description", d) for d in w["description"]]
    return [(k, v) for k, v in vals if v]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("--level", default="light")
    ap.add_argument("--n", type=int, default=100)
    args = ap.parse_args()
    scan_dir = args.data_dir / f"scan_{args.level}"
    ids = sorted(p.stem for p in scan_dir.glob("*.pdf"))[: args.n]

    edits = chars = 0
    found, total = Counter(), Counter()
    aligned = 0
    t0 = time.time()
    for cv_id in ids:
        rec = json.loads((args.data_dir / f"{cv_id}.json").read_text(encoding="utf-8"))
        ref = _flat(extract_lines(args.data_dir / f"{cv_id}.pdf"))
        ocr_lines = extract_lines(scan_dir / f"{cv_id}.pdf")
        hyp = _flat(ocr_lines)
        edits += Levenshtein.distance(ref, hyp)
        chars += len(ref)
        for kind, v in label_values(rec["label"]):
            total[kind] += 1
            found[kind] += _flat([v]) in hyp
        try:
            description_pointers(ocr_lines, task_labels(rec["label"])["work"]["workExperience"])
            aligned += 1
        except AlignmentError:
            pass
    secs = (time.time() - t0) / len(ids)

    print(f"level={args.level}  CVs={len(ids)}  {secs:.1f} s/CV")
    print(f"CER {edits / chars:.2%}")
    print(f"label values found {sum(found.values()) / sum(total.values()):.1%}")
    for k in sorted(total, key=lambda k: found[k] / total[k]):
        print(f"  {k:12s} {found[k] / total[k]:6.1%}  ({total[k]})")
    print(f"description pointers alignable {aligned / len(ids):.1%}")


if __name__ == "__main__":
    main()

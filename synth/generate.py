"""Generate a synthetic CV dataset.

    python -m synth.generate --n 500 --out data/synth --seed 0
    python -m synth.generate --n 2000 --out data/synth_v2 --seed 1 --v2   # + layouts from real CVs (synth/v2.py)
    python -m synth.generate --n 400 --out data/synth_europass --seed 2 --v2 --template europass_labels

Writes per CV: <id>.pdf (the input) and <id>.json (profile + render metadata; "label" is the
ground truth). Also writes manifest.jsonl with one line per CV.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

import pymupdf as fitz

from synth.profiles import random_profile
from synth import v2 as V2
from synth.render import ALL_TEMPLATES, render_pdf
from synth.v2 import EXTRA_TEMPLATES
from turkish import normalize_pdf_text


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", normalize_pdf_text(s))


def check_grounded(profile: dict, pdf_path: Path) -> list[str]:
    """Labeled string values that cannot be found in the PDF text (whitespace-insensitive)."""
    with fitz.open(pdf_path) as doc:
        text = _norm("".join(page.get_text() for page in doc))
    lab = profile["label"]
    b = lab["basicInfo"]
    values = [b["name"], b["email"], b["phone"], b["headline"], *b["links"], *lab["skills"]]
    values += [x["language"] for x in lab["languages"]] + [x["level"] for x in lab["languages"]]
    for e in lab["education"]:
        values += [e["school"], e["major"], e["gpa"], e["location"]]
    for w in lab["workExperience"]:
        values += [w["company"], w["position"], w["location"], *w["description"]]
    return [v for v in values if v and _norm(v) not in text]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", type=Path, default=Path("data/synth"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--template", choices=ALL_TEMPLATES + EXTRA_TEMPLATES, help="force one template (default: random)")
    ap.add_argument("--v2", action="store_true", help="version-2 variation and templates (synth/v2.py)")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    problems = 0
    with open(args.out / "manifest.jsonl", "w", encoding="utf-8") as manifest:
        for i in range(args.n):
            seed = args.seed * 1_000_003 + i
            cv_id = f"cv_{args.seed:02d}_{i:05d}"
            profile = random_profile(random.Random(seed), cv_id)
            pdf = args.out / f"{cv_id}.pdf"
            template, v2_rng = args.template, None
            if args.v2:  # separate generator: version-1 draws stay exactly as before
                v2_rng = random.Random(seed + 13)
                template = template or v2_rng.choice(ALL_TEMPLATES)
                profile = V2.augment(profile, v2_rng, template)
            meta = render_pdf(profile, pdf, random.Random(seed + 7), template,
                              accept=lambda path, p=profile: not check_grounded(p, path), v2_rng=v2_rng)
            missing = check_grounded(profile, pdf)
            if missing:
                problems += 1
                print(f"{cv_id}: not found in PDF text: {missing}")
            record = {**profile, "render": {k: v for k, v in meta.items() if k != "html"}, "seed": seed, "v2": args.v2}
            (args.out / f"{cv_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
            manifest.write(json.dumps({"id": cv_id, "pdf": pdf.name, "template": meta["template"],
                                       "pages": meta["pages"], "field": profile["extra"]["field"]},
                                      ensure_ascii=False) + "\n")
    print(f"wrote {args.n} CVs to {args.out} ({problems} with ungrounded labels)")


if __name__ == "__main__":
    main()

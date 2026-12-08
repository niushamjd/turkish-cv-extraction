"""Fix the train/val/test split and freeze the synthetic test benchmark.

    python -m synth.benchmark data/synth
    python -m synth.benchmark data/synth_v2 --splits splits/v2 --out benchmark/synth_test_v2 --per-template 15

Writes (all committed, so every method uses exactly the same data):
- splits/{train,val,test}.txt   CV ids, one per line; val and test are stratified by template
- benchmark/synth_test/pdf/<id>.pdf
- benchmark/synth_test/gold.jsonl   per CV: id, template, pages, field, the extracted `lines`
  (text methods must use these as input so line numbers match) and `labels` for the three tasks.
  Work entries carry both `descriptionLines` and the resolved `description` text.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

from prompts import resolve_pointers

PER_TEMPLATE = 25  # 4 templates -> 100 CVs per split (v1)
SPLIT_SEED = 2026


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("--out", type=Path, default=Path("benchmark/synth_test"))
    ap.add_argument("--splits", type=Path, default=Path("splits"))
    ap.add_argument("--per-template", type=int, default=PER_TEMPLATE, help="CVs per template in val and test")
    args = ap.parse_args()

    manifest = {r["id"]: r for r in map(json.loads, open(args.data_dir / "manifest.jsonl", encoding="utf-8"))}
    examples = {e["id"]: e for e in map(json.loads, open(args.data_dir / "examples.jsonl", encoding="utf-8"))}

    by_template = defaultdict(list)
    for cv_id in sorted(examples):
        by_template[manifest[cv_id]["template"]].append(cv_id)
    rng = random.Random(SPLIT_SEED)
    split = {"test": [], "val": [], "train": []}
    for template in sorted(by_template):
        ids = by_template[template]
        rng.shuffle(ids)
        k = args.per_template
        split["test"] += ids[:k]
        split["val"] += ids[k:2 * k]
        split["train"] += ids[2 * k:]

    args.splits.mkdir(parents=True, exist_ok=True)
    for name, ids in split.items():
        (args.splits / f"{name}.txt").write_text("\n".join(sorted(ids)) + "\n", encoding="utf-8")

    pdf_dir = args.out / "pdf"
    if args.out.exists():
        shutil.rmtree(args.out)
    pdf_dir.mkdir(parents=True)
    with open(args.out / "gold.jsonl", "w", encoding="utf-8") as gold:
        for cv_id in sorted(split["test"]):
            ex, m = examples[cv_id], manifest[cv_id]
            shutil.copy(args.data_dir / f"{cv_id}.pdf", pdf_dir / f"{cv_id}.pdf")
            labels = json.loads(json.dumps(ex["labels"]))
            resolved = resolve_pointers(json.loads(json.dumps(labels["work"])), ex["lines"])
            for job, res in zip(labels["work"]["workExperience"], resolved["workExperience"]):
                job["description"] = res["description"]
            gold.write(json.dumps({"id": cv_id, "template": m["template"], "pages": m["pages"], "field": m["field"],
                                   "lines": ex["lines"], "labels": labels}, ensure_ascii=False) + "\n")
    print({k: len(v) for k, v in split.items()}, f"-> {args.splits}/, {args.out}/")


if __name__ == "__main__":
    main()

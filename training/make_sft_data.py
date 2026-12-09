"""Build the LoRA training files for mlx-lm from the synthetic examples.

One chat example per CV and task (3 per CV): user = prompts.build_prompt(task, lines), exactly what
the model sees at test time; assistant = the gold JSON (prompts.build_sft_sample). Train on each
source's train split, validate on its val split; test CVs are never used here.

    python -m training.make_sft_data            # v1 only: data/sft/train.jsonl, data/sft/valid.jsonl
    python -m training.make_sft_data --out data/sft_mix \\
        --source data/synth splits 0.5 --source data/synth_v2 splits/v2 0.5   # half of each (run 2)

A fraction < 1 keeps a random subset of the train and val CVs of that source (fixed seed).
Examples are shuffled so the two sources are mixed in every part of the epoch.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from prompts import TASKS, build_sft_sample

SEED = 0


def chat_examples(ex: dict) -> list[dict]:
    out = []
    for task in TASKS:
        s = build_sft_sample(task, ex["lines"], ex["labels"][task])
        user = f"{s['instruction']}\n\nInput (Indexed CV Text):\n{s['input']}\n\nOutput:"
        out.append({"messages": [{"role": "user", "content": user}, {"role": "assistant", "content": s["output"]}]})
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", nargs=3, action="append", metavar=("DATA_DIR", "SPLITS_DIR", "FRACTION"),
                    help="examples folder, its splits folder, share of its CVs to use (repeatable)")
    ap.add_argument("--out", type=Path, default=Path("data/sft"))
    args = ap.parse_args()
    sources = args.source or [["data/synth", "splits", "1"]]

    rng = random.Random(SEED)
    rows = {"train": [], "val": []}
    for data_dir, splits_dir, frac in sources:
        examples = {e["id"]: e for e in map(json.loads, open(Path(data_dir) / "examples.jsonl", encoding="utf-8"))}
        for part in rows:  # test CVs stay out of training
            ids = sorted(i for i in Path(splits_dir, f"{part}.txt").read_text().split() if i in examples)
            ids = rng.sample(ids, round(len(ids) * float(frac)))
            for cv_id in sorted(ids):
                rows[part] += chat_examples(examples[cv_id])
            print(f"{data_dir} {part}: {len(ids)} CVs")
    args.out.mkdir(parents=True, exist_ok=True)
    for part, name in (("train", "train.jsonl"), ("val", "valid.jsonl")):
        if len(sources) > 1:
            rng.shuffle(rows[part])
        with open(args.out / name, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows[part])
    print({k: len(v) for k, v in rows.items()}, "->", args.out)


if __name__ == "__main__":
    main()

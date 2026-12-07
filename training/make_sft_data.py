"""Build the LoRA training files for mlx-lm from the synthetic examples.

One chat example per CV and task (3 per CV): user = prompts.build_prompt(task, lines), exactly what
the model sees at test time; assistant = the gold JSON (prompts.build_sft_sample). Train on
splits/train.txt, validate on splits/val.txt; test CVs are never used here.

    python -m training.make_sft_data            # writes data/sft/train.jsonl, data/sft/valid.jsonl
"""

from __future__ import annotations

import json
from pathlib import Path

from prompts import TASKS, build_sft_sample

EXAMPLES = Path("data/synth/examples.jsonl")
OUT = Path("data/sft")


def main() -> None:
    split = {}
    for name in ("train", "val", "test"):
        for cv_id in Path(f"splits/{name}.txt").read_text().split():
            split[cv_id] = name
    OUT.mkdir(parents=True, exist_ok=True)
    files = {"train": open(OUT / "train.jsonl", "w", encoding="utf-8"),
             "val": open(OUT / "valid.jsonl", "w", encoding="utf-8")}
    counts = {"train": 0, "val": 0}
    for ex in map(json.loads, open(EXAMPLES, encoding="utf-8")):
        part = split.get(ex["id"])
        if part not in files:          # test CVs stay out of training
            continue
        for task in TASKS:
            s = build_sft_sample(task, ex["lines"], ex["labels"][task])
            user = f"{s['instruction']}\n\nInput (Indexed CV Text):\n{s['input']}\n\nOutput:"
            msgs = [{"role": "user", "content": user}, {"role": "assistant", "content": s["output"]}]
            files[part].write(json.dumps({"messages": msgs}, ensure_ascii=False) + "\n")
            counts[part] += 1
    for f in files.values():
        f.close()
    print(counts)


if __name__ == "__main__":
    main()

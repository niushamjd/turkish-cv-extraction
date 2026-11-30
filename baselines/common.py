"""Shared input/output for all baselines, so every method reads the same data and writes the same format.

    from baselines.common import load_benchmark, write_result, done_ids

    for cv in load_benchmark():                 # the 100 frozen test CVs
        cv["id"], cv["pdf"], cv["lines"]        # lines = the indexed input for text methods
        ...
        write_result("gemini", cv["id"], prediction={...}, raw={...}, seconds={...}, model="gemini-...")

Then: python -m evaluate results/gemini
"""

from __future__ import annotations

import json
from pathlib import Path

BENCHMARK = Path("benchmark/synth_test")
RESULTS = Path("results")
TASKS = ["basic", "education", "work"]


def load_benchmark(path: Path = BENCHMARK) -> list[dict]:
    """The frozen test CVs: id, template, pages, field, pdf (path), lines. Gold labels are left out on purpose."""
    out = []
    for g in map(json.loads, open(path / "gold.jsonl", encoding="utf-8")):
        out.append({"id": g["id"], "template": g["template"], "pages": g["pages"], "field": g["field"],
                    "pdf": path / "pdf" / f"{g['id']}.pdf", "lines": g["lines"]})
    return out


def result_path(method: str, cv_id: str) -> Path:
    return RESULTS / method / f"{cv_id}.json"


def done_ids(method: str) -> set[str]:
    """CVs that already have a result, so an interrupted run can resume."""
    d = RESULTS / method
    return {p.stem for p in d.glob("*.json")} if d.exists() else set()


def write_result(method: str, cv_id: str, prediction: dict, raw: dict, seconds: dict, model: str,
                 meta: dict | None = None) -> Path:
    """prediction[task] is the parsed JSON in the gold schema (None if the output did not parse);
    raw[task] the model's text; seconds per task plus "total"."""
    assert set(prediction) == set(TASKS), f"prediction needs exactly the tasks {TASKS}"
    if "total" not in seconds:
        seconds = {**seconds, "total": sum(v for v in seconds.values() if isinstance(v, (int, float)))}
    path = result_path(method, cv_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"id": cv_id, "method": method, "model": model, "prediction": prediction, "raw": raw,
              "seconds": seconds, "meta": meta or {}}
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return path

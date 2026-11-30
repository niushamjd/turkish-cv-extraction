"""Field-level evaluation of CV extraction. One script for every method.

    python -m evaluate results/<method>                       # against benchmark/synth_test/gold.jsonl
    python -m evaluate results/<method> --json results/<method>.score.json

Input: one file per CV, results/<method>/<cv_id>.json (format: docs/benchmark.md):
    {"id", "method", "model", "prediction": {"basic": {...}|null, "education": {...}|null, "work": {...}|null},
     "raw": {task: model text}, "seconds": {"basic", "education", "work", "total"}}
A CV of the gold file without a result file counts as a failure on all three tasks.

Scoring, per field, micro-averaged over all CVs:
- Values are normalized first (Turkish-aware lowercasing, whitespace, edge punctuation;
  phone -> digits; links without scheme/www/trailing slash).
- TP: gold non-empty and prediction equals gold. A wrong prediction is FP + FN.
  A non-empty prediction where gold is empty is FP and also counted as a hallucination.
- String lists (skills, links) are scored as sets.
- Entry lists (education, work, languages) are first aligned one-to-one with the Hungarian
  algorithm on key-field similarity; unmatched gold entries are FN for each non-empty field,
  unmatched predicted entries FP for each non-empty field.
- Work descriptions are scored as text for every method, so pointer and image methods are
  comparable: a job's "description" string is used if present, else its "descriptionLines"
  are resolved against the gold `lines`. Bullets and whitespace are ignored and a description
  counts as correct at >= 0.95 similarity. Pointer methods also get exact-range and IoU scores.
- A null / unparseable prediction counts as empty (all FN) and as a parse failure.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from scipy.optimize import linear_sum_assignment

from prompts import parse_json_output
from turkish import normalize_pdf_text, tr_lower

TASKS = ["basic", "education", "work"]
BASIC_SCALARS = ["name", "email", "phone", "currentLocation", "headline"]
EDU_FIELDS = ["school", "degree", "major", "startDate", "endDate", "gpa", "location"]
WORK_FIELDS = ["company", "position", "startDate", "endDate", "location", "description"]
LANG_FIELDS = ["language", "level"]
ALIGN_KEYS = {
    "education": ["school", "major", "degree", "startDate", "endDate"],
    "work": ["company", "position", "startDate", "endDate"],
    "languages": ["language"],
}
MIN_ALIGN_SIM = 0.3  # pairs less similar than this are not matched
DESC_SIM = 0.95      # a description this similar to gold (after normalization) counts as correct
_BULLET = re.compile(r"^\s*[•▪\-–·*]\s*", re.M)


# ---------------------------------------------------------------- normalization

def norm_text(v) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        v = json.dumps(v, ensure_ascii=False)
    v = tr_lower(normalize_pdf_text(v))
    v = re.sub(r"\s+", " ", v).strip()
    return v.strip(" .,;:-–")


def norm_phone(v) -> str:
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) == 12 and d.startswith("90"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d


def norm_link(v) -> str:
    v = norm_text(v)
    v = re.sub(r"^https?://", "", v)
    v = re.sub(r"^www\.", "", v)
    return v.rstrip("/")


def norm_desc(v) -> str:
    if isinstance(v, list):
        v = "\n".join(str(x) for x in v)
    v = _BULLET.sub("", normalize_pdf_text(str(v or "")))
    return re.sub(r"\s+", "", tr_lower(v)).rstrip(".")


def norm_field(field: str, v) -> str:
    if field == "phone":
        return norm_phone(v)
    if field == "description":
        return norm_desc(v)
    if field == "degree":
        return str(v or "").strip()
    return norm_text(v)


def _valid_range(r, n_lines: int) -> bool:
    return (isinstance(r, list) and len(r) == 2 and all(isinstance(i, int) for i in r)
            and 0 <= r[0] <= r[1] < n_lines)


def job_description(job: dict, lines: list[str] | None) -> str:
    """A predicted or gold job's description as text: its own text, else its resolved pointers."""
    if isinstance(job.get("description"), (str, list)) and job["description"]:
        return job["description"] if isinstance(job["description"], str) else "\n".join(map(str, job["description"]))
    r = job.get("descriptionLines")
    if lines is not None and _valid_range(r, len(lines)):
        return "\n".join(lines[r[0]: r[1] + 1])
    return ""


# ---------------------------------------------------------------- counting

class Counts:
    def __init__(self):
        self.c = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "halluc": 0, "gold_empty": 0})
        self.desc_sim: list[float] = []
        self.ptr_iou: list[float] = []
        self.ptr_exact: list[bool] = []
        self.parse_fail = defaultdict(int)
        self.outputs = defaultdict(int)
        self.seconds: list[float] = []

    def add(self, key: str, gold: str, pred: str, spurious_entry: bool = False) -> None:
        """spurious_entry: the field belongs to a predicted entry with no gold match. Its values are
        FPs, but not hallucinations (that rate is about fields the CV leaves empty; extra entries are
        reported by #entries)."""
        c = self.c[key]
        if gold and pred == gold:
            c["tp"] += 1
            return
        if pred:
            c["fp"] += 1
        if spurious_entry:
            return
        if gold:
            c["fn"] += 1
        else:
            c["gold_empty"] += 1
            if pred:
                c["halluc"] += 1

    def add_set(self, key: str, gold: list[str], pred: list[str]) -> None:
        g, p = {x for x in gold if x}, {x for x in pred if x}
        c = self.c[key]
        c["tp"] += len(g & p)
        c["fp"] += len(p - g)
        c["fn"] += len(g - p)


def _sim(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def align(gold: list[dict], pred: list[dict], keys: list[str]) -> list[tuple[dict | None, dict | None]]:
    """One-to-one pairing maximizing mean key-field similarity (Hungarian algorithm)."""
    if not gold or not pred:
        return [(g, None) for g in gold] + [(None, p) for p in pred]
    sim = [[sum(_sim(norm_field(k, g.get(k)), norm_field(k, p.get(k))) for k in keys) / len(keys)
            for p in pred] for g in gold]
    rows, cols = linear_sum_assignment([[-s for s in row] for row in sim])
    pairs, used_g, used_p = [], set(), set()
    for r, c in zip(rows, cols):
        if sim[r][c] >= MIN_ALIGN_SIM:
            pairs.append((gold[r], pred[c]))
            used_g.add(r)
            used_p.add(c)
    pairs += [(g, None) for i, g in enumerate(gold) if i not in used_g]
    pairs += [(None, p) for i, p in enumerate(pred) if i not in used_p]
    return pairs


def _entries(x, key: str) -> list[dict]:
    v = x.get(key) if isinstance(x, dict) else None
    return [e for e in v if isinstance(e, dict)] if isinstance(v, list) else []


def _range_iou(g: list[int], p, n_lines: int) -> float:
    gs = set(range(g[0], g[1] + 1))
    ps = set(range(p[0], p[1] + 1)) if _valid_range(p, n_lines) else set()
    return len(gs & ps) / len(gs | ps)


def score_entries(counts: Counts, prefix: str, gold: list[dict], pred: list[dict], fields: list[str],
                  lines: list[str] | None = None) -> None:
    pairs = align(gold, pred, ALIGN_KEYS[prefix])
    for g, p in pairs:
        spurious = g is None
        g, p = g or {}, p or {}
        for f in fields:
            if f == "description":
                gd, pd = norm_desc(job_description(g, lines)), norm_desc(job_description(p, lines))
                if gd and pd:
                    s = _sim(gd, pd)
                    counts.desc_sim.append(s)
                    if s >= DESC_SIM:
                        pd = gd
                elif gd:
                    counts.desc_sim.append(0.0)
                counts.add(f"{prefix}.description", gd, pd, spurious)
            else:
                counts.add(f"{prefix}.{f}", norm_field(f, g.get(f)), norm_field(f, p.get(f)), spurious)
        g_ptr = g.get("descriptionLines")
        if prefix == "work" and lines is not None and _valid_range(g_ptr, len(lines)) and "descriptionLines" in p:
            counts.ptr_iou.append(_range_iou(g_ptr, p.get("descriptionLines"), len(lines)))
            counts.ptr_exact.append(p.get("descriptionLines") == g_ptr)
    # Entry-level detection: did the model find the right entries?
    c = counts.c[f"{prefix}.#entries"]
    matched = sum(1 for g, p in pairs if g and p)
    c["tp"] += matched
    c["fn"] += len(gold) - matched
    c["fp"] += len(pred) - matched


def score(counts: Counts, task: str, gold: dict, output, lines: list[str] | None = None) -> None:
    """Add one (task, CV) comparison. `output` is a parsed dict, raw model text, or None."""
    counts.outputs[task] += 1
    pred = output if isinstance(output, dict) else parse_json_output(output) if isinstance(output, str) else None
    if pred is None:
        counts.parse_fail[task] += 1
        pred = {}
    if task == "basic":
        gb = gold.get("basicInfo", {})
        pb = pred.get("basicInfo") if isinstance(pred.get("basicInfo"), dict) else {}
        for f in BASIC_SCALARS:
            counts.add(f"basic.{f}", norm_field(f, gb.get(f)), norm_field(f, pb.get(f)))
        pl = pb.get("links") if isinstance(pb.get("links"), list) else []
        counts.add_set("basic.links", [norm_link(x) for x in gb.get("links", [])],
                       [norm_link(x) for x in pl if isinstance(x, str)])
        ps = pred.get("skills") if isinstance(pred.get("skills"), list) else []
        counts.add_set("skills", [norm_text(x) for x in gold.get("skills", [])],
                       [norm_text(x) for x in ps if isinstance(x, str)])
        score_entries(counts, "languages", _entries(gold, "languages"), _entries(pred, "languages"), LANG_FIELDS)
    elif task == "education":
        score_entries(counts, "education", _entries(gold, "education"), _entries(pred, "education"), EDU_FIELDS)
    elif task == "work":
        score_entries(counts, "work", _entries(gold, "workExperience"), _entries(pred, "workExperience"),
                      WORK_FIELDS, lines)
    else:
        raise ValueError(task)


# ---------------------------------------------------------------- reporting

def _prf(c: dict) -> tuple[float, float, float]:
    p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
    r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def _mean(xs) -> float | None:
    xs = [float(x) for x in xs]
    return sum(xs) / len(xs) if xs else None


def summary(counts: Counts) -> dict:
    fields = {}
    for k, c in sorted(counts.c.items()):
        p, r, f = _prf(c)
        fields[k] = {"precision": p, "recall": r, "f1": f, **c,
                     "halluc_rate": c["halluc"] / c["gold_empty"] if c["gold_empty"] else None}
    per_task = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    total = {"tp": 0, "fp": 0, "fn": 0}
    for k, c in counts.c.items():
        if k.endswith("#entries"):
            continue  # entry-level counts are reported, not mixed into field scores
        task = {"skills": "basic", "languages": "basic"}.get(k.split(".")[0], k.split(".")[0])
        for x in total:
            per_task[task][x] += c[x]
            total[x] += c[x]
    halluc = sum(c["halluc"] for c in counts.c.values())
    gold_empty = sum(c["gold_empty"] for c in counts.c.values())
    return {
        "fields": fields,
        "tasks": {t: dict(zip(("precision", "recall", "f1"), _prf(c))) for t, c in per_task.items()},
        "overall": dict(zip(("precision", "recall", "f1"), _prf(total))),
        "hallucination_rate": halluc / gold_empty if gold_empty else None,
        "description_similarity": _mean(counts.desc_sim),
        "pointer_exact": _mean(counts.ptr_exact),
        "pointer_iou": _mean(counts.ptr_iou),
        "parse_failure_rate": {t: counts.parse_fail[t] / n for t, n in counts.outputs.items()},
        "seconds_per_cv": {"mean": _mean(counts.seconds),
                           "median": statistics.median(counts.seconds) if counts.seconds else None},
        "n_cvs": len(counts.seconds) if counts.seconds else None,
    }


def print_summary(s: dict) -> None:
    print(f"{'field':28s} {'P':>6s} {'R':>6s} {'F1':>6s} {'halluc':>7s}")
    for k, v in s["fields"].items():
        h = f"{v['halluc_rate']:.1%}" if v["halluc_rate"] is not None else "-"
        print(f"{k:28s} {v['precision']:6.3f} {v['recall']:6.3f} {v['f1']:6.3f} {h:>7s}")
    print()
    for t, v in s["tasks"].items():
        print(f"task {t:10s} F1 {v['f1']:.3f}")
    o = s["overall"]
    print(f"overall         F1 {o['f1']:.3f}  (P {o['precision']:.3f}, R {o['recall']:.3f})")
    if s["hallucination_rate"] is not None:
        print(f"hallucination rate {s['hallucination_rate']:.1%}")
    if s["description_similarity"] is not None:
        print(f"description similarity {s['description_similarity']:.3f}")
    if s["pointer_exact"] is not None:
        print(f"description pointers: exact {s['pointer_exact']:.1%}, IoU {s['pointer_iou']:.3f}")
    print("parse failures " + ", ".join(f"{t} {r:.1%}" for t, r in s["parse_failure_rate"].items()))
    sp = s["seconds_per_cv"]
    if sp["mean"] is not None:
        print(f"seconds per CV: mean {sp['mean']:.1f}, median {sp['median']:.1f}")


def load_gold(path: str | Path) -> dict[str, dict]:
    return {g["id"]: g for g in map(json.loads, open(path, encoding="utf-8"))}


def evaluate_dir(results_dir: str | Path, gold_path: str | Path = "benchmark/synth_test/gold.jsonl") -> dict:
    results_dir = Path(results_dir)
    counts = Counts()
    missing = []
    for cv_id, g in load_gold(gold_path).items():
        f = results_dir / f"{cv_id}.json"
        res = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        if res is None:
            missing.append(cv_id)
        pred = (res or {}).get("prediction") or {}
        for task in TASKS:
            score(counts, task, g["labels"][task], pred.get(task), g["lines"])
        secs = ((res or {}).get("seconds") or {}).get("total")
        if isinstance(secs, (int, float)):
            counts.seconds.append(secs)
    s = summary(counts)
    s["missing_results"] = missing
    return s


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results_dir")
    ap.add_argument("--gold", default="benchmark/synth_test/gold.jsonl")
    ap.add_argument("--json", help="also write the full summary to this file")
    a = ap.parse_args()
    s = evaluate_dir(a.results_dir, a.gold)
    if s["missing_results"]:
        print(f"WARNING: {len(s['missing_results'])} CVs have no result file (counted as failures)")
    print_summary(s)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)

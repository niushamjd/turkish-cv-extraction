"""Field-level evaluation of CV extraction.

Scoring, per field, micro-averaged over all CVs:
- Values are normalized first (Turkish-aware lowercasing, whitespace, edge punctuation;
  phone -> digits; links without scheme/www/trailing slash).
- TP: gold non-empty and prediction equals gold. A wrong prediction is FP + FN.
  A non-empty prediction where gold is empty is FP and also counted as a hallucination.
- String lists (skills, links) are scored as sets.
- Entry lists (education, work, languages) are first aligned one-to-one with the Hungarian
  algorithm on key-field similarity; unmatched gold entries are FN for each non-empty field,
  unmatched predicted entries FP for each non-empty field.
- descriptionLines: exact range match (TP/FP/FN like any field) plus line-level IoU.
- An unparseable output counts as an empty prediction (all FN) and as a parse failure.

    python -m evaluate preds.jsonl data/synth/examples.jsonl
preds.jsonl lines: {"id": ..., "task": "basic"|"education"|"work", "output": <raw text or dict>}
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from difflib import SequenceMatcher

from scipy.optimize import linear_sum_assignment

from prompts import parse_json_output
from turkish import normalize_pdf_text, tr_lower

BASIC_SCALARS = ["name", "email", "phone", "currentLocation", "headline"]
EDU_FIELDS = ["school", "degree", "major", "startDate", "endDate", "gpa", "location"]
WORK_FIELDS = ["company", "position", "startDate", "endDate", "location", "descriptionLines"]
LANG_FIELDS = ["language", "level"]
ALIGN_KEYS = {
    "education": ["school", "major", "degree", "startDate", "endDate"],
    "work": ["company", "position", "startDate", "endDate"],
    "languages": ["language"],
}
MIN_ALIGN_SIM = 0.3  # pairs less similar than this are not matched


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


def norm_field(field: str, v) -> str:
    if field == "phone":
        return norm_phone(v)
    if field == "descriptionLines":
        return json.dumps(list(v)) if isinstance(v, list) and len(v) == 2 else ""
    if field == "degree":
        return str(v or "").strip()
    return norm_text(v)


# ---------------------------------------------------------------- counting

class Counts:
    def __init__(self):
        self.c = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "halluc": 0, "gold_empty": 0})
        self.iou: list[float] = []
        self.parse_fail = 0
        self.outputs = 0

    def add(self, key: str, gold: str, pred: str) -> None:
        c = self.c[key]
        if gold and pred == gold:
            c["tp"] += 1
            return
        if pred:
            c["fp"] += 1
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
    return SequenceMatcher(None, a, b).ratio()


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


def _range_iou(g, p) -> float:
    if not (isinstance(g, list) and len(g) == 2):
        return float("nan")
    gs = set(range(g[0], g[1] + 1))
    ps = set(range(p[0], p[1] + 1)) if isinstance(p, list) and len(p) == 2 and all(isinstance(i, int) for i in p) else set()
    return len(gs & ps) / len(gs | ps)


def score_entries(counts: Counts, prefix: str, gold: list[dict], pred: list[dict], fields: list[str]) -> None:
    pairs = align(gold, pred, ALIGN_KEYS[prefix])
    for g, p in pairs:
        g, p = g or {}, p or {}
        for f in fields:
            counts.add(f"{prefix}.{f}", norm_field(f, g.get(f)), norm_field(f, p.get(f)))
        if prefix == "work" and g.get("descriptionLines"):
            counts.iou.append(_range_iou(g["descriptionLines"], p.get("descriptionLines")))
    # Entry-level detection: did the model find the right number of entries?
    c = counts.c[f"{prefix}.#entries"]
    matched = sum(1 for g, p in pairs if g and p)
    c["tp"] += matched
    c["fn"] += len(gold) - matched
    c["fp"] += len(pred) - matched


def score(counts: Counts, task: str, gold: dict, output) -> None:
    """Add one (task, CV) comparison. `output` is raw model text or an already parsed dict."""
    counts.outputs += 1
    pred = output if isinstance(output, dict) else parse_json_output(output or "")
    if pred is None:
        counts.parse_fail += 1
        pred = {}
    if task == "basic":
        gb, pb = gold.get("basicInfo", {}), pred.get("basicInfo") if isinstance(pred.get("basicInfo"), dict) else {}
        for f in BASIC_SCALARS:
            counts.add(f"basic.{f}", norm_field(f, gb.get(f)), norm_field(f, pb.get(f)))
        counts.add_set("basic.links", [norm_link(x) for x in gb.get("links", [])],
                       [norm_link(x) for x in pb.get("links", []) if isinstance(x, str)] if isinstance(pb.get("links"), list) else [])
        ps = pred.get("skills") if isinstance(pred.get("skills"), list) else []
        counts.add_set("skills", [norm_text(x) for x in gold.get("skills", [])], [norm_text(x) for x in ps if isinstance(x, str)])
        score_entries(counts, "languages", _entries(gold, "languages"), _entries(pred, "languages"), LANG_FIELDS)
    elif task == "education":
        score_entries(counts, "education", _entries(gold, "education"), _entries(pred, "education"), EDU_FIELDS)
    elif task == "work":
        score_entries(counts, "work", _entries(gold, "workExperience"), _entries(pred, "workExperience"), WORK_FIELDS)
    else:
        raise ValueError(task)


# ---------------------------------------------------------------- reporting

def _prf(c: dict) -> tuple[float, float, float]:
    p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
    r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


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
    ious = [i for i in counts.iou if i == i]
    return {
        "fields": fields,
        "tasks": {t: dict(zip(("precision", "recall", "f1"), _prf(c))) for t, c in per_task.items()},
        "overall": dict(zip(("precision", "recall", "f1"), _prf(total))),
        "description_iou": sum(ious) / len(ious) if ious else None,
        "parse_failure_rate": counts.parse_fail / counts.outputs if counts.outputs else 0.0,
    }


def print_summary(s: dict) -> None:
    print(f"{'field':28s} {'P':>6s} {'R':>6s} {'F1':>6s} {'halluc':>7s}")
    for k, v in s["fields"].items():
        h = f"{v['halluc_rate']:.1%}" if v["halluc_rate"] is not None else "-"
        print(f"{k:28s} {v['precision']:6.3f} {v['recall']:6.3f} {v['f1']:6.3f} {h:>7s}")
    print()
    for t, v in s["tasks"].items():
        print(f"task {t:10s} F1 {v['f1']:.3f}")
    print(f"overall         F1 {s['overall']['f1']:.3f}  (P {s['overall']['precision']:.3f}, R {s['overall']['recall']:.3f})")
    if s["description_iou"] is not None:
        print(f"description line IoU {s['description_iou']:.3f}")
    print(f"parse failures {s['parse_failure_rate']:.1%}")


def evaluate_files(pred_path: str, gold_path: str) -> dict:
    gold = {}
    for line in open(gold_path, encoding="utf-8"):
        ex = json.loads(line)
        gold[ex["id"]] = ex["labels"]
    counts = Counts()
    for line in open(pred_path, encoding="utf-8"):
        p = json.loads(line)
        score(counts, p["task"], gold[p["id"]][p["task"]], p["output"])
    return summary(counts)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("preds")
    ap.add_argument("gold")
    ap.add_argument("--json", help="also write the full summary to this file")
    a = ap.parse_args()
    s = evaluate_files(a.preds, a.gold)
    print_summary(s)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)

"""Turn generated CVs into extraction examples: extracted lines + the three task labels.

The work label gets "descriptionLines" = [first, last] line index of each job's description,
found by matching the description text against the extracted lines (whitespace-, ligature- and
bullet-insensitive, in CV order). Every pointer is checked by resolving it back to text.

    python -m synth.labels data/synth     # writes data/synth/examples.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from extract import extract_lines
from prompts import resolve_pointers
from synth.profiles import task_labels
from turkish import normalize_pdf_text

_BULLET = re.compile(r"^\s*[•▪\-–·*]\s*")


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", normalize_pdf_text(_BULLET.sub("", s)))


class AlignmentError(ValueError):
    pass


def description_pointers(lines: list[str], jobs: list[dict]) -> list[list[int]]:
    """[first, last] line range per job ([] if no description). Jobs must be in printed order."""
    starts, flat = [], ""
    for line in lines:
        starts.append(len(flat))
        flat += _norm(line)
    ends = {s + len(_norm(l)) - 1: i for i, (s, l) in enumerate(zip(starts, lines)) if _norm(l)}
    line_at_start = {s: i for i, (s, l) in enumerate(zip(starts, lines)) if _norm(l)}

    out, cursor = [], 0
    for job in jobs:
        target = "".join(_norm(d) for d in job["description"])
        if not target:
            out.append([])
            continue
        pos = flat.find(target, cursor)
        while pos != -1 and not (pos in line_at_start and pos + len(target) - 1 in ends):
            pos = flat.find(target, pos + 1)
        if pos == -1:
            raise AlignmentError(f"description of {job['company']!r} not found on line boundaries")
        first, last = line_at_start[pos], ends[pos + len(target) - 1]
        out.append([first, last])
        cursor = pos + len(target)
    return out


def build_example(record: dict, pdf: Path) -> dict:
    lines = extract_lines(pdf)
    labels = task_labels(record["label"])
    jobs = labels["work"]["workExperience"]
    pointers = description_pointers(lines, jobs)
    work = {"workExperience": [
        {k: v for k, v in job.items() if k != "description"} | {"descriptionLines": ptr}
        for job, ptr in zip(jobs, pointers)
    ]}
    # Round trip: the pointers must give back exactly the labeled description text.
    resolved = resolve_pointers(json.loads(json.dumps(work)), lines)["workExperience"]
    for job, res in zip(jobs, resolved):
        if _norm("".join(job["description"])) != _norm("".join(_BULLET.sub("", l) for l in res["description"].split("\n"))):
            raise AlignmentError(f"round trip failed for {job['company']!r}")
    labels["work"] = work
    return {"id": record["id"], "template": record["render"]["template"], "lines": lines, "labels": labels}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data_dir", type=Path)
    args = ap.parse_args()
    ok = failed = 0
    with open(args.data_dir / "examples.jsonl", "w", encoding="utf-8") as out:
        for line in open(args.data_dir / "manifest.jsonl", encoding="utf-8"):
            cv_id = json.loads(line)["id"]
            record = json.loads((args.data_dir / f"{cv_id}.json").read_text(encoding="utf-8"))
            try:
                ex = build_example(record, args.data_dir / f"{cv_id}.pdf")
            except AlignmentError as e:
                failed += 1
                print(f"{cv_id}: {e}")
                continue
            out.write(json.dumps(ex, ensure_ascii=False) + "\n")
            ok += 1
    print(f"{ok} examples written, {failed} skipped")


if __name__ == "__main__":
    main()

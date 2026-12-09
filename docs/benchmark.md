# Benchmark: how every method is run and scored

All baselines (Gemini, OCR text + LLM, Qwen2.5-VL, later the fine-tuned model) use the same
test CVs, write the same output format and are scored by the same script. If any of these three
things differ, our numbers are not comparable, so please don't change them on your own.

## Setup

```
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q tests        # should pass
```

Python 3.12 is needed (mlx-vlm). PyMuPDF is pinned to 1.26.5 on purpose: version 2.x splits
text lines differently, which changes the line numbers.

## 1. The test set is fixed

- `splits/test.txt`: the 100 test CV ids (25 per layout: classic, sidebar, timeline, banner).
  `splits/val.txt` (100) and `splits/train.txt` (1800) are for fine-tuning later. Never train or tune prompts on test CVs.
- `benchmark/synth_test/pdf/<id>.pdf`: the 100 test PDFs, committed, so we all use identical files.
- `benchmark/synth_test/gold.jsonl`: per CV the `lines` (the extracted, ordered text lines) and the gold `labels`.

Load it like this. Gold labels are not part of what `load_benchmark` returns, so they cannot leak into a prompt:

```python
from baselines.common import load_benchmark
for cv in load_benchmark():
    cv["id"], cv["pdf"], cv["lines"], cv["template"], cv["pages"]
```

**Text methods (Gemini on text, OCR + LLM) must use `cv["lines"]` as input** and build the prompt with
`prompts.build_prompt(task, cv["lines"])`. Then the line numbers in `descriptionLines` mean the same
thing for everyone. (The OCR baseline is the exception: it uses its own OCR lines. Then write the
description text into `"description"` instead of pointers, see below.)

**Image methods** use `cv["pdf"]` and `prompts.build_image_prompt(task, n_pages)`.

## 2. One output format

One JSON file per CV: `results/<method>/<cv_id>.json`. Use the helper, which checks the format:

```python
from baselines.common import write_result, done_ids
write_result(
    method="gemini-2.x-flash",                 # folder name, include the model
    cv_id=cv["id"],
    prediction={"basic": {...}, "education": {...}, "work": {...}},   # parsed JSON per task, None if it didn't parse
    raw={"basic": "...", "education": "...", "work": "..."},          # the model's raw text, always keep it
    seconds={"basic": 3.1, "education": 2.4, "work": 4.0},            # wall time per call; total is added
    model="exact model id",
    meta={"temperature": 0},                                          # anything useful, e.g. token counts
)
```

- `prediction[task]` is in the gold schema (the JSON templates in `prompts.py`). Use `prompts.parse_json_output(text)` to parse, so parse failures are handled the same way for everyone.
- Work descriptions: text methods return `"descriptionLines": [first, last]` as the prompt asks; image/OCR methods return `"description": "text"`. The evaluation turns pointers into text using the gold `lines`, so both are scored the same way.
- `done_ids(method)` lists CVs that already have a result, so a run that hits a rate limit can just be restarted.
- Settings for comparability: temperature 0, one call per task (3 calls per CV), the prompts exactly as `prompts.py` builds them. If you change a prompt, change it in `prompts.py` for all methods.
- Record time per CV: speed is one of our results. For an API method, note in `meta` if a call waited because of rate limits, so that waiting time can be separated out.

## 3. One evaluation script

```
python -m evaluate results/<method>
python -m evaluate results/<method> --json results/<method>.score.json
```

It prints P/R/F1 per field, per task and overall, the hallucination rate, description similarity,
pointer accuracy (text methods only), parse-failure rate and seconds per CV. A test CV without a
result file counts as a failure on all three tasks, so a partial run cannot look better than it is.

How it scores (details at the top of `evaluate.py`): values are normalized first (Turkish-aware
lowercasing, so "İSTANBUL" = "İstanbul" but "ISTANBUL" is wrong; phone numbers as digits; links
without https/www). Education, work and language entries are matched to the gold entries with the
Hungarian algorithm before fields are compared, so order does not matter. A wrong value counts as
FP + FN; a value where the CV has none counts as a hallucination. Descriptions count as correct at
≥ 0.95 similarity after removing bullets and whitespace.

## Post-normalization (optional, report both numbers)

`python -m postprocess results/<method>` writes `results/<method>+norm/` with dates and degrees
rewritten into the schema format (it never adds values). Score it like any method. Please report
the raw and the +norm number, so we see how much is reading and how much is formatting.

## Results so far

| Method | Folder | Who |
|---|---|---|
| Qwen2.5-VL-3B (4-bit, MLX, local): overall F1 0.678, 45 s/CV median | `results/vlm-qwen2.5vl-3b/` | Niyousha |
| same + `postprocess.py` (dates, degrees): overall F1 0.832 | `results/vlm-qwen2.5vl-3b+norm/` | Niyousha |
| Qwen3-0.6B zero-shot (text lines, MLX, local): overall F1 0.455 (0.497 +norm), 10 s/CV | `results/qwen3-0.6b/` | Niyousha |
| Qwen3-0.6B + LoRA (1 epoch on 1,800 synthetic train CVs): overall F1 0.999, 0% hallucination, 11 s/CV (same generator as test, see report notes §10) | `results/qwen3-0.6b-lora/` | Niyousha |
| Qwen3-0.6B + LoRA run 2 (half v1 + half v2 training CVs): overall F1 1.000; on the v2 test set 0.997 (run 1: 0.869) | `results/qwen3-0.6b-lora-mix/`, `results/qwen3-0.6b-lora-mix@v2/` | Niyousha |
| Gemini (text, indexed lines) | `results/gemini-.../` | İpek |
| Tesseract OCR + LLM | to do | |

## Real CVs

Real CVs contain personal data: keep them in `data/real/` (git-ignored), never in `benchmark/`, `results/` or a commit.

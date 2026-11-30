"""Baseline 3: vision-language model on the page images (Qwen2.5-VL-3B, 4-bit, MLX, local).

Each CV page is rendered at 150 dpi; the model gets all page images plus the same three task
prompts as the text methods (prompts.build_image_prompt: no line indices, and the work task asks
for description text instead of line pointers). One call per task, greedy decoding.

    python -m baselines.vlm_qwen                 # all 100 test CVs, resumes where it stopped
    python -m baselines.vlm_qwen --limit 3       # quick check
    python -m evaluate results/vlm-qwen2.5vl-3b

Overnight: caffeinate -i .venv/bin/python -m baselines.vlm_qwen
"""

from __future__ import annotations

import argparse
import tempfile
import time
from pathlib import Path

import pymupdf as fitz

from baselines.common import TASKS, done_ids, load_benchmark, write_result
from prompts import build_image_prompt, parse_json_output

MODEL = "mlx-community/Qwen2.5-VL-3B-Instruct-4bit"
METHOD = "vlm-qwen2.5vl-3b"


def render_pages(pdf: Path, out_dir: Path, dpi: int) -> list[str]:
    paths = []
    with fitz.open(pdf) as doc:
        for i, page in enumerate(doc):
            p = out_dir / f"{pdf.stem}_p{i + 1}.png"
            page.get_pixmap(dpi=dpi).save(str(p))
            paths.append(str(p))
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--method", default=METHOD, help="results/<method>/ folder name")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--limit", type=int, help="only the first N CVs")
    args = ap.parse_args()

    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template

    t_load = time.time()
    model, processor = load(args.model)
    print(f"loaded {args.model} in {time.time() - t_load:.0f} s")

    cvs = load_benchmark()[: args.limit]
    todo = [cv for cv in cvs if cv["id"] not in done_ids(args.method)]
    print(f"{len(cvs) - len(todo)} already done, {len(todo)} to go")

    with tempfile.TemporaryDirectory() as tmp:
        for k, cv in enumerate(todo, 1):
            images = render_pages(cv["pdf"], Path(tmp), args.dpi)
            prediction, raw, seconds, tokens = {}, {}, {}, {}
            for task in TASKS:
                prompt = apply_chat_template(processor, model.config, build_image_prompt(task, len(images)),
                                             num_images=len(images))
                t0 = time.time()
                res = generate(model, processor, prompt, image=images, max_tokens=args.max_tokens,
                               temperature=0.0, verbose=False)
                seconds[task] = round(time.time() - t0, 2)
                raw[task] = res.text
                prediction[task] = parse_json_output(res.text)
                tokens[task] = {"prompt": res.prompt_tokens, "generated": res.generation_tokens,
                                "peak_memory_gb": round(res.peak_memory, 2),
                                "hit_max_tokens": res.generation_tokens >= args.max_tokens}
            write_result(args.method, cv["id"], prediction, raw, seconds, args.model,
                         meta={"dpi": args.dpi, "pages": len(images), "tokens": tokens})
            parsed = sum(prediction[t] is not None for t in TASKS)
            print(f"[{k}/{len(todo)}] {cv['id']} {cv['template']:8s} {len(images)}p  "
                  f"{sum(seconds.values()):5.1f} s  parsed {parsed}/3", flush=True)


if __name__ == "__main__":
    main()

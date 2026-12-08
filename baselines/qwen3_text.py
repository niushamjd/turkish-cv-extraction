"""Qwen3-0.6B on the numbered text lines (local, MLX): zero-shot now, the fine-tuned model later.

Same input and prompts as the Gemini text baseline (`prompts.build_prompt(task, cv["lines"])`),
one call per task, greedy decoding, thinking off. With --adapter it loads LoRA weights, so the
untrained ("before") and fine-tuned ("after") runs use exactly the same code.

    python -m baselines.qwen3_text --limit 3                          # quick check
    python -m baselines.qwen3_text                                    # zero-shot, all 100 test CVs
    python -m baselines.qwen3_text --adapter adapters/x --method qwen3-0.6b-lora
    python -m evaluate results/qwen3-0.6b
    python -m baselines.qwen3_text --adapter adapters/x --method x@v2 --benchmark benchmark/synth_test_v2
    python -m evaluate results/x@v2 --gold benchmark/synth_test_v2/gold.jsonl
"""

from __future__ import annotations

import argparse
import time

from pathlib import Path

from baselines.common import BENCHMARK, TASKS, done_ids, load_benchmark, write_result
from prompts import build_prompt, parse_json_output

MODEL = "Qwen/Qwen3-0.6B"
METHOD = "qwen3-0.6b"


def chat_prompt(tokenizer, text: str) -> str:
    return tokenizer.apply_chat_template([{"role": "user", "content": text}], tokenize=False,
                                         add_generation_prompt=True, enable_thinking=False)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--adapter", help="LoRA adapter folder (fine-tuned run)")
    ap.add_argument("--method", default=METHOD, help="results/<method>/ folder name")
    ap.add_argument("--max-tokens", type=int, default=2048)
    ap.add_argument("--limit", type=int, help="only the first N CVs")
    ap.add_argument("--benchmark", type=Path, default=BENCHMARK, help="e.g. benchmark/synth_test_v2")
    args = ap.parse_args()

    from mlx_lm import load, stream_generate
    from mlx_lm.sample_utils import make_sampler

    t_load = time.time()
    model, tokenizer = load(args.model, adapter_path=args.adapter)
    print(f"loaded {args.model}{' + ' + args.adapter if args.adapter else ''} in {time.time() - t_load:.0f} s")
    sampler = make_sampler(temp=0.0)

    cvs = load_benchmark(args.benchmark)[: args.limit]
    todo = [cv for cv in cvs if cv["id"] not in done_ids(args.method)]
    print(f"{len(cvs) - len(todo)} already done, {len(todo)} to go -> results/{args.method}/")

    for k, cv in enumerate(todo, 1):
        prediction, raw, seconds, tokens = {}, {}, {}, {}
        for task in TASKS:
            prompt = chat_prompt(tokenizer, build_prompt(task, cv["lines"]))
            t0 = time.time()
            text, last = "", None
            for last in stream_generate(model, tokenizer, prompt, max_tokens=args.max_tokens, sampler=sampler):
                text += last.text
            seconds[task] = round(time.time() - t0, 2)
            raw[task] = text
            prediction[task] = parse_json_output(text)
            tokens[task] = {"prompt": last.prompt_tokens, "generated": last.generation_tokens,
                            "peak_memory_gb": round(last.peak_memory, 2), "finish_reason": last.finish_reason}
        write_result(args.method, cv["id"], prediction, raw, seconds, args.model,
                     meta={"adapter": args.adapter, "temperature": 0, "thinking": False,
                           "max_tokens": args.max_tokens, "tokens": tokens})
        parsed = sum(prediction[t] is not None for t in TASKS)
        print(f"[{k}/{len(todo)}] {cv['id']} {cv['template']:8s} {sum(seconds.values()):5.1f} s  "
              f"parsed {parsed}/3", flush=True)


if __name__ == "__main__":
    main()

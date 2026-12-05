"""Baseline: Gemini on the indexed text lines (text method, same input as the future fine-tuned model).

Each test CV is sent as `prompts.build_prompt(task, cv["lines"])`, one call per task (3 per CV),
temperature 0. Output goes to results/<method>/<cv_id>.json via write_result(), so
`python -m evaluate results/<method>` scores it like every other method.

    export GEMINI_API_KEY=...
    python -m baselines.gemini_text --limit 3          # quick check
    python -m baselines.gemini_text                    # all 100 test CVs, resumes where it stopped
    python -m evaluate results/gemini-3.5-flash
    python -m postprocess results/gemini-3.5-flash && python -m evaluate results/gemini-3.5-flash+norm

Uses Gemini's OpenAI-compatible endpoint, so no extra package is needed (`openai` is in requirements.txt).
Only synthetic CVs go through this script: never send real CVs (data/real/) to an API.
"""

from __future__ import annotations

import argparse
import os
import time

from openai import OpenAI, RateLimitError, APIStatusError, APIConnectionError

from baselines.common import TASKS, done_ids, load_benchmark, write_result
from prompts import build_prompt, parse_json_output

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MODEL = "models/gemini-3.5-flash"
MAX_RETRIES = 8


def call(client: OpenAI, model: str, prompt: str, max_tokens: int, effort: str | None) -> tuple[str, dict, float]:
    """One chat call with retry on rate limits / transient errors.
    Returns (text, usage, seconds_waiting) where waiting is the time lost to retries, so latency
    can be reported with and without rate-limit waits."""
    waited = 0.0
    extra = {"reasoning_effort": effort} if effort else {}
    for attempt in range(MAX_RETRIES):
        try:
            r = client.chat.completions.create(
                model=model, temperature=0, max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}], **extra)
            usage = {"prompt": r.usage.prompt_tokens, "generated": r.usage.completion_tokens} if r.usage else {}
            usage["finish_reason"] = r.choices[0].finish_reason
            return r.choices[0].message.content or "", usage, waited
        except (RateLimitError, APIConnectionError) as e:
            delay = min(2 ** attempt * 2, 60)
        except APIStatusError as e:
            if e.status_code < 500:
                raise
            delay = min(2 ** attempt * 2, 60)
        print(f"  retry {attempt + 1}/{MAX_RETRIES} in {delay}s", flush=True)
        time.sleep(delay)
        waited += delay
    raise RuntimeError("too many retries")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--method", help="results/<method>/ folder name (default: the model name)")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--reasoning-effort", default="none",
                    help='"none" turns thinking off (Flash models); use "" for models that cannot (e.g. Pro)')
    ap.add_argument("--limit", type=int, help="only the first N CVs")
    args = ap.parse_args()

    method = args.method or args.model.removeprefix("models/")
    client = OpenAI(api_key=os.environ["GEMINI_API_KEY"], base_url=BASE_URL)

    cvs = load_benchmark()[: args.limit]
    todo = [cv for cv in cvs if cv["id"] not in done_ids(method)]
    print(f"{len(cvs) - len(todo)} already done, {len(todo)} to go -> results/{method}/")

    for k, cv in enumerate(todo, 1):
        prediction, raw, seconds, tokens, waited = {}, {}, {}, {}, {}
        for task in TASKS:
            prompt = build_prompt(task, cv["lines"])  # exactly as prompts.py builds it
            t0 = time.time()
            text, usage, w = call(client, args.model, prompt, args.max_tokens, args.reasoning_effort or None)
            seconds[task] = round(time.time() - t0, 2)   # includes waiting; waits are listed in meta
            raw[task] = text
            prediction[task] = parse_json_output(text)
            tokens[task] = usage
            waited[task] = round(w, 2)
        write_result(method, cv["id"], prediction, raw, seconds, args.model,
                     meta={"temperature": 0, "reasoning_effort": args.reasoning_effort or None,
                           "max_tokens": args.max_tokens, "tokens": tokens, "rate_limit_wait_s": waited})
        parsed = sum(prediction[t] is not None for t in TASKS)
        print(f"[{k}/{len(todo)}] {cv['id']} {cv['template']:8s} {sum(seconds.values()):5.1f} s  "
              f"parsed {parsed}/3", flush=True)


if __name__ == "__main__":
    
    main()
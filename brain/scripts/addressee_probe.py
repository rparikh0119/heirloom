"""Is it the model, or was it my prompt?

The combined eval asked a 1.5B model for addressee, intent and warmth at once,
against a fifteen-value enum, with the examples buried in the system prompt. It
scored 16/38 on addressee, where answering "no" every time scores 24/38.

This probe asks one question only, the one that matters, in the format small
models actually follow: a short instruction plus real example turns.

    python scripts/addressee_probe.py
    python scripts/addressee_probe.py --model qwen2.5:3b
    python scripts/addressee_probe.py --compare     also re-run the combined prompt
"""
from __future__ import annotations

import argparse
import json
import pathlib
import time
import urllib.error
import urllib.request

HOST = "http://localhost:11434/api/chat"
CASES = pathlib.Path(__file__).resolve().parent.parent / "tests" / "comprehension_cases.json"

SCHEMA = {"type": "object",
          "properties": {"to_patina": {"type": "boolean"}},
          "required": ["to_patina"]}

SYSTEM = ("Patina is a small robot on a desk. A person nearby says one line. "
          "Decide whether they are speaking TO Patina. "
          "Talking about Patina to another person is not speaking to it.")

# Deliberately none of these appear in the test set.
SHOTS = [
    ("hey there little guy", True),
    ("is it supposed to do that", False),
    ("come here", True),
    ("i think it's broken", False),
    ("go to sleep now", True),
    ("look at its little antenna", False),
    ("sorry about that", True),
    ("wait what", False),
]


def messages(text: str) -> list[dict]:
    out = [{"role": "system", "content": SYSTEM}]
    for shot, yes in SHOTS:
        out.append({"role": "user", "content": shot})
        out.append({"role": "assistant", "content": json.dumps({"to_patina": yes})})
    out.append({"role": "user", "content": text})
    return out


def ask(model: str, msgs: list[dict], schema: dict) -> tuple[dict, float]:
    body = json.dumps({"model": model, "messages": msgs, "format": schema,
                       "stream": False,
                       "options": {"temperature": 0, "num_predict": 20}}).encode()
    req = urllib.request.Request(HOST, data=body, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=180) as r:
        out = json.load(r)
    return json.loads(out["message"]["content"]), time.perf_counter() - t0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen2.5:1.5b")
    p.add_argument("--cases", default=str(CASES))
    a = p.parse_args()

    cases = json.loads(pathlib.Path(a.cases).read_text(encoding="utf-8"))["cases"]
    always_no = sum(1 for c in cases if not c["to_patina"])

    print(f"{a.model}  ·  addressee only  ·  {len(cases)} cases")
    print(f"the bar: answering \"no\" to everything scores {always_no}/{len(cases)}\n")

    hits, times, misses = 0, [], []
    for c in cases:
        try:
            got, dt = ask(a.model, messages(c["text"]), SCHEMA)
        except urllib.error.URLError as e:
            print(f"Cannot reach Ollama at {HOST}\n  {e}")
            return 2
        times.append(dt)
        if got["to_patina"] == c["to_patina"]:
            hits += 1
        else:
            misses.append((c["text"], c["to_patina"]))

    n = len(cases)
    print(f"  addressee  {hits}/{n}   ({hits/n*100:.0f}%)")
    print(f"  latency    {sum(times)/len(times)*1000:.0f} ms avg"
          f"   (first call includes model load)")
    if misses:
        print("\n  misses:")
        for text, want in misses:
            print(f'    "{text}"   should be {"TO Patina" if want else "not to Patina"}')

    print()
    if hits >= n - 3:
        print("  It was the prompt, not the model. Decompose the task and keep 1.5B.")
    elif hits > always_no:
        print("  Better than the constant baseline but not good enough. Try --model qwen2.5:3b.")
    else:
        print("  Still no better than guessing. Try --model qwen2.5:3b before anything else.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

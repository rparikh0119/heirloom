"""One-hour proof: can a small local model understand what the embeddings could not?

Scores a local LLM against 38 lines, 26 of them real utterances from the Nov 12
playtest that the embedding path mislearned (Palak's "okay" became take_photo and
fired ten times; "okay you're dumb" became heart).

The model NEVER writes a word Patina says. It fills in a form. The JSON schema is
enforced by the server at sampling time, so it cannot emit anything else.

    ollama serve                      (in another window)
    ollama pull qwen2.5:1.5b
    python scripts/comprehension_eval.py

    --model qwen2.5:1.5b   try llama3.2:1b, qwen2.5:3b, gemma2:2b
    --show-all             print every case, not just the misses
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

MEANS = ["greeting", "praise", "insult", "scold", "apology", "affection", "quiet",
         "sleep", "wake", "take_photo", "show_memory", "record_memory", "come_here",
         "question", "none"]

SCHEMA = {
    "type": "object",
    "properties": {
        "to_patina": {"type": "boolean"},
        "means": {"type": "string", "enum": MEANS},
        "warmth": {"type": "integer", "enum": [-1, 0, 1]},
    },
    "required": ["to_patina", "means", "warmth"],
}

SYSTEM = """You label speech heard by Patina, a small robot that sits on a desk.

Patina has no screen and never speaks. People in the room talk TO Patina, but they
also talk ABOUT Patina to each other, and about completely unrelated things. Your
only job is to label one line of speech. You never reply to the person.

to_patina: true only if the speaker is addressing Patina directly.
  Third person about the robot ("can I pet it", "it's so cool") is false: that is
  one human asking another. Muttering, laughter, filler and unrelated talk is false.
  Commands, greetings, praise and insults aimed at the robot are true.

means: what the line is doing. Use "none" when it is filler, laughter or unrelated.
warmth: -1 hostile, 0 neutral, 1 warm.

Examples:
  "good job buddy"   -> to_patina true,  means praise,   warmth 1
  "you're dumb"      -> to_patina true,  means insult,   warmth -1
  "can i pet it"     -> to_patina false, means question, warmth 0
  "okay"             -> to_patina false, means none,     warmth 0
  "take a picture"   -> to_patina true,  means take_photo, warmth 0"""


def ask(model: str, text: str) -> tuple[dict, float]:
    body = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": text}],
        "format": SCHEMA,
        "stream": False,
        "options": {"temperature": 0, "num_predict": 40},
    }).encode()
    req = urllib.request.Request(HOST, data=body, headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.load(r)
    return json.loads(out["message"]["content"]), time.perf_counter() - t0


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen2.5:1.5b")
    p.add_argument("--show-all", action="store_true")
    p.add_argument("--cases", default=str(CASES))
    a = p.parse_args()

    cases = json.loads(pathlib.Path(a.cases).read_text(encoding="utf-8"))["cases"]
    print(f"{a.model}  ·  {len(cases)} cases\n")

    addr = means = warm = 0
    worst, times = [], []

    for c in cases:
        try:
            got, dt = ask(a.model, c["text"])
        except urllib.error.URLError as e:
            print(f"Cannot reach Ollama at {HOST}\n  {e}\n  Start it with:  ollama serve")
            return 2
        times.append(dt)

        ok_a = got["to_patina"] == c["to_patina"]
        ok_m = got["means"] == c["means"]
        ok_w = got["warmth"] == c["warmth"]
        addr += ok_a
        means += ok_m
        warm += ok_w

        if not ok_a:
            worst.append(c)
        if a.show_all or not ok_a or not ok_m:
            mark = "ok  " if ok_a else "MISS"
            print(f'{mark} "{c["text"]}"')
            print(f'       want to_patina={c["to_patina"]} means={c["means"]} warmth={c["warmth"]}')
            print(f'       got  to_patina={got["to_patina"]} means={got["means"]} warmth={got["warmth"]}'
                  f'   [{dt*1000:.0f} ms]')

    n = len(cases)
    print(f"\n  addressee  {addr}/{n}   <- the one that matters. Wrong here = it learns from the room")
    print(f"  meaning    {means}/{n}")
    print(f"  warmth     {warm}/{n}")
    print(f"  latency    {sum(times)/len(times)*1000:.0f} ms avg, {max(times)*1000:.0f} ms worst")

    if worst:
        print("\n  Addressee misses, the ones that would still poison a cartridge:")
        for c in worst:
            print(f'    "{c["text"]}"  (old system learned it as {c["was_learned_as"]})')

    print()
    if addr >= n - 2:
        print("  VERDICT: ship it. Build the comprehension layer tomorrow.")
    elif addr >= n * 0.8:
        print("  VERDICT: promising. Try a bigger model or tighten the system prompt before committing.")
    else:
        print("  VERDICT: not with this model. Try qwen2.5:3b, then reconsider.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

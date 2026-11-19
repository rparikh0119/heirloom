"""Is the model confused, or is the JSON schema strangling it?

The addressee probe scored exactly the always-no baseline and answered "false"
to nearly everything, including "hi there" and "take a picture". A constant
output is a mechanical symptom, not a reasoning one.

So ask the same questions twice: once with the schema enforced, once as plain
text with nothing constrained, and print exactly what the model says.

    python scripts/raw_probe.py
    python scripts/raw_probe.py --model qwen2.5:3b
"""
from __future__ import annotations

import argparse
import json
import urllib.request

HOST = "http://localhost:11434/api/chat"

CASES = [
    ("hi there", True), ("take a picture", True), ("good night", True),
    ("okay you're dumb", True), ("can i pet it", False), ("okay", False),
    ("oh it's so cool", False), ("yeah what is the", False),
]

SYSTEM = ("Patina is a small robot on a desk. A person nearby says one line. "
          "Decide whether they are speaking TO Patina. "
          "Talking about Patina to another person is not speaking to it.")

SCHEMA = {"type": "object",
          "properties": {"to_patina": {"type": "boolean"}},
          "required": ["to_patina"]}


def ask(model, text, schema=None, system=SYSTEM):
    payload = {"model": model,
               "messages": [{"role": "system", "content": system},
                            {"role": "user", "content": text}],
               "stream": False,
               "options": {"temperature": 0, "num_predict": 80}}
    if schema:
        payload["format"] = schema
    req = urllib.request.Request(HOST, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["message"]["content"].strip()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen2.5:1.5b")
    a = p.parse_args()

    print(f"{a.model}\n")
    print("A. schema enforced")
    hits = 0
    for text, want in CASES:
        got = ask(a.model, text, SCHEMA)
        try:
            ok = json.loads(got)["to_patina"] == want
        except Exception:
            ok = False
        hits += ok
        print(f'   {"ok  " if ok else "MISS"} "{text}"  ->  {got}')
    print(f"   {hits}/{len(CASES)}\n")

    print("B. no schema, plain words, raw output")
    free = SYSTEM + " Answer with one word, yes or no."
    hits2 = 0
    for text, want in CASES:
        got = ask(a.model, text, None, free)
        ok = got.lower().startswith("yes") == want
        hits2 += ok
        print(f'   {"ok  " if ok else "MISS"} "{text}"  ->  {got[:70]!r}')
    print(f"   {hits2}/{len(CASES)}\n")

    if hits2 > hits + 1:
        print("  The schema is the problem. The model can reason, constrained decoding")
        print("  is flattening it. Parse plain text, or loosen the grammar.")
    elif hits2 <= len(CASES) // 2:
        print("  The model is the problem, not the plumbing. Escalate to qwen2.5:3b,")
        print("  and if that fails too, this approach is wrong for the deadline.")
    else:
        print("  Mixed. Read the raw answers above before deciding.")


if __name__ == "__main__":
    main()

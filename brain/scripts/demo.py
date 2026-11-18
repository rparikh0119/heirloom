"""Thursday's state, rebuilt from scratch every time.

    python scripts/demo.py           reset the demo cartridges and say what they hold
    python scripts/demo.py --check   say what they hold, change nothing

The problem this solves is boring and it ruins demos. The first beat of the run is meeting a droid
that knows nothing about you, and the last is a droid that knows six things. Rehearse that twice on
Wednesday and Thursday's blank droid is not blank: it has your rehearsal in it, your photos, your
voice, the words you taught it standing in a room by yourself. The recount reads straight out of the
cartridge (recount.py), so it will say all of that in front of the people deciding your funding.

So nothing is ever demoed out of a cartridge that gets written to. Masters live in demo_masters/ and
are never opened by the brain. Every run copies them into demo_live/ and runs from the copy.

    demo_masters/blank/      empty. The droid they meet first, and ask what it knows
    demo_masters/second/     empty. The body the cartridge gets moved into for the transfer

Both are blank on purpose. Everything the observer sees it learn, it learns in front of them.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.cartridge import Cartridge  # noqa: E402

BRAIN = Path(__file__).resolve().parents[1]
MASTERS = BRAIN / "cartridges" / "demo_masters"
LIVE = BRAIN / "cartridges" / "demo_live"
NEEDED = ("blank", "second")


def describe(folder: Path) -> str:
    """What a cartridge would say about you if it were asked right now."""
    if not folder.exists():
        return "missing"
    try:
        cart = Cartridge.open(folder)
    except Exception as err:                       # a half-written cartridge must not stop the demo
        return f"unreadable ({err})"
    words = cart.read_page(cart.active.id, "words")
    patina = cart.read_page(cart.active.id, "patina")
    journal = folder / "journal"
    photos = len(list(journal.glob("*.jpg"))) if journal.exists() else 0
    voices = len(list((journal / "voice").glob("*.wav"))) if (journal / "voice").exists() else 0
    bits = []
    if words:
        bits.append(f"{len(words)} learned phrase{'s' if len(words) != 1 else ''}")
    if patina:
        bits.append(f"{len(patina)} practised move{'s' if len(patina) != 1 else ''}")
    if photos:
        bits.append(f"{photos} photo{'s' if photos != 1 else ''}")
    if voices:
        bits.append(f"{voices} recording{'s' if voices != 1 else ''}")
    return "blank, it knows nothing about anyone" if not bits else ", ".join(bits)


def make_masters() -> None:
    MASTERS.mkdir(parents=True, exist_ok=True)
    for name in NEEDED:
        if not (MASTERS / name).exists():
            Cartridge.create(MASTERS / name, on=date.today())
            print(f"  made a master: demo_masters/{name}")


def reset() -> None:
    if LIVE.exists():
        shutil.rmtree(LIVE)
    LIVE.mkdir(parents=True)
    for name in NEEDED:
        shutil.copytree(MASTERS / name, LIVE / name)


def main() -> int:
    p = argparse.ArgumentParser(description="Rebuild the demo cartridges from their masters.")
    p.add_argument("--check", action="store_true", help="say what they hold, change nothing")
    a = p.parse_args()

    make_masters()
    if not a.check:
        reset()
        print("  reset demo_live/ from demo_masters/")
    print()
    for name in NEEDED:
        print(f"  {name:8} {describe(LIVE / name)}")
    dirty = [n for n in NEEDED if describe(MASTERS / n) != "blank, it knows nothing about anyone"]
    if dirty:
        print()
        print(f"  WARNING: a master has been written to: {', '.join(dirty)}")
        print("  The brain should never be pointed at demo_masters/. Point it at demo_live/.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""'What do you know about me?' and the silence a fresh droid answers it with.

Run:  python tests/test_recount.py

This is the closing beat of the demo, so the thing worth testing is that none of it can be faked.
Every line comes out of the cartridge, a blank one has nothing to say, and nothing in here composes
a sentence on Patina's behalf.
"""
import json
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.brain import HeirloomBrain  # noqa: E402
from heirloom.cartridge import Cartridge  # noqa: E402
from heirloom.events import Event  # noqa: E402
from heirloom.journal import Journal  # noqa: E402
from heirloom.perception.intents import match  # noqa: E402
from heirloom.recount import how_long, what_it_knows  # noqa: E402

CHECKS = []
WORDS = {"lights out": {"event": "sleep", "uses": 4}, "cheese": {"event": "take_photo", "uses": 2},
         "nice one": {"event": "good", "uses": 9}, "off you go": {"event": "go_home", "uses": 1}}
MOVES = [{"name": "curious", "uses": 13}, {"name": "hello", "uses": 10}, {"name": "sad", "uses": 1}]


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def kinds(beats):
    return [b.kind for b in beats]


@check("a fresh droid says it doesn't know you, and says nothing else")
def _():
    beats = what_it_knows({}, [], "", [], [])
    assert kinds(beats) == ["nothing"], kinds(beats)
    assert how_long(beats) < 4.0, how_long(beats)


@check("it builds from what it has practised up to your own voice")
def _():
    voices = [(Path("a.wav"), {"said": "the pasta recipe", "when": "2026-11-12T19:03:57", "seconds": 4.0})]
    beats = what_it_knows(WORDS, MOVES, "usually around in the evening", [Path("p.jpg")], voices)
    assert kinds(beats) == ["practised", "habit", "words", "words", "words", "photo", "voice", "settle"], kinds(beats)


@check("it names your most-used phrases, not all of them")
def _():
    beats = what_it_knows(WORDS, [], "", [], [])
    said = [b.data["phrase"] for b in beats if b.kind == "words"]
    assert said == ["nice one", "lights out", "cheese"], said


@check("a move it has barely done is not something it has practised")
def _():
    beats = what_it_knows({}, [{"name": "sad", "uses": 1}], "", [], [])
    assert kinds(beats) == ["nothing"], kinds(beats)


@check("it only claims what the cartridge has")
def _():
    assert "photo" not in kinds(what_it_knows(WORDS, MOVES, "x", [], []))
    assert "voice" not in kinds(what_it_knows(WORDS, MOVES, "x", [Path("p.jpg")], []))
    assert "habit" not in kinds(what_it_knows(WORDS, MOVES, "", [], []))


@check("a long recording doesn't run away with the ending")
def _():
    long = [(Path("a.wav"), {"said": "...", "when": "2026-11-12T19:03:57", "seconds": 45.0})]
    beats = what_it_knows({}, [], "", [], long)
    assert next(b for b in beats if b.kind == "voice").hold <= 7.0


@check("the whole thing is demo-length, not a lecture")
def _():
    voices = [(Path("a.wav"), {"said": "x", "when": "2026-11-12T19:03:57", "seconds": 9.6})]
    n = how_long(what_it_knows(WORDS, MOVES, "usually around in the evening", [Path("p.jpg")], voices))
    assert 12.0 <= n <= 30.0, n


@check("nothing here writes a sentence on its behalf: every line quotes the cartridge")
def _():
    beats = what_it_knows(WORDS, MOVES, "usually around in the evening", [], [])
    for b in beats:
        if b.kind == "words":
            assert b.data["phrase"] in WORDS
        if b.kind == "habit":
            assert b.says == "usually around in the evening"
        if b.kind == "practised":
            assert b.data["move"] in {m["name"] for m in MOVES}


# ---------- in the brain ----------

def loaded():
    src = Path("/mnt/user-data/uploads/HEIRLOOM/brain/cartridges/class_Palak")
    if not src.exists():
        return None
    dst = Path(tempfile.mkdtemp()) / "c"
    shutil.copytree(src, dst)
    return Cartridge.open(dst)


def brain(cart):
    out = {"sounds": [], "clips": [], "photos": []}
    b = HeirloomBrain(play_sound=out["sounds"].append, cartridge=cart,
                      play_clip=lambda w: out["clips"].append(len(w)),
                      show_photo=out["photos"].append)
    return b, out


def sit(b, seconds):
    for _ in range(int(seconds * 30)):
        b.step(1 / 30, (0, 0, 0.5))


@check("asking it is a real command, not a demo script")
def _():
    assert match("what do you know about me", loose=True)[1] == "what_you_know"
    assert match("tell me what you know", loose=True)[1] == "what_you_know"


@check("a loaded cartridge recounts, projects, plays your voice, and finishes")
def _():
    cart = loaded()
    if cart is None:
        return
    b, out = brain(cart)
    b.handle(Event("what_you_know", source="voice", data={"said": "what do you know about me"}))
    assert b.mode == "recounting"
    sit(b, 30)
    assert out["clips"], "it never played the voice memory"
    assert any(p is not None for p in out["photos"]), "it never projected anything"
    assert out["photos"][-1] is None, "it left the projector on"
    assert b.mode != "recounting" and not b._beats


@check("a blank droid asked the same question has nothing, and that is the whole point")
def _():
    cart = Cartridge.create(Path(tempfile.mkdtemp()) / "c", on=date.today())
    b, out = brain(cart)
    b.journal = Journal(cart.folder / "journal")       # empty, no sample fallback
    (cart.folder / "journal").mkdir(parents=True, exist_ok=True)
    b.handle(Event("what_you_know", source="voice", data={"said": "what do you know about me"}))
    assert len(b._beats) == 1 and b._beats[0].kind == "nothing", b._beats
    sit(b, 6)
    assert not out["clips"] and b.mode != "recounting"


@check("it lands in silence: the agenda doesn't pipe up right after the closer")
def _():
    cart = loaded()
    if cart is None:
        return
    b, out = brain(cart)
    b.handle(Event("what_you_know", source="voice", data={"said": "what do you know about me"}))
    sit(b, 30)
    after = len(out["sounds"])
    sit(b, 12)
    assert len(out["sounds"]) == after, out["sounds"][after:]


@check("the overlay can show the line it is on")
def _():
    cart = loaded()
    if cart is None:
        return
    b, _ = brain(cart)
    b.handle(Event("what_you_know", source="voice", data={"said": "what do you know about me"}))
    assert b.wear_state()["recount_line"], b.wear_state()["recount_line"]
    sit(b, 30)
    assert b.wear_state()["recount_line"] == ""


def main() -> int:
    bad = 0
    for label, fn in CHECKS:
        try:
            fn()
            print(f"  ok    {label}")
        except AssertionError as e:
            bad += 1
            print(f"  FAIL  {label}  {e}")
    print(f"\n{len(CHECKS) - bad}/{len(CHECKS)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

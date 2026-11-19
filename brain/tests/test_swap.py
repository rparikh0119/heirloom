"""Swapping a cartridge without restarting anything.

Run:  python tests/test_swap.py

Thursday has several people trying it one after another, and between them nobody is walking to a
laptop to retype a command. So the headset sends one message and the droid becomes someone else:

    {"type":"command","name":"reset"}                    the next person, a blank droid
    {"type":"command","name":"load","which":"guest_2"}   back to someone from earlier
    {"type":"command","name":"blank"}                    a blank one in the same body

scripts/run.py handles those by building a new brain on the new cartridge. These checks are on the
part that has to be true for that to mean anything: everything that makes the droid itself lives in
the file, so the swap is not a trick, it is the project's own claim executed.
"""
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.brain import HeirloomBrain  # noqa: E402
from heirloom.cartridge import Cartridge  # noqa: E402
from heirloom.events import Event  # noqa: E402

CHECKS = []


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def speech(n=3, hz=140.0, sr=16000):
    parts = []
    for i in range(n):
        k = int(sr * 0.18)
        f = np.geomspace(hz + 8 * i, hz + 8 * i + 10, k)
        ph = 2 * np.pi * np.cumsum(f) / sr
        parts += [0.5 * (np.sin(ph) + 0.4 * np.sin(2 * ph)), np.zeros(int(sr * 0.09))]
    return np.concatenate(parts).astype(np.float32)


def fresh(where, name):
    return Cartridge.create(Path(where) / name, on=date.today())


def brain(cart):
    out = []
    return HeirloomBrain(play_sound=out.append, cartridge=cart), out


def teach(b, phrase, event="show_memory"):
    """Say something it can't place, then show it what you meant."""
    b.handle(Event("unknown", source="voice",
                   data={"said": phrase, "audio": speech(), "sr": 16000}))
    b.pass_time(1.5)
    b.handle(Event(event, source="voice", data={"said": phrase}))


@check("a guest teaches it something and it keeps it")
def _():
    tmp = tempfile.mkdtemp()
    c = fresh(tmp, "guest_1")
    b, _ = brain(c)
    teach(b, "alright show me yesterday")
    assert "alright show me yesterday" in c.read_page(c.active.id, "words")


@check("the next guest gets a droid that has never met anyone")
def _():
    tmp = tempfile.mkdtemp()
    one = fresh(tmp, "guest_1")
    b, _ = brain(one)
    teach(b, "alright show me yesterday")

    two = fresh(tmp, "guest_2")                     # the reset command, in one line
    b2, _ = brain(two)
    assert b2.cartridge.read_page(b2.cartridge.active.id, "words") == {}
    b2._start_recount()
    assert len(b2._beats) == 1 and b2._beats[0].kind == "nothing", b2._beats


@check("and the first guest's droid is still there when you go back to it")
def _():
    tmp = tempfile.mkdtemp()
    one = fresh(tmp, "guest_1")
    b, _ = brain(one)
    teach(b, "alright show me yesterday")
    del b

    back, _ = brain(Cartridge.open(Path(tmp) / "guest_1"))   # the load command
    assert "alright show me yesterday" in back.cartridge.read_page(back.cartridge.active.id, "words")
    back._start_recount()
    assert any(x.kind == "words" for x in back._beats), [x.kind for x in back._beats]


@check("a swap carries the practised moves too, not just the words")
def _():
    tmp = tempfile.mkdtemp()
    one = fresh(tmp, "guest_1")
    b, _ = brain(one)
    for _ in range(6):
        b.handle(Event("good", source="hands"))
        b.pass_time(2.0)
    before = b.cartridge.read_page(one.active.id, "patina")
    assert before, "nothing was practised"
    back, _ = brain(Cartridge.open(Path(tmp) / "guest_1"))
    assert back.cartridge.read_page(back.cartridge.active.id, "patina") == before


@check("the new brain really is new: no leftover open questions from the last person")
def _():
    tmp = tempfile.mkdtemp()
    b, _ = brain(fresh(tmp, "guest_1"))
    b.handle(Event("unknown", source="voice",
                   data={"said": "who is my little bean", "audio": speech(), "sr": 16000}))
    assert b._open, "it should be holding a question"
    b2, _ = brain(fresh(tmp, "guest_2"))
    assert not b2._open and not b2._beats and b2.recount_line == ""


@check("every droid in the room reads its own label, so two are never confused")
def _():
    tmp = tempfile.mkdtemp()
    a, _ = brain(fresh(tmp, "guest_1"))
    c, _ = brain(fresh(tmp, "guest_2"))
    a.label, c.label = "GUEST 1", "BLANK"
    assert a.wear_state()["label"] == "GUEST 1"
    assert c.wear_state()["label"] == "BLANK"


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

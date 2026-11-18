"""The repair loop: Patina asks about what it didn't catch, you rephrase, it learns.

Run:  python tests/test_echo_loop.py

Nov 12, five playtests: every session ended the same way. Hi, hello, a gesture, a pause,
"now what?". Patina had about fifteen answers and no way to ask anything, so once you had
spent them there was nothing left to do. These checks cover the turn that fixes that, and
the thing worth noticing is that the conversation and the learning are the same gesture:
you repeat yourself because it asked, and repeating yourself is what teaches it.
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
from heirloom.sound import chirps  # noqa: E402

CHECKS = []
SR = 16000


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def speech(syllables=3, hz=140.0, sr=SR):
    """A clip that sounds voiced enough to pull a pitch contour off."""
    parts = []
    for i in range(syllables):
        n = int(sr * 0.18)
        f = np.geomspace(hz + 8 * i, hz + 8 * i + 10, n)
        phase = 2 * np.pi * np.cumsum(f) / sr
        parts += [0.5 * (np.sin(phase) + 0.4 * np.sin(2 * phase)), np.zeros(int(sr * 0.09))]
    return np.concatenate(parts).astype(np.float32)


def brain(cart=None):
    sounds = []
    b = HeirloomBrain(play_sound=sounds.append, cartridge=cart)
    return b, sounds


def heard(text, audio=True, sr=SR):
    data = {"said": text}
    if audio:
        data |= {"audio": speech(), "sr": sr}
    return Event("unknown", source="voice", data=data)


@check("words it can't place, with the clip: it hands the sentence back instead of 'huh'")
def _(tmp):
    b, sounds = brain()
    b.handle(heard("alright show me yesterday"))
    assert sounds and sounds[-1] != "huh", sounds
    assert b.expr.name == "curious", b.expr.name


@check("the echo is really an echo: a different sentence makes a different sound")
def _(tmp):
    b, _ = brain()
    b.handle(heard("alright show me yesterday"))
    first = chirps.render("echo", variation=0.0).copy()
    b.pass_time(10)
    b.handle(Event("unknown", source="voice",
                   data={"said": "who is my little bean", "audio": speech(5, hz=200), "sr": SR}))
    second = chirps.render("echo", variation=0.0)
    assert len(first) != len(second) or not np.allclose(first, second[:len(first)])


@check("no clip, no echo: it still asks the old way rather than going silent")
def _(tmp):
    b, sounds = brain()
    b.handle(heard("alright show me yesterday", audio=False))
    assert sounds == ["huh"], sounds


@check("it does not chirp questions at people talking to each other")
def _(tmp):
    b, sounds = brain()
    b.handle(heard("can i pet it"))          # one human asking another
    assert "echo" not in sounds, sounds


@check("still only asks once in a while, however good the question sounds")
def _(tmp):
    b, sounds = brain()
    b.handle(heard("alright show me yesterday"))
    b.pass_time(2)
    b.handle(heard("what time is it"))
    assert len(sounds) == 1, sounds


@check("a clip it cannot read falls back instead of taking the brain down")
def _(tmp):
    b, sounds = brain()
    b.handle(Event("unknown", source="voice",
                   data={"said": "mm", "audio": np.zeros(SR, dtype=np.float32), "sr": SR}))
    assert sounds == ["huh"], sounds


@check("the whole loop: it asks, you rephrase, it learns the words you used")
def _(tmp):
    c = Cartridge.create(tmp / "c", on=date.today())
    b, sounds = brain(c)

    b.handle(heard("alright show me yesterday"))        # 1. not a phrase it knows
    assert sounds[-1] != "huh", "it should have asked in your own cadence"

    b.pass_time(1.5)
    b.handle(Event("show_memory", source="voice", data={"said": "show me a memory"}))   # 2. you rephrase

    learned = c.read_page("L1", "words")                 # 3. it keeps your way of saying it
    assert "alright show me yesterday" in learned, learned
    assert learned["alright show me yesterday"]["event"] == "show_memory", learned


@check("overheard speech still never becomes vocabulary")
def _(tmp):
    c = Cartridge.create(tmp / "c", on=date.today())
    b, _ = brain(c)
    b.handle(heard("oh it's so cool"))
    b.pass_time(1.5)
    b.handle(Event("good", source="hands"))
    assert c.read_page("L1", "words") == {}, c.read_page("L1", "words")


def main() -> int:
    bad = 0
    for label, fn in CHECKS:
        with tempfile.TemporaryDirectory() as d:
            try:
                fn(Path(d))
                print(f"  ok    {label}")
            except AssertionError as e:
                bad += 1
                print(f"  FAIL  {label}  {e}")
    print(f"\n{len(CHECKS) - bad}/{len(CHECKS)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

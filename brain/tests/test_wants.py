"""Wants: what Patina does when nobody asked it to do anything.

Run:  python tests/test_wants.py

The behaviour under test is mostly restraint. It is easy to make a robot that bids constantly and
that robot is a notification with a face, so most of what follows checks that it shuts up: it waits
for real dead air, it only ever does the most pressing one thing, and being ignored makes it quieter
rather than louder.
"""
import random
import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.behavior.wants import BETWEEN, QUIET_ENOUGH, Wants, World  # noqa: E402
from heirloom.brain import HeirloomBrain  # noqa: E402
from heirloom.cartridge import Cartridge  # noqa: E402
from heirloom.events import Event  # noqa: E402

CHECKS = []
HERE = World(quiet=300.0, you_there=True, unsure=1, photos=5)


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def wants(seed=0, rate=1.0):
    return Wants(random.Random(seed), rate=rate)


def run(w, seconds, world, step=1.0, start=0.0, settled=True):
    """Tick it for a while, collecting whatever it decided to do.

    `settled=False` starts the clock at zero quiet and lets it build, the way a real session does.
    """
    out, t, quiet = [], start, world.quiet if settled else 0.0
    for _ in range(int(seconds / step)):
        t += step
        quiet += step
        here = world if settled else World(quiet=quiet, you_there=world.you_there,
                                           unsure=world.unsure, photos=world.photos,
                                           anniversary=world.anniversary)
        b = w.step(t, here)
        if b:
            out.append((t, b.want))
    return out


@check("it stays quiet while anything is still happening")
def _():
    w = wants()
    assert run(w, 600, World(quiet=5.0, you_there=True, unsure=3, photos=9)) == []


@check("it waits for real dead air before its first bid")
def _():
    w = wants()
    first = run(w, 600, HERE, settled=False)[0][0]
    assert first >= QUIET_ENOUGH, first


@check("one thing at a time, never two at once")
def _():
    w = wants()
    times = [t for t, _ in run(w, 1800, HERE)]
    gaps = [b - a for a, b in zip(times, times[1:])]
    assert all(g >= BETWEEN for g in gaps), min(gaps)


@check("being ignored makes it quieter, not louder")
def _():
    w = wants()
    times = [t for t, _ in run(w, 2400, HERE)]
    early = [b - a for a, b in zip(times, times[1:])][:3]
    late = [b - a for a, b in zip(times, times[1:])][-3:]
    assert sum(late) / 3 > sum(early) / 3 * 1.5, (early, late)


@check("an hour of being ignored buys near silence, not the same rate forever")
def _():
    out = run(wants(), 3600, HERE)
    assert len(out) <= 14, len(out)
    first_half = [t for t, _ in out if t <= 1800]
    second_half = [t for t, _ in out if t > 1800]
    assert len(second_half) < len(first_half) / 2, (len(first_half), len(second_half))


@check("being answered relaxes everything")
def _():
    w = wants()
    run(w, 2400, HERE)
    assert any(x.ignored for x in w.all)
    w.answered()
    assert all(x.ignored == 0 for x in w.all) and w.open is None


@check("with nobody there it keeps only the want that was never about you")
def _():
    w = wants()
    alone = World(quiet=300.0, you_there=False, unsure=3, photos=9)
    names = {n for _, n in run(w, 3600, alone)}
    assert names == {"to itself"}, names


@check("no open question, no asking about one")
def _():
    w = wants()
    names = {n for _, n in run(w, 1800, World(quiet=300.0, you_there=True, unsure=0, photos=5))}
    assert "ask again" not in names, names


@check("no photos, nothing to show")
def _():
    w = wants()
    names = {n for _, n in run(w, 1800, World(quiet=300.0, you_there=True, unsure=1, photos=0))}
    assert "show you" not in names, names


@check("a year ago today outranks any other photo")
def _():
    plain = World(quiet=300.0, you_there=True, photos=5)
    today = World(quiet=300.0, you_there=True, photos=5, anniversary=True)
    w1, w2 = wants(3), wants(3)
    assert w2.all[1].pressure(today) > w1.all[1].pressure(plain)
    assert run(wants(3), 200, today)[0][1] == "show you"


@check("rate 0 turns the agenda off entirely")
def _():
    assert run(wants(rate=0.0), 3600, HERE) == []


@check("over twenty quiet minutes it is noticeably present and nowhere near constant")
def _():
    out = run(wants(11), 1200, HERE)
    assert 6 <= len(out) <= 22, len(out)
    assert len({n for _, n in out}) >= 3, "it should have more than one thing on its mind"


# ---------- in the brain ----------

def speech(n=3, hz=140.0, sr=16000):
    parts = []
    for i in range(n):
        k = int(sr * 0.18)
        f = np.geomspace(hz + 8 * i, hz + 8 * i + 10, k)
        ph = 2 * np.pi * np.cumsum(f) / sr
        parts += [0.5 * (np.sin(ph) + 0.4 * np.sin(2 * ph)), np.zeros(int(sr * 0.09))]
    return np.concatenate(parts).astype(np.float32)


def sit_there(b, seconds):
    for _ in range(int(seconds * 30)):
        b.step(1 / 30, (0, 0, 0.5))


@check("a phrase it never placed comes back up on its own")
def _():
    sounds = []
    c = Cartridge.create(Path(tempfile.mkdtemp()) / "c", on=date.today())
    b = HeirloomBrain(play_sound=sounds.append, cartridge=c)
    b.wants.rng = random.Random(7)
    b.handle(Event("unknown", source="voice",
                   data={"said": "my new little guy", "audio": speech(), "sr": 16000}))
    assert b._open and b._open[0][0] == "my new little guy", b._open
    sounds.clear()
    sit_there(b, 60)
    assert "echo" in sounds, sounds
    assert not b._open, "it asked, so the question is no longer waiting"


@check("it does not interrupt its own nap to make conversation")
def _():
    c = Cartridge.create(Path(tempfile.mkdtemp()) / "c", on=date.today())
    b = HeirloomBrain(play_sound=lambda n: None, cartridge=c)
    b.handle(Event("unknown", source="voice",
                   data={"said": "my new little guy", "audio": speech(), "sr": 16000}))
    b._set_mode("sleep")
    before = b.wants.last_bid
    sit_there(b, 90)
    assert b.wants.last_bid == before, "it bid while asleep"


@check("answering it puts the question to rest")
def _():
    c = Cartridge.create(Path(tempfile.mkdtemp()) / "c", on=date.today())
    b = HeirloomBrain(play_sound=lambda n: None, cartridge=c)
    sit_there(b, 40)
    for want in b.wants.all:
        want.ignored = 2
    b.handle(Event("good", source="hands"))
    assert all(w.ignored == 0 for w in b.wants.all)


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

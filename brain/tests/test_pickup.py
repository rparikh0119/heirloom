"""Picking Patina up.

Run:  python tests/test_pickup.py

Every tester on Nov 12 tried to lift it and nothing happened, which means every observer on
Thursday will try too. In MR this is simulated, but it is the hardware story told early: the copper
droid feels the same lift through the LSM6DSOX that is already on the parts list, the way Cozmo
sent RobotPoked and Vector objected to being held up.

Unity sends three events and two details:

    picked_up   data.fast        true when the grab was sudden
    held        data.height
    put_down    data.same_spot   false when it has been moved somewhere new

The brain splits those into five reactions, so what it feels about being handled lives in the
reaction files with the rest of its character rather than in a branch in the brain.
"""
import sys
import tempfile
from datetime import date
from pathlib import Path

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


def brain(cart=None):
    sounds = []
    return HeirloomBrain(play_sound=sounds.append, cartridge=cart), sounds


def cart():
    return Cartridge.create(Path(tempfile.mkdtemp()) / "c", on=date.today())


def lift(b, **data):
    b.handle(Event("picked_up", source="link", data=data))


def run(b, seconds=3.0):
    for _ in range(int(seconds * 30)):
        b.step(1 / 30, (0, 0, 0.5))


@check("snatched off the desk: it startles")
def _():
    b, sounds = brain()
    lift(b, fast=True)
    assert b.expr.name == "startle" and sounds == ["wake"], (b.expr.name, sounds)


@check("picked up gently: curious, not alarmed")
def _():
    b, sounds = brain()
    lift(b, fast=False)
    assert b.expr.name == "curious", b.expr.name


@check("no detail from the body is treated as a sudden one")
def _():
    b, _ = brain()
    lift(b)
    assert b.expr.name == "startle", b.expr.name


@check("held: it stops bracing and purrs")
def _():
    b, sounds = brain()
    b.handle(Event("held", source="link", data={"height": 0.4}))
    assert b.expr.name == "listen" and sounds == ["content"], (b.expr.name, sounds)


@check("put back where it was: a shake, then still")
def _():
    b, sounds = brain()
    b.handle(Event("put_down", source="link", data={"same_spot": True}))
    assert b.expr.name == "settle" and sounds == ["saved"], (b.expr.name, sounds)


@check("put down somewhere new: it looks the place over first")
def _():
    b, _ = brain()
    b.handle(Event("put_down", source="link", data={"same_spot": False}))
    assert b.expr.name == "survey", b.expr.name


@check("a whole handling, start to finish, in order")
def _():
    b, sounds = brain(cart())
    seen = []
    for name, data in (("picked_up", {"fast": True}), ("held", {"height": 0.35}),
                       ("put_down", {"same_spot": False})):
        b.handle(Event(name, source="link", data=data))
        seen.append(b.expr.name)
        run(b, 3.0)
    assert seen == ["startle", "listen", "survey"], seen


@check("picking up a sleeping droid does not leave it asleep")
def _():
    b, _ = brain(cart())
    b._set_mode("sleep")
    lift(b, fast=True)
    b.handle(Event("held", source="link", data={"height": 0.4}))
    assert b.mode != "sleep", "it slept through being carried off"


@check("it does not startle in the middle of telling you what it knows")
def _():
    b, _ = brain(cart())
    b.handle(Event("what_you_know", source="voice", data={"said": "what do you know about me"}))
    before = b.expr.name
    lift(b, fast=True)
    assert b.expr.name == before, b.expr.name


@check("being handled wears in like anything else it does")
def _():
    c = cart()
    b, _ = brain(c)
    for _ in range(6):
        lift(b, fast=True)
        run(b, 2.0)
    page = c.read_page(c.active.id, "patina")
    assert page.get("startle", {}).get("uses", 0) >= 5, page
    pat = next(w for w in b.wear if w.name == "patina")
    assert pat.settle.get("startle", 0.0) > 0.0, "it has not settled into it at all"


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

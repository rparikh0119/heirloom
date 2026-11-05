"""Checks Patina's heartbeat (Nov 5): its own steady rhythm, quickening when something happens,
slowing asleep, deeper when cared for, uneven when neglected, and a bigger lift after a long time alone.
Run:  python tests/test_pulse.py
"""
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.brain import HeirloomBrain  # noqa: E402
from heirloom.cartridge import Cartridge  # noqa: E402
from heirloom.events import Event  # noqa: E402
from heirloom.pulse import RESTING, Pulse  # noqa: E402

CHECKS = []
FRONT = (0.0, 0.2, 0.6)


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def run(p, secs, mode="awake", present=True, dt=1 / 30):
    for _ in range(int(secs / dt)):
        p.step(dt, mode, present)


def intervals(p, secs, mode="awake", present=True, dt=1 / 120):
    times, last, t = [], p.beats, 0.0
    for _ in range(int(secs / dt)):
        p.step(dt, mode, present)
        t += dt
        if p.beats != last:
            last = p.beats
            times.append(t)
    return [b - a for a, b in zip(times, times[1:])]


@check("every droid has its own resting heartbeat, the same every time it starts")
def _(tmp):
    a, b, a2 = Pulse("hl-1a2b"), Pulse("hl-9f3c"), Pulse("hl-1a2b")
    assert RESTING[0] <= a.resting <= RESTING[1] and a.resting == a2.resting
    assert len({Pulse(f"hl-{i:04x}").resting for i in range(20)}) > 10


@check("a passed-down droid keeps its heartbeat")
def _(tmp):
    cart = Cartridge.create(tmp / "c")
    before = HeirloomBrain(play_sound=lambda n: None, cartridge=cart).pulse.resting
    cart.handoff("the next keeper")
    after = HeirloomBrain(play_sound=lambda n: None, cartridge=Cartridge.open(tmp / "c")).pulse.resting
    assert before == after


@check("at rest it beats at its resting rate")
def _(tmp):
    p = Pulse("x")
    gaps = intervals(p, 20)
    assert abs(60 / statistics.mean(gaps) - p.resting) < 1.5, (60 / statistics.mean(gaps), p.resting)


@check("something happening quickens it, then it settles back")
def _(tmp):
    p = Pulse("x")
    p.on_event("wave")
    fast = p.bpm()
    assert fast > p.resting * 1.3
    run(p, 30)
    assert p.bpm() < p.resting * 1.05


@check("asleep it beats slower and the glow swells less")
def _(tmp):
    p = Pulse("x")
    assert p.bpm("sleep") < p.bpm("awake") * 0.7 and p.depth("sleep") < p.depth("awake")


@check("petting deepens the beat, insults make it shallower")
def _(tmp):
    p = Pulse("x")
    d0 = p.depth()
    for _ in range(3):
        p.on_event("pet")
    assert p.depth() > d0
    for _ in range(6):
        p.on_event("offended")
    assert p.depth() < d0


@check("cared for, the rhythm is steady. Neglected, it goes uneven")
def _(tmp):
    cared, cold = Pulse("x"), Pulse("x")
    cared.comfort, cold.comfort = 0.9, 0.2
    a, b = intervals(cared, 30), intervals(cold, 30)
    assert statistics.pstdev(a) < 0.02 and statistics.pstdev(b) > 0.05, (statistics.pstdev(a), statistics.pstdev(b))


@check("coming back after a long time means more than coming back after a minute")
def _(tmp):
    short, long_ = Pulse("x"), Pulse("x")
    run(short, 60, present=False)
    run(long_, 1800, present=False, dt=1.0)
    short.on_arrive(); long_.on_arrive()
    assert long_.excitement > short.excitement + 0.4


@check("alone for hours, comfort fades but never to nothing")
def _(tmp):
    p = Pulse("x")
    run(p, 6 * 3600, present=False, dt=5.0)
    assert 0.19 < p.comfort < 0.25


@check("the brain's light channel beats: dims between beats, full on them")
def _(tmp):
    b = HeirloomBrain(play_sound=lambda n: None)
    lights = []
    for _ in range(300):
        pose, _ = b.step(1 / 30, FRONT)
        lights.append(pose.light)
    tail = lights[120:]
    assert max(tail) - min(tail) > 0.1, (min(tail), max(tail))


@check("a wave in the brain quickens the heartbeat, and the overlay can show it")
def _(tmp):
    b = HeirloomBrain(play_sound=lambda n: None)
    for _ in range(300):
        b.step(1 / 30, FRONT)
    before = b.pulse.bpm()
    b.handle(Event("wave", source="hands"))
    assert b.pulse.bpm() > before * 1.2
    assert b.wear_state()["pulse"]["bpm"] == round(b.pulse.bpm(b.mode))


def main() -> None:
    ok = 0
    for label, fn in CHECKS:
        with tempfile.TemporaryDirectory() as d:
            try:
                fn(Path(d))
                ok += 1
                print(f"  PASS  {label}")
            except Exception as e:  # noqa: BLE001
                print(f"  FAIL  {label}\n        {type(e).__name__}: {e}")
    print(f"\n{ok}/{len(CHECKS)} passed")


if __name__ == "__main__":
    main()

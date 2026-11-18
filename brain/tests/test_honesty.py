"""The rule, as something that fails the build.

Run:  python tests/test_honesty.py

    Patina may express its state. It may never claim a feeling.

That line is the whole argument for why this droid does not talk, and it is easy to agree with and
easy to break by accident. Sophia is uncanny because she speaks like a person and understands
nothing. Baymax is loved because Disney stripped out the facial expressions, the squash and stretch
and the overlap on purpose, so he states conditions instead of performing them. The difference is
not how expressive a robot is, R2 is extremely expressive. It is whether it asserts an inner life
in a channel that can lie.

Three channels here could lie, so three things are checked:

    the heartbeat   pulse.py owns the light. An expression that beats it is faking a vital sign,
                    which is the one signal an observer cannot read as their own interpretation
    language        Patina has no words of its own. Not one canned line, ever
    its voice       every chirp is generated. Nothing it says is a recording of anything

These passed on Nov 15 after the love expression was caught keyframing a double heartbeat over the
real one.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from heirloom.pulse import Pulse  # noqa: E402
from heirloom.sound import chirps  # noqa: E402

BRAIN = pathlib.Path(__file__).resolve().parents[1]
CHECKS = []
SPEECH_FIELDS = {"say", "says", "speak", "speech", "text", "line", "voice_line", "utterance"}


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def light_of(expression: dict) -> list[float]:
    return [k["ch"]["light"] for k in expression["keys"] if "light" in k["ch"]]


def turns(values: list[float]) -> int:
    """How many times it changes direction. A level is 0, a ramp is 0, a beat is 2 or more."""
    moves = [b - a for a, b in zip(values, values[1:]) if abs(b - a) > 1e-9]
    return sum(1 for a, b in zip(moves, moves[1:]) if (a > 0) != (b > 0))


@check("no expression fakes a heartbeat: the light is the pulse's to move")
def _():
    for f in sorted((BRAIN / "expressions").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        n = turns(light_of(d))
        assert n <= 1, f"{f.stem} beats the light {n} times. That is a vital sign it does not have"


@check("expressions may still set a level: brighter when busy, dim when winding down")
def _():
    kinds = {f.stem: light_of(json.loads(f.read_text(encoding="utf-8")))
             for f in (BRAIN / "expressions").glob("*.json")}
    assert any(v for v in kinds.values()), "nothing touches the light at all, which is over-correcting"


@check("the heartbeat is real: it quickens when something happens")
def _():
    p = Pulse()
    for _ in range(30):
        p.step(0.1, "awake", True)
    resting = p.bpm("awake")
    p.on_event("heart")
    for _ in range(10):
        p.step(0.1, "awake", True)
    assert p.bpm("awake") > resting + 10, (resting, p.bpm("awake"))


@check("Patina has no words of its own: no reaction carries a line to say")
def _():
    for f in sorted((BRAIN / "reactions").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        bad = SPEECH_FIELDS & set(d)
        assert not bad, f"{f.stem} would have it say something: {sorted(bad)}"


@check("every chirp is made, not played back: there are no audio files to recite")
def _():
    for name, recipe in chirps.CHIRPS.items():
        assert callable(recipe), name
    assert not list((BRAIN / "expressions").glob("*.wav"))
    assert not list((BRAIN / "reactions").glob("*.wav"))


@check("the only human voice in the droid is one you chose to record")
def _():
    sound = BRAIN / "heirloom" / "sound"
    assert not list(sound.rglob("*.wav")), "there is baked audio in the voice folder"
    assert not list(sound.rglob("*.mp3"))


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

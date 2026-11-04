"""Checks the Nov 4 intuitiveness pass: nothing a new person naturally does should meet silence that reads as broken.
Petting, high fives, stirring when asleep, leaning in, the questions strangers ask first, and the overlay hint.
Run:  python tests/test_intuitive.py
"""
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from heirloom.brain import CLOSE_COOLDOWN, HINT_AFTER, STIR_WINDOW, HeirloomBrain  # noqa: E402
from heirloom.cartridge import Cartridge  # noqa: E402
from heirloom.events import Event  # noqa: E402
from heirloom.perception.gestures import GestureDetector  # noqa: E402
from heirloom.perception.intents import match  # noqa: E402
from test_gestures import make_hand, msg  # noqa: E402

CHECKS = []
FRONT = (0.0, 0.2, 0.6)        # someone sitting at the desk, 60 cm away


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def hands(frames, secs):
    g, out = GestureDetector(), []
    for i in range(int(secs * 30)):
        out += g.step(1 / 30, frames(i / 30))
    return out


def droid(tmp: Path, learn=False):
    cart = Cartridge.create(tmp / "c")
    sounds = []
    b = HeirloomBrain(play_sound=sounds.append, cartridge=cart, learn=learn)
    b.now = datetime.now().replace(hour=13, minute=0, second=0, microsecond=0)
    b.sounds = sounds
    return b


def tick(b, secs, head=FRONT):
    for _ in range(int(secs * 30)):
        b.step(1 / 30, head)


# ---------------------------------------------------------------------------------------------
# Hands

def pet_hand(x=0.0):
    """Palm down, fingers toward its head, resting on top of it."""
    return make_hand(wrist=(x, 0.06, 0.10), up=(0, 0, -1), normal=(0, -1, 0))


@check("a hand resting on its head is petting, and nothing else")
def _(tmp):
    assert hands(lambda t: msg(pet_hand()), 1.5) == ["pet"]


@check("stroking right in front of its face is petting, never a wave")
def _(tmp):
    def frames(t):
        x = 0.05 if int(t * 6) % 2 else -0.05          # side to side, 3 times a second, 9 cm from its head
        return msg(make_hand(wrist=(x, -0.05, 0.09)))
    out = hands(frames, 2.0)
    assert "wave" not in out and "pet" in out, out


@check("a high five is praise")
def _(tmp):
    def frames(t):
        z = max(0.17, 0.55 - 1.0 * t) if t < 0.6 else 0.17 + (t - 0.6) * 1.0   # push in fast, then pull back
        return msg(make_hand(wrist=(0, -0.05, z)))
    out = hands(frames, 1.2)
    assert out == ["good"], out


@check("drifting a hand slowly toward it is not a high five")
def _(tmp):
    out = hands(lambda t: msg(make_hand(wrist=(0, -0.05, 0.55 - 0.1 * t))), 3.0)
    assert "good" not in out, out


@check("reaching out quickly to pet it is petting, not a high five")
def _(tmp):
    def frames(t):
        z = max(0.10, 0.5 - 1.2 * t)
        return msg(make_hand(wrist=(0, 0.06, z), up=(0, 0, -1), normal=(0, -1, 0)))
    out = hands(frames, 1.5)
    assert out == ["pet"], out


# ---------------------------------------------------------------------------------------------
# The brain

@check("petting while awake: it leans in with a purr")
def _(tmp):
    b = droid(tmp)
    tick(b, 1)
    assert b.handle(Event("pet", source="hands")) == "pet.json" and "content" in b.sounds


@check("asleep: a thumbs up makes it stir, a second one soon after wakes it")
def _(tmp):
    b = droid(tmp)
    b.handle(Event("sleep", source="voice")); tick(b, 1)
    n = len(b.sounds)
    assert b.handle(Event("good", source="hands")) == "stir" and b.mode == "sleep"
    assert b.sounds[n:] == ["sleepy"], b.sounds[n:]
    tick(b, 2)
    assert b.handle(Event("good", source="hands")) == "wake_from_sleep.json" and b.mode == "awake"


@check("asleep: two tries far apart each just stir it (it still sleeps through one-offs)")
def _(tmp):
    b = droid(tmp)
    b.handle(Event("sleep", source="voice")); tick(b, 1)
    b.handle(Event("good", source="hands")); tick(b, STIR_WINDOW + 1)
    assert b.handle(Event("good", source="hands")) == "stir" and b.mode == "sleep"


@check("asleep: voices in the room and leaning in don't stir it")
def _(tmp):
    b = droid(tmp)
    b.handle(Event("sleep", source="voice")); tick(b, 1)
    n = len(b.sounds)
    for e in ("unknown", "listen", "hearing", "close"):
        b.handle(Event(e, source="voice", data={"said": "so anyway"}))
    assert b.mode == "sleep" and b.sounds[n:] == [], b.sounds[n:]


@check("asleep: petting wakes it straight away")
def _(tmp):
    b = droid(tmp)
    b.handle(Event("sleep", source="voice")); tick(b, 1)
    assert b.handle(Event("pet", source="hands")) == "wake_from_sleep.json" and b.mode == "awake"


@check("sulking: petting melts it, like a heart")
def _(tmp):
    b = droid(tmp)
    b.handle(Event("offended", source="hands")); tick(b, 0.5)
    assert b.mode == "sulk"
    assert b.handle(Event("pet", source="hands")) == "pet_during_sulk.json" and b.mode == "awake"


@check("sorry and wake up get a small answer even when it isn't sulking or asleep")
def _(tmp):
    b = droid(tmp)
    tick(b, 1)
    assert b.handle(Event("sorry", source="voice")) == "sorry.json"
    tick(b, 2)
    assert b.handle(Event("wake", source="voice")) == "wake.json"


@check("the questions strangers ask first get it to show off, not a huh")
def _(tmp):
    for said in ("what's your name", "who are you", "what can you do", "do a trick", "show me what you can do"):
        assert match(said, loose=True)[1] == "intro", said
    assert match("show me a memory", loose=True)[1] == "show_memory"
    b = droid(tmp)
    tick(b, 1)
    assert b.handle(Event("intro", source="voice")) == "intro.json"


@check("leaning in close: one bashful tilt, not another until you sit back and the cooldown passes")
def _(tmp):
    b = droid(tmp)
    tick(b, 2)
    n = len(b.sounds)
    tick(b, 1, head=(0.0, 0.05, 0.25))
    assert b.sounds[n:].count("curious") == 1, b.sounds[n:]
    tick(b, 2, head=(0.0, 0.05, 0.25))
    assert b.sounds[n:].count("curious") == 1                        # staying close doesn't repeat it
    tick(b, 1); tick(b, 1, head=(0.0, 0.05, 0.25))
    assert b.sounds[n:].count("curious") == 1                        # sat back and leaned in again too soon
    tick(b, CLOSE_COOLDOWN); tick(b, 1, head=(0.0, 0.05, 0.25))
    assert b.sounds[n:].count("curious") == 2


@check("leaning in close never becomes a routine")
def _(tmp):
    b = droid(tmp)
    for _ in range(3):
        b.handle(Event("close", source="presence"))
    mom = next(w for w in b.wear if w.name == "moments")
    assert "close" not in mom._page(b.cartridge.active.id)["seen"]


@check("learning: leaning in to give a thumbs up doesn't cancel the reward, and a pet counts as warm")
def _(tmp):
    b = droid(tmp, learn=True)
    tick(b, 1)
    b.handle(Event("wave", source="hands")); tick(b, 1)
    b.handle(Event("close", source="presence")); tick(b, 0.5)
    b.handle(Event("good", source="hands"))
    assert [l for l in b.decisions.lines if "reward" in l][-1]["reward"] == 1
    tick(b, 10)
    b.handle(Event("wave", source="hands")); tick(b, 1)
    b.handle(Event("pet", source="hands"))
    rewards = [l for l in b.decisions.lines if "reward" in l]
    assert len(rewards) == 2 and rewards[-1]["reward"] == 1 and rewards[-1]["cue"] == "pet", rewards


@check("the overlay hint: only when someone is in front of it and stuck, gone once it understands them")
def _(tmp):
    b = droid(tmp)
    tick(b, HINT_AFTER - 2)
    assert b.hint() == ""
    tick(b, 3)
    assert "pet" in b.hint() and b.wear_state()["hint"] == b.hint()
    b.handle(Event("wave", source="hands")); tick(b, 0.5)
    assert b.hint() == ""
    tick(b, HINT_AFTER + 1, head=None)
    assert b.hint() == ""                                            # nobody there: no hint


@check("the overlay hint: asleep or sulking, it says the way out after a few seconds")
def _(tmp):
    b = droid(tmp)
    tick(b, 1)
    b.handle(Event("sleep", source="voice")); tick(b, 6)
    assert "wake" in b.hint(), b.hint()
    b.handle(Event("wave", source="hands")); tick(b, 1)
    b.handle(Event("offended", source="hands")); tick(b, 0.5)
    assert b.hint() == ""                                            # too soon
    tick(b, 5.5)
    assert b.mode == "awake" or "sorry" in b.hint()                  # it may already have forgiven on its own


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

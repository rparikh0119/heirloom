"""The echo: turning what you said into a chirp that asks about it.

Run:  python tests/test_echo.py

What is being checked is that the tune survives the trip. Pitch contour, syllable count and
rhythm come out the other side recognisable, the last note rises because it is a question,
and none of it is your actual voice.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.sound import chirps, echo, genome  # noqa: E402

CHECKS = []
SR = 16000


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def utterance(syllables, gap=0.09, sr=SR):
    """Fake speech: voiced syllables of (start_hz, end_hz, seconds), silence between."""
    parts = []
    for hz0, hz1, dur in syllables:
        n = int(sr * dur)
        f = np.geomspace(hz0, hz1, n)
        phase = 2 * np.pi * np.cumsum(f) / sr
        voice = np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase)
        parts += [0.5 * voice, np.zeros(int(sr * gap))]
    return np.concatenate(parts).astype(np.float32)


FLAT = [(140, 140, .18), (145, 142, .16), (140, 138, .20)]
RISE = [(130, 135, .18), (140, 150, .16), (150, 215, .26)]
FALL = [(150, 148, .18), (145, 140, .16), (140, 100, .24)]


@check("a question keeps its rise")
def _():
    g = echo.to_genome(utterance(RISE), SR)
    assert g[-1]["f1"] > g[-1]["f0"] * 1.3, g[-1]


@check("a statement is bent into a question, because that is what it is for")
def _():
    g = echo.to_genome(utterance(FALL), SR)
    assert g[-1]["f1"] >= g[-1]["f0"] * echo.QUESTION, g[-1]


@check("asking=False leaves the sentence as it was said")
def _():
    g = echo.to_genome(utterance(FALL), SR, asking=False)
    assert g[-1]["f1"] < g[-1]["f0"], g[-1]


@check("one note per syllable")
def _():
    for n in (1, 2, 3, 5):
        g = echo.to_genome(utterance([(140, 150, .16)] * n), SR)
        assert len(g) == n, (n, len(g))


@check("a long sentence is cut to a chirp, and it keeps the end")
def _():
    # eight syllables, the last clearly higher but within an octave, which is how
    # voices actually move: a full octave jump would be folded back by _unoctave
    sylls = [(120, 125, .14)] * 7 + [(178, 186, .18)]
    g = echo.to_genome(utterance(sylls), SR)
    assert len(g) == echo.MAX_NOTES, len(g)
    assert g[-1]["f0"] > g[0]["f0"] * 1.25, "the tail was dropped instead of the head"


@check("pitch goes up by the lift, and the intervals are unchanged")
def _():
    g = echo.to_genome(utterance(RISE), SR, asking=False)
    assert 450 < g[0]["f0"] < 620, g[0]["f0"]           # ~130 Hz * 4
    spoken = 150 / 130
    heard = g[2]["f0"] / g[0]["f0"]
    assert abs(heard - spoken) < 0.12, (heard, spoken)


@check("rhythm survives: a long syllable stays the long one")
def _():
    g = echo.to_genome(utterance([(140, 145, .12), (140, 145, .34), (140, 145, .12)]), SR,
                       asking=False)
    assert g[1]["dur"] > g[0]["dur"] * 1.8, [n["dur"] for n in g]


@check("an octave slip is folded back instead of lurching")
def _():
    pitch = np.array([150.0, 152.0, 300.0, 148.0, 75.0, 151.0])   # one double, one half
    fixed = echo._unoctave(pitch)
    assert fixed.max() < 200 and fixed[fixed > 0].min() > 100, fixed


@check("silence, noise and a clip too short all come back as nothing to say")
def _():
    assert echo.to_genome(np.zeros(SR, dtype=np.float32), SR) is None
    assert echo.to_genome(np.zeros(10, dtype=np.float32), SR) is None
    rng = np.random.default_rng(0)
    assert echo.to_genome(rng.normal(0, .01, SR).astype(np.float32), SR) is None


@check("the echo stays inside what the speaker can play, and never shouts")
def _():
    for case in (FLAT, RISE, FALL, [(90, 95, .5)], [(310, 330, .08)] * 6):
        g = echo.to_genome(utterance(case), SR)
        if g is None:
            continue
        for n in g:
            assert genome.LOWEST <= n["f0"] <= genome.HIGHEST, n
            assert genome.LOWEST <= n["f1"] <= genome.HIGHEST, n
            assert n["amp"] <= 0.45, n


@check("it is a chirp like any other: playable by name, and short")
def _():
    name = echo.ask_about(utterance(RISE), SR, key="echo_test")
    assert name == "echo_test"
    audio = chirps.render(name, variation=0.0)
    assert len(audio) > 0 and np.abs(audio).max() > 0.05
    assert len(audio) / chirps.SR < 2.0, "an echo longer than two seconds is a speech"


@check("nothing of the voice itself comes through: it is a tune, not a recording")
def _():
    said = utterance(RISE)
    g = echo.to_genome(said, SR)
    assert all(set(n) >= {"f0", "f1", "dur", "gap"} for n in g)
    assert len(g) < 10, "a genome is notes, not samples"
    # what leaves is a few dozen numbers describing a tune. What came in was
    # tens of thousands of samples carrying a person's voice.
    numbers = sum(len(n) for n in g)
    assert numbers < 100 and len(said) > 10000, (numbers, len(said))


@check("a different sentence makes a different chirp")
def _():
    a = echo.to_genome(utterance(RISE), SR)
    b = echo.to_genome(utterance([(140, 145, .3)]), SR)
    assert genome.distance(a, b) >= genome.MIN_DIST, genome.distance(a, b)


def word(humps, f0=140.0, hump_s=0.16, sr=SR):
    """One continuous word whose loudness dips between syllables, with no silence inside it.

    Nov 17. "yesterday" is three syllables and no pauses. The old splitter only cut on silence,
    so a whole word came back as one long chirp. Riya noticed before the code did.
    """
    n = int(sr * hump_s * humps)
    t = np.arange(n) / sr
    f = f0 * (1 + 0.12 * np.sin(2 * np.pi * t / (hump_s * humps)))
    ph = 2 * np.pi * np.cumsum(f) / sr
    x = np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)
    env = 0.5 - 0.5 * np.cos(2 * np.pi * humps * t / (hump_s * humps))
    return (x * (0.15 + 0.85 * env)).astype(np.float32)


@check("syllables inside one word each get their own chirp")
def _():
    for humps in (1, 2, 3, 4):
        g = echo.to_genome(word(humps), SR)
        assert g is not None and len(g) == humps, (humps, None if g is None else len(g))


@check("a pause between words does not merge their syllables")
def _():
    a, b = word(2), word(2, f0=170.0)
    quiet = np.zeros(int(SR * 0.12), dtype=np.float32)
    g = echo.to_genome(np.concatenate([a, quiet, b]), SR)
    assert g is not None and len(g) == 4, None if g is None else len(g)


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

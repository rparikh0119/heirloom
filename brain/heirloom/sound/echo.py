"""The echo: answering in the shape of what you said, in its own voice.

The gap this fills. Patina knows about fifteen things to say and no way to ask a question,
so every playtest session died the same way: hi, hello, a gesture, a pause, "now what?".
A thing that only ever answers is a vending machine. A thing that can ask you something is
holding up its end.

What it does NOT do is play your voice back. That is a tape recorder, and Patina already has
one for the memories you ask it to keep (D33, journal.save_voice). This keeps only the tune:
the pitch contour and rhythm of your sentence, re-synthesized as chirps, so you hear your own
cadence coming back in a voice that is plainly not yours. Sony patented the same trick for
AIBO (US 7,203,642) for the same reason, which is that prosody carries the question and the
phonemes carry the impersonation.

    you            "alright, show me yesterday"
    Patina         ...the tune of "show me yesterday", two octaves up, ending on a rise
    you            "show me a memory"
    Patina         does it, and binds the two

The repair is the teaching signal. You never decide to train it, you just repeat yourself
the way you would with anyone who did not catch you.

The output is a genome (sound/genome.py), the same format a bred family chirp uses, so an
echo can be played by name, kept in the cartridge, and passed down like any other sound.
"""
from __future__ import annotations

import numpy as np

from . import genome as G

WINDOW = 0.030          # seconds per analysis frame
HOP = 0.010
LOW_HZ, HIGH_HZ = 70.0, 350.0    # human speaking range: below this is rumble, above is noise
PERIODIC = 0.30         # how strong the autocorrelation peak must be to call a frame voiced
QUIET = 0.15            # a frame under this share of the loudest frame is silence
SPLIT = 0.060           # seconds of silence that ends a word
SHORTEST = 0.045        # drop anything briefer: a click, not a syllable
DIP = 0.70              # a loudness valley this far under the quieter neighbouring peak ends a syllable
NUCLEUS = 0.070         # seconds: two loudness peaks closer than this are one syllable, not two
LIFT = 4.0              # octaves up. Keeps the intervals exactly, puts it in the droid's range
MAX_NOTES = 10          # Nov 18: 6 -> 10. Six notes lost the shape of your sentence and sounded like any chirp.
                        # Ten keeps the rhythm of a short sentence, so you can tell it is YOUR sentence coming back
QUESTION = 1.35         # the last note rises by at least this much


def _f0(frame: np.ndarray, sr: int) -> float:
    """Pitch of one frame by autocorrelation, or 0.0 if it is not voiced."""
    frame = frame - frame.mean()
    corr = np.correlate(frame, frame, mode="full")[len(frame) - 1:]
    if corr[0] <= 0:
        return 0.0
    lo, hi = int(sr / HIGH_HZ), int(sr / LOW_HZ)
    if hi >= len(corr) or lo >= hi:
        return 0.0
    seg = corr[lo:hi]
    peak = int(np.argmax(seg)) + lo
    if corr[peak] < PERIODIC * corr[0]:
        return 0.0                      # noise or a consonant, not a vowel
    return sr / peak


def _unoctave(pitch: np.ndarray) -> np.ndarray:
    """Autocorrelation sometimes locks onto half or double the real pitch, which puts one
    syllable an octave off and makes the echo lurch. Nobody's voice jumps an octave inside a
    sentence, so anything that far from the utterance's own median gets folded back."""
    voiced = pitch[pitch > 0]
    if len(voiced) < 3:
        return pitch
    mid = float(np.median(voiced))
    out = pitch.copy()
    for i, hz in enumerate(out):
        if hz <= 0:
            continue
        while hz > 1.6 * mid:
            hz /= 2
        while hz < mid / 1.6:
            hz *= 2
        out[i] = hz
    return out


def track(samples: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Pitch and loudness over time, one value per hop."""
    x = np.asarray(samples, dtype=np.float32).ravel()
    n, step = int(WINDOW * sr), int(HOP * sr)
    if len(x) < n:
        return np.zeros(0), np.zeros(0)
    starts = range(0, len(x) - n + 1, step)
    pitch = np.array([_f0(x[i:i + n], sr) for i in starts])
    power = np.array([float(np.sqrt(np.mean(x[i:i + n] ** 2))) for i in starts])
    return _unoctave(pitch), power


def _smooth(x: np.ndarray, k: int = 3) -> np.ndarray:
    return x if len(x) < k else np.convolve(x, np.ones(k) / k, mode="same")


def _nuclei(power: np.ndarray, a: int, b: int) -> list[tuple[int, int]]:
    """Cut one continuous voiced run into syllables.

    Nov 17. Splitting on silence alone gave one note per word, so "yes-ter-day" came back as a
    single long chirp instead of three quick ones. There is no silence inside a word: syllables
    are separated by a dip in loudness between two vowel peaks, so that is what this looks for.
    """
    env = _smooth(power[a:b])
    if len(env) < 3:
        return [(a, b)]
    peaks = [i for i in range(1, len(env) - 1) if env[i] >= env[i - 1] and env[i] > env[i + 1]]
    if len(peaks) < 2:
        return [(a, b)]
    keep = [peaks[0]]                       # two peaks inside one vowel are still one syllable
    for p in peaks[1:]:
        if (p - keep[-1]) * HOP < NUCLEUS:
            if env[p] > env[keep[-1]]:
                keep[-1] = p
        else:
            keep.append(p)
    cuts = []
    for p, q in zip(keep, keep[1:]):
        v = p + int(np.argmin(env[p:q + 1]))
        if env[v] < DIP * min(env[p], env[q]):
            cuts.append(v)
    edges = [a] + [a + c for c in cuts] + [b]
    return list(zip(edges, edges[1:]))


def syllables(pitch: np.ndarray, power: np.ndarray) -> list[dict]:
    """Group voiced frames into syllable-ish runs, with the silence after each."""
    if not len(pitch):
        return []
    loud = power > QUIET * power.max() if power.max() > 0 else np.zeros(len(power), bool)
    voiced = (pitch > 0) & loud
    runs, start = [], None
    for i, v in enumerate(voiced):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i))
            start = None
    if start is not None:
        runs.append((start, len(voiced)))

    merged: list[list[int]] = []
    for a, b in runs:
        if merged and (a - merged[-1][1]) * HOP < SPLIT:
            merged[-1][1] = b               # a gap this short is inside a word, not between them
        else:
            merged.append([a, b])

    pieces: list[tuple[int, int]] = []       # each word, then each syllable inside it
    for a, b in merged:
        pieces += _nuclei(power, a, b)

    out = []
    for k, (a, b) in enumerate(pieces):
        dur = (b - a) * HOP
        if dur < SHORTEST:
            continue
        hz = pitch[a:b][pitch[a:b] > 0]
        if not len(hz):
            continue
        head = float(np.median(hz[:max(1, len(hz) // 3)]))
        tail = float(np.median(hz[-max(1, len(hz) // 3):]))
        gap = (pieces[k + 1][0] - b) * HOP if k + 1 < len(pieces) else 0.0
        out.append({"f0": head, "f1": tail, "dur": dur, "gap": min(gap, 0.12),
                    "loud": float(power[a:b].mean())})
    return out


def to_genome(samples: np.ndarray, sr: int, lift: float = LIFT, max_notes: int = MAX_NOTES,
              asking: bool = True) -> list[dict] | None:
    """The tune of an utterance, as a playable chirp genome. None if there was nothing voiced in it."""
    sylls = syllables(*track(samples, sr))
    if not sylls:
        return None
    sylls = sylls[-max_notes:]              # the tail of a sentence is where the intonation lives
    sylls[-1]["gap"] = 0.0
    peak = max(s["loud"] for s in sylls) or 1.0
    g = [{"f0": s["f0"] * lift, "f1": s["f1"] * lift, "dur": s["dur"], "gap": s["gap"],
          "shape": "sine", "wobble": 0.03, "wobble_hz": 6.0,
          "amp": 0.26 + 0.14 * (s["loud"] / peak)} for s in sylls]
    if asking:                              # end on a rise, whatever your sentence did
        last = g[-1]
        last["f1"] = max(last["f1"], last["f0"] * QUESTION)
        last["dur"] = max(last["dur"], 0.12)
    return G._clamp(g)


def ask_about(samples: np.ndarray, sr: int, key: str = "echo", **kw) -> str | None:
    """Make the echo playable by name. Returns the name, or None if there was nothing to echo."""
    g = to_genome(samples, sr, **kw)
    if g is None:
        return None
    G.register(key, g)
    return key

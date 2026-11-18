"""What a note is made of: a mechanism instead of an oscillator.

Burtt built WALL-E's voice out of a hand-cranked 1950 generator, a car self-starter and cars being
wrecked at a demolition derby. R2 is his own voice through a synthesizer. Neither of them is a tone.
What people hear in both is a thing with parts, and parts are what a sine wave has none of.

This is not a sampler. A recording cannot be bred, and chirps here are data: genome.py captures a
chirp as pitch-glide notes, mutates them into family variants and drifts them with wear. So the
change is one layer underneath that, at the note itself, and everything above it carries on
unchanged. Every core chirp, every bred family chirp and every echo turns mechanical at once, and
dialect drift keeps working because the notes are still notes.

Five things separate a small motor from a tone, and all five are physics rather than taste:

    partials        gear mesh rings at multiples of the turning rate, and not at exact ones
    flutter         commutator and gear teeth ripple the amplitude at a fraction of the pitch
    bearing noise   band-limited hiss that tracks the pitch, from brushes and air
    a body          fixed housing resonances that do NOT move when the pitch does
    a transient     contacts close and gears engage. Mechanisms start with a click, not a fade

The body resonances are the important one and the easiest to get wrong. Formants that slide with
pitch read as a voice or a synth. Formants that stay put while the pitch moves read as a small
object with a shell, which is what Patina is.
"""
from __future__ import annotations

import numpy as np

# Housing resonances, in Hz. Fixed: they belong to the shell, not to the note.
BODY = ((1150.0, 7.0, 0.55), (2680.0, 11.0, 0.3), (640.0, 6.0, 0.22))   # (hz, q, gain)
PARTIALS = ((1.0, 1.0), (2.0, 0.42), (3.02, 0.26), (4.97, 0.14), (6.03, 0.07))  # (ratio, gain)
FLUTTER = 14.0          # pitch divided by this is the ripple rate: gear teeth per turn
FLUTTER_DEPTH = 0.22
HISS = 0.14             # bearing and brush noise, relative to the tone
WANDER = 0.0035         # mechanisms do not hold a pitch perfectly
CLICK = 0.009           # seconds of contact noise at the start


def _resonate(x: np.ndarray, sr: int) -> np.ndarray:
    """Push it through the housing. Fixed peaks, done in the frequency domain so it stays cheap."""
    n = len(x)
    spec = np.fft.rfft(x)
    hz = np.fft.rfftfreq(n, 1 / sr)
    shape = np.full(len(hz), 0.55)
    for centre, q, gain in BODY:
        width = centre / q
        shape += gain / (1.0 + ((hz - centre) / width) ** 2)
    return np.fft.irfft(spec * shape, n)


def _seed(f0: float, f1: float, dur: float, wobble: float, amp: float) -> int:
    """A note's own noise is decided by the note.

    The wander, the bearing hiss and the contact click are all random, and left to chance they
    would make the same chirp come out different every play. That is the wrong place for liveness:
    chirps.render already varies pitch and speed per play, which is the variation that was designed
    in. So the same note always renders identically, and a chirp captured as a genome and replayed
    gives back exactly the sound it was read from (test_wear_dialect).
    """
    key = (round(f0, 3), round(f1, 3), round(dur, 5), round(wobble, 4), round(amp, 4))
    return abs(hash(key)) % (2 ** 32)


def note(f0: float, f1: float, dur: float, sr: int, wobble: float = 0.0, wobble_hz: float = 0.0,
         amp: float = 0.5, buzz: bool = False, rng: np.random.Generator | None = None) -> np.ndarray:
    """One note, gliding f0 to f1, built as a small machine doing something for `dur` seconds."""
    rng = rng or np.random.default_rng(_seed(f0, f1, dur, wobble, amp))
    n = max(2, int(sr * dur))
    t = np.arange(n) / sr
    freq = np.geomspace(max(f0, 1.0), max(f1, 1.0), n)
    if wobble:
        freq = freq * (1 + wobble * np.sin(2 * np.pi * wobble_hz * t))

    # It does not hold the pitch perfectly. A slow random walk, not vibrato.
    walk = np.cumsum(rng.normal(0.0, 1.0, n))
    walk = walk / (np.abs(walk).max() + 1e-9)
    freq = freq * (1.0 + WANDER * walk)

    phase = 2 * np.pi * np.cumsum(freq) / sr
    out = np.zeros(n)
    for ratio, gain in PARTIALS:
        out += gain * np.sin(ratio * phase + ratio * 0.7)
    out /= sum(g for _, g in PARTIALS)
    if buzz:                                   # the old "square": contacts chattering
        out = 0.65 * np.tanh(3.5 * out) + 0.35 * out

    # Gear teeth and commutator: the amplitude ripples at a fraction of the turning rate.
    ripple = 1.0 + FLUTTER_DEPTH * np.sin(2 * np.pi * np.cumsum(freq / FLUTTER) / sr)
    out = out * ripple

    # Bearings, brushes, air. Band-limited around the pitch so it moves with the note.
    hiss = rng.normal(0.0, 1.0, n)
    spec = np.fft.rfft(hiss)
    hz = np.fft.rfftfreq(n, 1 / sr)
    mid = float(np.median(freq))
    spec *= np.exp(-0.5 * ((hz - mid * 2.0) / (mid * 1.6 + 1e-9)) ** 2)
    out = out + HISS * np.fft.irfft(spec, n) / (np.std(np.fft.irfft(spec, n)) + 1e-9)

    out = _resonate(out, sr)

    # Contacts closing. A mechanism starts, it does not fade in.
    k = min(n, max(2, int(CLICK * sr)))
    out[:k] += 0.5 * rng.normal(0.0, 1.0, k) * np.linspace(1.0, 0.0, k) ** 2

    env = np.ones(n)
    a, r = min(n, max(2, int(0.0015 * sr))), min(n, int(0.02 * sr))
    env[:a] = np.linspace(0.0, 1.0, a)
    if r:
        env[n - r:] = np.linspace(1.0, 0.0, r)
    out = out * env

    peak = np.abs(out).max()
    return amp * out / peak if peak > 1e-9 else out

"""Patina's heartbeat (Nov 5).

A slow glow behind the iris that never stops. Its rhythm shows how Patina feels inside before it moves at all:
calm and slow when content, quicker when something happens or you come back, slow and dim asleep, faint and
uneven after it has gone without care for a long time.

Three levels drive it:
  excitement  jumps when something happens (a wave, praise, you sitting down) and settles over ~8 s
  company     builds while nobody is there (full after ~30 min), so coming back after a long time means more
  comfort     rises with care (petting, hearts, praise), falls slowly when it's alone or told off

Every droid has its own resting heartbeat, set by its droid id, so it stays the same when the cartridge is passed
down. The levels live for the session for now. Keeping comfort on the cartridge across days comes next.
The beat only shapes the light channel. A body draws that as a glow (Unity: PulseGlow.cs, the real droid: the LED
ring behind the iris).
"""
from __future__ import annotations

import hashlib
import math
import random

RESTING = (48.0, 60.0)       # beats per minute, each droid somewhere in here
EXCITE_SETTLE = 8.0          # seconds for excitement to settle to about a third
LONELY_FULL = 1800.0         # seconds alone before coming back means the most
COMFORT_FADE = 7200.0        # seconds alone to lose a full unit of comfort
COMFORT_FLOOR = 0.2          # it never goes completely cold
SPEED_UP = 0.8               # full excitement: 80% faster than resting

LIFT = {"wave": 0.5, "good": 0.4, "heart": 0.6, "pet": 0.35, "intro": 0.5, "close": 0.3, "curious": 0.3,
        "offended": 0.7, "scold": 0.4, "take_photo": 0.3, "record": 0.3, "wake": 0.3, "notice": 0.25}
CARE = {"pet": 0.12, "heart": 0.08, "good": 0.05}
HURT = {"offended": 0.08, "scold": 0.04}
MODE_SPEED = {"sleep": 0.6, "sulk": 1.15, "quiet": 0.85}


def _bump(x: float, at: float, width: float) -> float:
    return math.exp(-((x - at) / width) ** 2)


class Pulse:
    def __init__(self, seed: str = "patina") -> None:
        h = int(hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8], 16)
        lo, hi = RESTING
        self.resting = round(lo + (h % 1000) / 999 * (hi - lo), 1)
        self._rng = random.Random(h)
        self.excitement = 0.0
        self.company = 0.0
        self.comfort = 0.6
        self.phase = 0.0
        self._next = 1.0          # length of the current beat (1 = regular; uneven when comfort is low)
        self.beats = 0

    # ---------- what happens to it ----------
    def on_event(self, name: str) -> None:
        self.excitement = min(1.0, self.excitement + LIFT.get(name, 0.15))
        self.comfort = min(1.0, self.comfort + CARE.get(name, 0.0))
        self.comfort = max(COMFORT_FLOOR, self.comfort - HURT.get(name, 0.0))

    def on_arrive(self) -> None:
        """Someone sat down in front of it. The longer it was alone, the bigger the lift."""
        self.excitement = min(1.0, self.excitement + 0.25 + 0.75 * self.company)
        self.company = 0.0

    # ---------- time ----------
    def step(self, dt: float, mode: str, present: bool) -> None:
        self.excitement *= math.exp(-dt / EXCITE_SETTLE)
        if present:
            self.company = max(0.0, self.company - dt / 60.0)
        else:
            self.company = min(1.0, self.company + dt / LONELY_FULL)
            self.comfort = max(COMFORT_FLOOR, self.comfort - dt / COMFORT_FADE)
        self.phase += dt * self.bpm(mode) / 60.0
        while self.phase >= self._next:
            self.phase -= self._next
            self.beats += 1
            uneven = 0.3 * max(0.0, 0.5 - self.comfort) * 2        # 0 when comfort >= 0.5, up to ±0.3 at the floor
            self._next = 1.0 + self._rng.uniform(-uneven, uneven)

    # ---------- what it looks like ----------
    def bpm(self, mode: str = "awake") -> float:
        return self.resting * (1 + SPEED_UP * self.excitement) * MODE_SPEED.get(mode, 1.0)

    def depth(self, mode: str = "awake") -> float:
        """How strongly the glow swells on each beat. Deeper when it's cared for."""
        d = 0.15 + 0.35 * self.comfort
        return d * (0.6 if mode == "sleep" else 1.0)

    def beat(self) -> float:
        """0..1 over one beat: a 'lub' and a softer 'dub', then rest."""
        x = self.phase / max(self._next, 1e-6)
        return min(1.0, _bump(x, 0.08, 0.06) + 0.6 * _bump(x, 0.26, 0.06))

    def factor(self, mode: str = "awake") -> float:
        """Multiply the light channel by this: dips between beats, full on the beat."""
        d = self.depth(mode)
        return 1.0 - d + d * self.beat()

    def state(self, mode: str = "awake") -> dict:
        return {"bpm": round(self.bpm(mode)), "resting": self.resting, "comfort": round(self.comfort, 2),
                "excitement": round(self.excitement, 2), "company": round(self.company, 2)}

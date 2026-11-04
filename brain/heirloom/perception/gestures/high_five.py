import numpy as np

from .base import Gesture

REACH = 0.30       # metres. The palm has to end up this close to its head
SPEED = 0.8        # m/s toward the robot. A deliberate push, not drifting closer
LOOK_BACK = 0.25   # seconds of motion to measure that speed over


class HighFive(Gesture):
    """Open hand, fingers up, palm facing it, pushed quickly toward its head: a high five.
    Counts as praise. A reach to pet it doesn't match: that palm faces down, fingers forward (Nov 4)."""
    name = "high_five"
    event = "good"
    kind = "motion"
    priority = 20

    def check(self, hand, memory, ctx):
        d = float(np.linalg.norm(hand.palm))
        if not (hand.open and hand.toward_robot > 0.7 and hand.middle_dir[1] > 0.5 and d < REACH):
            return False
        recent = memory.recent(LOOK_BACK)
        if len(recent) < 4:
            return False
        closing = (float(np.linalg.norm(recent[0].palm)) - d) / LOOK_BACK
        return closing > SPEED

import numpy as np

from .base import Gesture

TOUCH = 0.12   # metres from the centre of the robot's head. Reachy Mini's head is roughly 0.1 m across, so a
               # hand this close is on it. A design guess, tune in the headset (Nov 4)
NEAR = 0.18    # closer than this, a hand is petting or reaching, so waves, beckons and poses don't count (Nov 4)


def nearest(hand) -> float:
    """How close the closest part of the hand (palm, fingertips) is to the robot's head, in metres."""
    pts = (hand.palm, hand.thumb_tip, hand.index_tip, hand.middle_tip, hand.joints[20], hand.joints[25])
    return min(float(np.linalg.norm(p)) for p in pts)


class Pet(Gesture):
    """A hand resting on or stroking its head. The first thing most people try with a small creature.

    Added Nov 4 after the dead-end audit: reaching out to touch it did nothing in any state.
    """
    name = "pet"
    event = "pet"
    hold = 0.35
    priority = 30      # beats waves and poses, so stroking its head never reads as a wave

    def check(self, hand, memory, ctx):
        return nearest(hand) < TOUCH

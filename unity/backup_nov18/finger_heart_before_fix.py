import numpy as np

from .base import Gesture

CROSS = 0.045   # metres: thumb tip and index tip this close count as crossed


class FingerHeart(Gesture):
    """One hand: thumb crossed over a bent index finger, the other fingers closed.

    Nov 17. Riya watched people try to show Patina a heart and found they do one of two things:
    the two-hand heart, or this one. Both mean the same thing, so both send "heart" and share
    reactions/heart.json. No second reaction file, because this is not a second feeling.

    Told apart from its neighbours by the whole hand rather than the tips alone: a fist has the
    index curled too, a thumbs up points the thumb away from the index, and a pinch leaves the
    last three fingers out. Here the last three are closed, the thumb is at the index tip, and
    the index is bent without being balled up.
    """
    name = "finger_heart"
    event = "heart"
    priority = 12      # above the plain poses, below anything needing two hands

    def check(self, hand, memory, ctx):
        if not all(hand.curl(f) for f in ("middle", "ring", "little")):
            return False
        if np.linalg.norm(hand.thumb_tip - hand.index_tip) >= CROSS:
            return False
        # Bent, not balled up: a closed fist with the thumb across it is not a heart.
        return not hand.curl("index")

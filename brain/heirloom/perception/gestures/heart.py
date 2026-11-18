import numpy as np

from .base import Gesture

TOUCH = 0.035   # metres: index tips (and thumb tips) closer than this count as touching
LIFT = 0.03     # index tips have to sit at least this far above the thumb tips
APART = 0.08    # wrists at least this far apart: one fist is not a heart


def own_fingers(a, b) -> bool:
    """Are a's curled fingers resting against a's own palm, rather than threaded through b's?"""
    return np.linalg.norm(a.middle_tip - a.palm) < np.linalg.norm(a.middle_tip - b.palm)


class Heart(Gesture):
    """Both hands: index tips touching on top, thumb tips touching below, fingers tucked in.

    Nov 15. The first version asked only that the tips meet and the wrists be apart, and hands
    folded in your lap pass all of that: fingertips together, thumbs together, wrists a hand's
    width apart. Three of the five playtest cartridges had learned junk pointing at heart, and
    at priority 20 this gesture suppresses every one-hand gesture while it is held, so a tester
    sitting with their hands folded was running a droid that read them as adoring and ignored
    everything else they did.

    Nov 17. That fix also asked for the palms to face the robot, and that was wrong. The test
    fixture held both palms flat at the robot, so it passed here and failed on a real person:
    making a heart turns the palms toward EACH OTHER, which drops that measure to about +0.14,
    and past vertical it goes negative. Riya's hearts stopped registering entirely.

    What separates the two without caring which way the hands point is where the curled fingers
    sit. A heart tucks each hand's fingers into its own palm. Folded hands lace them through the
    other hand, so each fingertip ends up nearer the opposite palm. Folded hands now fail that
    and the curl test both, and a heart passes at every palm angle from 0 to 180 degrees.
    """
    name = "heart"
    event = "heart"
    hands = 2
    priority = 20      # two-hand gestures first. While it's on, one-hand gestures are ignored

    def check_both(self, left, right, ctx):
        if not (np.linalg.norm(left.index_tip - right.index_tip) < TOUCH
                and np.linalg.norm(left.thumb_tip - right.thumb_tip) < TOUCH):
            return False
        if (left.index_tip[1] + right.index_tip[1]) / 2 <= (left.thumb_tip[1] + right.thumb_tip[1]) / 2 + LIFT:
            return False
        if np.linalg.norm(left.wrist - right.wrist) <= APART:
            return False
        # The other fingers are tucked in, not laced through the other hand.
        if not (left.curl("middle") and right.curl("middle")):
            return False
        return own_fingers(left, right) and own_fingers(right, left)

from .base import Mode

LOOK = {"head_pitch": -6.0, "head_yaw": 0.0, "head_roll": 0.0}


class Recounting(Mode):
    """Telling you what it knows about you: head level, still, iris wide, light up.

    Not the showing posture. Showing points down at the desk because a projector has to be aimed.
    This one is aimed at the person, because the subject of it is them. Duration is set by the
    brain from however much the cartridge actually had to say, which on a fresh droid is almost
    nothing (recount.py).
    """
    name = "recounting"
    duration = 12.0
    attentive = False
    blocks_by_default = True
    ease_in, ease_out = 3.0, 1.8

    def apply(self, ch: dict[str, float], blend: float) -> None:
        for k, v in LOOK.items():
            ch[k] = ch[k] * (1 - blend) + v * blend
        ch["iris"] += 0.12 * blend
        ch["light"] += 0.25 * blend

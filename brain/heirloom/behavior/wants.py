"""Wants: the things Patina does when nobody asked it to anything.

Nov 12, five playtests: every session died the same way, because every mode in this brain is
entered by an event. `step()` leans, glances and breathes, and that is all it can do on its own.
Glancing around is ambient motion. It is not wanting anything, and a thing that only ever answers
is a vending machine however charming its answers are.

The robots people actually keep all share this and none of them are compliant assistants. R2 wanders
off and finds Obi-Wan. WALL-E collects junk nobody asked him to collect. The Iron Giant refuses to be
a weapon. Baymax's one act of will is refusing to deactivate until you say you are satisfied. Their
wants are not our wants, and that is the whole of why they read as someone rather than something.

So Patina gets four, and they are small on purpose:

    ask again     a phrase it could not place is still open. It brings it back up
    show you      it has a photo and would like you to see this one
    be noticed    you are here and nothing has happened in a while
    to itself     it attends to something that is not you at all

Two rules hold the whole thing together.

SCARCITY. A droid that bids constantly is a needy appliance. Every want has a floor between bids,
only the most pressing one is ever acted on, and nothing happens at all unless things have been
quiet. The Iron Giant says a handful of words across a whole film and one of them makes people cry.

BACKING OFF. A bid you ignore makes that want quieter, not louder, and it compounds: each time it
goes unanswered that want waits 1.7 times as long again, so an hour of being ignored buys near
silence rather than a droid still tapping you on the shoulder at the same rate. Nagging is what a
notification does. The slowdown is per want AND across all of them at once, because four wants
taking turns at being ignored is still a droid that will not read the room. Any real interaction
resets everything, because being answered is what a want is for.

This module decides WHETHER and WHICH. It performs nothing and knows nothing about modes, sounds or
the journal: it reads a small picture of the world and returns a Bid, and the brain carries it out.
That keeps it testable without a robot, which is the only reason any of the timings below are trusted.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

FLOOR = 0.45            # a want has to be at least this pressing to be worth doing
QUIET_ENOUGH = 22.0     # seconds since anything it understood, before it considers acting at all
BETWEEN = 30.0          # seconds between bids of any kind. The hard floor on neediness
SHY = 1.7               # each ignored bid multiplies that want's own wait by this
HUSHED = 5              # a single want stops getting quieter here, or it would never come back at all
ROOM = 1.35             # the whole agenda slows too, however many different wants take turns
READ_ROOM = 12          # and that one runs much further: ignored all hour, it settles near 20 minutes apart


@dataclass(frozen=True)
class World:
    """What the brain can see, reduced to what a want needs to know."""
    quiet: float = 0.0          # seconds since the last thing it understood
    you_there: bool = False
    unsure: int = 0             # phrases it heard, couldn't place, and hasn't asked about
    photos: int = 0             # photos it could offer you
    anniversary: bool = False   # one of them is from a year ago today


@dataclass(frozen=True)
class Bid:
    """One thing Patina has decided to do unprompted."""
    want: str
    motion: str | None = None
    sound: str | None = None
    asks: bool = False          # re-ask a phrase it couldn't place
    shows: bool = False         # project a memory at you
    note: str = ""

    def __bool__(self) -> bool:
        return True


class Want:
    name = ""
    needs_you = True
    wait = 60.0             # its own floor between bids, on top of BETWEEN

    def __init__(self) -> None:
        self.last = -1e9
        self.ignored = 0

    def ready(self, now: float) -> bool:
        return now - self.last >= self.wait * (SHY ** min(self.ignored, HUSHED))

    def pressure(self, w: World) -> float:
        return 0.0

    def bid(self, w: World) -> Bid | None:
        return None


class AskAgain(Want):
    """It heard something it could not place and never found out what it meant.

    This is the only want with actual content behind it. The addressee rule files phrases it was
    unsure about rather than guessing at them, so this is a real open question Patina is holding,
    not a performance of curiosity. Bringing one back up unprompted is R2's agenda and Bumblebee's
    borrowed fragments landing on the same beat.
    """
    name = "ask again"
    wait = 75.0

    def pressure(self, w: World) -> float:
        if not (w.unsure and w.you_there):
            return 0.0
        return 0.9 * min(1.0, w.quiet / QUIET_ENOUGH)

    def bid(self, w: World) -> Bid:
        return Bid(self.name, motion="curious", asks=True,
                   note="brought up something it never worked out")


class ShowYou(Want):
    """WALL-E communicates by presenting things. It has a photo and would like you to see this one."""
    name = "show you"
    wait = 150.0

    def pressure(self, w: World) -> float:
        if not (w.photos and w.you_there):
            return 0.0
        return (0.95 if w.anniversary else 0.5) * min(1.0, w.quiet / QUIET_ENOUGH)

    def bid(self, w: World) -> Bid:
        return Bid(self.name, shows=True,
                   note="a year ago today" if w.anniversary else "wanted to show you one")


class BeNoticed(Want):
    """You are here and nothing has happened. The smallest bid, and the most common."""
    name = "be noticed"
    wait = 70.0

    def pressure(self, w: World) -> float:
        if not w.you_there:
            return 0.0
        return 0.6 * min(1.0, w.quiet / QUIET_ENOUGH)

    def bid(self, w: World) -> Bid:
        return Bid(self.name, motion="curious", sound="notice", note="looked up at you")


class ToItself(Want):
    """Something that is not you at all.

    The only want that does not need you there and the only one that cannot be satisfied, which is
    the point of it. It is what keeps Patina from reading as a thing that exists to be addressed.
    """
    name = "to itself"
    needs_you = False
    wait = 200.0

    def pressure(self, w: World) -> float:
        return 0.4 * min(1.0, w.quiet / (QUIET_ENOUGH * 1.5))

    def bid(self, w: World) -> Bid:
        return Bid(self.name, motion="stretch", note="attended to something that wasn't you")


class Wants:
    """Holds the four and decides, each tick, whether any of them has become worth doing."""

    def __init__(self, rng: random.Random | None = None, rate: float = 1.0) -> None:
        self.rng = rng or random.Random()
        self.rate = rate                 # 0 turns the agenda off. Above 1 makes it pushier
        self.all: list[Want] = [AskAgain(), ShowYou(), BeNoticed(), ToItself()]
        self.last_bid = -1e9
        self.ignored = 0                 # bids in a row that nobody answered, across every want
        self.open: Bid | None = None     # the bid it is waiting to see answered

    def answered(self) -> None:
        """Something happened. Every want relaxes, and whatever was open got its answer."""
        self.open = None
        self.ignored = 0
        for w in self.all:
            w.ignored = 0

    def step(self, now: float, w: World) -> Bid | None:
        wait = BETWEEN * (ROOM ** min(self.ignored, READ_ROOM)) / max(self.rate, 1e-6)
        if self.rate <= 0 or now - self.last_bid < wait:
            return None
        if w.quiet < QUIET_ENOUGH:
            return None

        best, score = None, FLOOR
        for want in self.all:
            if want.needs_you and not w.you_there:
                continue
            if not want.ready(now):
                continue
            p = want.pressure(w) * self.rate * self.rng.uniform(0.85, 1.15)
            if p > score:
                best, score = want, p
        if best is None:
            return None

        if self.open is not None:        # the last bid went unanswered, and that one was its
            self.ignored += 1
            for want in self.all:
                if want.name == self.open.want:
                    want.ignored += 1
                    break
        best.last = self.last_bid = now
        self.open = best.bid(w)
        return self.open

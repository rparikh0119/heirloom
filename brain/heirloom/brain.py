"""Heirloom's brain core. It doesn't know any specific reaction or mode by name.

Every tick:  events -> reactions (reactions/*.json) -> modes (heirloom/modes/) -> one pose.

    awake      the default: presence runs (idle, or attending to you)
    any mode   loaded from heirloom/modes/, started and ended by reactions

To add behaviour, add a reaction file or a mode file. This file shouldn't need to change.

With a cartridge, wear plug-ins (heirloom/wear/) learn from every event and shape the character.
Without one, it behaves exactly like the out-of-the-box droid.
"""
from __future__ import annotations

from datetime import datetime

from .behavior.expressions import EXPRESSIONS, ExpressionPlayer
from .behavior.presence import Presence, PresenceConfig
from .behavior.rolling import Roller
from .body.base import Pose
from .character import load_character
from .events import Event, as_event
from .journal import Journal, date_wanted, stamp_of
from .recount import how_long, what_it_knows
from .behavior.wants import Wants, World
from .perception.addressee import addressed, commands
from .sound import echo as echo_sound
from .learning import DecisionLog, RewardInterpreter
from .perception.intents import normalize
from .modes import load_modes
from .reactions import choose, load_reactions
from .sound import genome
from .sound.chirps import CHIRPS, to_wav_bytes
from .sound.tape import framed, tape
from .wear import load_wear

AWAKE = "awake"
HUH_COOLDOWN = 4.0         # seconds between "huh?"s (Nov 18: 8 -> 4, every try at talking gets an answer)
CAPTION_SHOW = 3.5         # Nov 18: seconds the overlay shows what she heard and what she made of it
BROWSE_HOLD = 25.0         # Nov 18: seconds each photo stays up while you flip through them
BROWSE_WORDS = ("flip", "through", "all ", "every", "pictures", "photos", "pics", "took")
HUH_MAX_WORDS = 14         # it only asks "huh?" about short things. Longer ones it understands or lets go (Nov 18: 8 -> 14)
REFLEXES = {"hearing"}     # the moment you start talking (whisper_voice), before it knows what you said

# Nov 4, from the dead-end audit: a new person shouldn't hit silence that reads as "broken".
STIR_WINDOW = 8.0          # asleep: the first thing you do makes it stir, a second try within this many seconds wakes it
NO_STIR = {"unknown", "listen", "hearing", "close", "photo_taken", "recorded", "play_memory"}  # voices in the room don't stir it
CLOSE_M = 0.30             # leaning in closer than this (metres, head to head) gets a bashful tilt
CLOSE_RESET = 0.42         # it has to sit back past this before leaning in counts again
CLOSE_COOLDOWN = 12.0      # seconds between bashful tilts
# Nov 15: this used to be 20 s, which meant the overlay told YOU what to do before Patina ever
# did anything about it. The droid gets first crack at its own dead air now (behavior/wants.py).
HINT_AFTER = 35.0          # seconds of nothing it understood, with someone in front of it, before the overlay offers a hint
HINT_STATE_AFTER = 5.0     # asleep or sulking: offer the way out sooner
HINTS = {"stuck": "try waving, a thumbs up, or reaching out to pet it",
         "sleep": "it's asleep. wave, say hi, or pet it to wake it",
         "sulk": "it's sulking. say sorry, or give it a moment"}


class HeirloomBrain:
    def __init__(self, play_sound, reactions_dir=None, cartridge=None, wear_ignores=(), show_photo=None,
                 play_clip=None, take_photo=None, meaning=None, learn=False) -> None:
        """play_sound(name) is called whenever the brain wants to chirp.
        show_photo(path or None) projects a journal photo, or stops (bodies without a projector skip it).
        play_clip(wav bytes) plays a voice memory through the body's speaker.
        take_photo() asks the body's camera for a picture. It comes back as a 'photo_taken' event.
        meaning: a perception.meaning.Meaning to understand sentences it has no exact words for (or None).
        cartridge: an opened Cartridge, or None to run without learning.
        wear_ignores: event sources that never leave wear, e.g. {"unity"} so test key presses don't count.
        learn: let the learning loop pick among a reaction's "choices" (needs a cartridge). Off = as designed."""
        self.character = load_character()
        c = self.character
        self.presence = Presence(PresenceConfig(notice_distance=c.notice_distance, glance_gap=c.glance_gap))
        self.expr = ExpressionPlayer(scale=c.motion_scale)
        self.play_sound = play_sound
        self.modes = load_modes()
        for mode in self.modes.values():
            mode.character = c
        kwargs = {"motions": EXPRESSIONS, "sounds": CHIRPS, "modes": self.modes}
        if reactions_dir is not None:
            kwargs["folder"] = reactions_dir
        self.reactions = load_reactions(**kwargs)
        self.mode = AWAKE
        self._blend = {name: 0.0 for name in self.modes}   # 0 = off .. 1 = fully in that mode
        self._last_attending = False
        self.t = 0.0                                         # seconds since it woke up
        self.today = None                                    # None = the real date. The time skip sets a pretend one
        self.now = None                                      # None = the computer clock. The time skip and the demo clock set it
        self.demo_clock = False                              # True when run.py --clock fakes the time of day (shown on the overlay)
        self.moment = None                                   # the moment happening right now (moments wear sets it)
        self.moments = {}                                    # every moment it knows, all layers (moments wear fills it)
        self.shyness = 0.0                                   # set by wear after time apart (Rule 5). 0 = normal
        self._shy_seen = 0.0                                 # the shyness presence was last built from
        self.habit_idle = 1.0                                # habits wear: >1 a calmer keeper, it glances around less
        self.label = ""                                      # a name for this droid on the overlay, e.g. "FRESH"
        self.show_photo = show_photo or (lambda path: None)
        self.play_clip = play_clip or (lambda wav: None)
        self.take_photo = take_photo or (lambda: None)
        self.journal = Journal.for_cartridge(cartridge)
        self.showing = None                                  # the photo being projected right now, or None
        self.roller = Roller()                               # where it has rolled to on the desk
        self.meaning = meaning
        self.vocabulary: dict[str, str] = {}                 # words it has learned (the words wear fills this)
        self._last_huh = -99.0
        self._user = None                                    # where the person was last seen (robot space)
        self._next_tick = 60.0

        # Wear: only with a cartridge. Each plug-in blends its layers into the brain.
        self.cartridge = cartridge
        from .pulse import Pulse
        self.pulse = Pulse(seed=(cartridge.droid.get("id") if cartridge else None) or "patina")   # its heartbeat (Nov 5)
        self.wear = load_wear() if cartridge is not None else []
        self.wear_ignores = set(wear_ignores)
        for w in self.wear:
            w.attach(cartridge, self)
            w.apply(self)
        for w in self.wear:
            if w.name == "habits":
                w.on = learn                                 # it only watches how you move with the learning loop on
        shapers = [w for w in self.wear if hasattr(w, "restyle")]
        if shapers:                                          # habits shape every move, on top of patina
            base = self.expr.style

            def styled(move: str, base=base) -> dict:
                st = {**self.expr.PLAIN, **(base(move) if base else {})}
                for w in shapers:
                    st = w.restyle(move, st)
                return st
            self.expr.style = styled
        self._refresh_character()

        # Learning loop v0: which authored move lands (heirloom/learning, wear/responses.py)
        self.learner = next((w for w in self.wear if w.name == "responses"), None) if learn else None
        self.rewards = RewardInterpreter()
        self.decisions = DecisionLog.for_cartridge(cartridge) if self.learner else DecisionLog(None)
        self._decided: dict[str, dict] = {}                  # recent decisions by id, to learn from
        self._heard: tuple[str, float] = ("", -999.0)        # the last words heard, and when
        self._echo: str | None = None                        # this turn's echo chirp, if it made one
        self.wants = Wants()                                 # what it does when nobody asked it to
        self._open: list[tuple[str, list]] = []              # phrases it couldn't place, kept to ask about
        self._beats: list = []                               # the recount, once it has been asked
        self._beat_at = 0.0                                  # when the current beat started
        self.recount_line = ""                               # the beat showing now, for the overlay
        self._world: tuple[float, int, bool] = (-1e9, 0, False)   # journal check, cached: it runs 30x a second
        self._show_asked: str = ""                           # what was asked for, for the next memory shown
        self._album: list = []                               # Nov 18: photos being flipped through, oldest first
        self._album_i = 0                                    # which one is up
        self._caption: tuple[str, float] = ("", -1.0)        # Nov 18: what she heard, shown on the overlay
        self._card_up = False                                # a voice memory's date card is projected
        self._n_decisions = 0
        self._last_cold = -1e9
        self._last_stir = -1e9                               # asleep: when it last stirred (Nov 4)
        self._lean_ready, self._last_close = True, -1e9      # leaning in close (Nov 4)
        self._last_understood = 0.0                          # last time something got a reaction (overlay hint)
        self._present_since: float | None = None             # when someone sat down in front of it
        self._mode_since, self._mode_seen = 0.0, AWAKE       # how long it's been in this mode (hints)
        self.estimate_odds = True                           # the time skip turns this off: no log, years of decisions
        self.last_learning: dict = {}                        # what the overlay shows about the last decision
        if self.meaning is not None:                         # learned words help it understand close variations too
            for phrase, event in self.vocabulary.items():
                self.meaning.teach(phrase, event)

    def _refresh_character(self) -> None:
        """Push the current dials into the parts that use them. Modes read them live."""
        c = self.character
        self.presence.cfg.notice_distance = c.notice_distance_when_shy(self.shyness)
        self._shy_seen = self.shyness
        self.presence.cfg.glance_gap = c.glance_gap * self.habit_idle
        self.expr.scale = c.motion_scale

    # ---------- events ----------
    def handle(self, event: "Event | str") -> str | None:
        """React to one event. Returns the reaction file used, or None if it was ignored."""
        e = as_event(event)
        # Being picked up is one event from the body with a detail attached, and two different
        # things to feel about it. Splitting it here keeps the choice in the reaction files, where
        # the rest of its character already lives, instead of adding a branch to the brain.
        if e.name == "picked_up" and not e.data.get("fast", True):
            e = Event("picked_up_slow", source=e.source, strength=e.strength, data=e.data)
        elif e.name == "put_down" and not e.data.get("same_spot", True):
            e = Event("put_down_new", source=e.source, strength=e.strength, data=e.data)
        self._echo = None
        said_now = e.data.get("said", "")
        if said_now:
            self._heard = (said_now, self.t)     # the caption for a photo taken in the next moments
        if said_now and e.source == "voice" and e.name != "hearing":
            self._caption_for(e.name, said_now)  # Nov 18: the overlay shows what she heard, so the echo reads
        if e.name == "show_memory":
            self._show_asked = said_now          # "show me a pic of mom": _sync_projection uses it
            self._album, self._album_i = self._album_for(said_now), 0
            if self.mode == "showing":
                self.showing = None              # a new question while one is up: answer the new one
        # Nov 18: flipping through photos. "Go back" means home everywhere else, previous here.
        if e.name in ("next_photo", "prev_photo") or (e.name == "go_home" and self.mode == "showing"):
            return self._flip(1 if e.name == "next_photo" else -1)
        if e.name in REFLEXES:             # instant, below the level of reactions and wear
            return self._reflex(e.name)
        if e.name == "unknown":            # heard words with no exact match: learned words, then meaning
            found = self._understand(e.data.get("said", ""))
            if found:
                event, how = found
                print(f"[understood] \"{e.data.get('said', '')}\" -> {event} ({how})")
                return self.handle(Event(event, source=e.source, strength=e.strength,
                                         data={**e.data, "understood": how}))
        if e.name not in ("unknown", "hearing", "photo_taken", "recorded"):
            self.pulse.on_event(e.name)        # something happened: the heartbeat quickens (Nov 5)
        if e.name == "photo_taken" and not self._keep_photo(e):
            return None
        if e.name == "recorded" and not self._keep_recording(e):
            return None
        if e.name == "play_memory" and not self._play_memory(e):
            return None
        if e.name == "what_you_know":
            self._start_recount()
        if e.name == "not_now" and self.mode == "showing" and self.showing is not None:
            self.journal.retire(self.showing)          # D45: "not now" during a memory retires it for good
            print(f"[journal] retired {self.showing.name}")
        learns = e.source not in self.wear_ignores
        if self.learner is not None and learns:
            self._judge(e.name)
        changed = [w for w in self.wear if learns and w.record(e, self.mode, self.t)]
        for w in changed:
            w.apply(self)
        if changed:
            self._refresh_character()
        learned_now = next((w.just_learned for w in self.wear if getattr(w, "just_learned", None)), None)
        if learned_now:
            phrase, meant = learned_now
            print(f"[learned] \"{phrase}\" means {meant}")
            if self.meaning is not None:
                self.meaning.teach(phrase, meant)
        if e.name == "unknown":
            if e.source == "voice" and addressed(e.data.get("said", ""), commands()).overheard:
                return None                                 # Nov 18: talk ABOUT her gets nothing, not even a "huh"
            if len(normalize(e.data.get("said", "")).split()) > HUH_MAX_WORDS:
                return None                                 # a long sentence it can't place: probably not meant for it
            if self.t - self._last_huh < HUH_COOLDOWN:      # background chatter shouldn't make it ask over and over
                return None
            self._last_huh = self.t
            self._echo = self._echo_of(e)

        current = self.modes.get(self.mode)
        if current and current.ends_on_any_event and e.name != current.name:
            self.mode = AWAKE              # e.g. listening ends when you say the actual command
            current = None

        r = choose(self.reactions, e.name, self.mode, bool(current and current.blocks_by_default))
        if r is None:
            if self.mode == "sleep" and e.name not in NO_STIR:
                return self._stir(e)
            if not any(e.name in x.when for x in self.reactions):
                print(f"[brain] no reaction file for '{e.name}' (add one in brain/reactions/)")
            return None
        if e.source != "presence":
            self._last_understood = self.t
            self.wants.answered()          # it got an answer, so every want relaxes

        if r.mode:
            self._set_mode(r.mode)
        motion = r.motion
        if r.motion and r.choices and self.learner is not None and learns:
            motion = self._decide(e.name, r)
        if motion:
            self.expr.play(motion)
            worn = [w for w in self.wear if learns and w.played("motion", motion, self.t)]
            for w in worn:
                w.apply(self)
            if worn:
                self._refresh_character()
        if learned_now:
            self._sound("learned")                          # "oh! got it"
        elif self._echo and e.name == "unknown":
            self._sound(self._echo)        # no accent: an echo is already in the owner's own voice
        elif r.sound:
            name = self._accent(r.sound, e.name)
            if self.learner is not None and learns and name.startswith("m:"):
                name = self._vary(name)                      # dialect drift: a slightly fresh version each time
            self._sound(name)
        if e.name == "curious" and self.roller.toward(self._user):      # beckoned: roll over to you
            self._set_mode("rolling")
        elif e.name == "go_home" and self.roller.home():
            self._set_mode("rolling")
        self._sync_projection()
        return r.file

    def _stir(self, e: Event) -> str | None:
        """Asleep and you did something it doesn't wake for: it stirs (half opens, a sleepy murmur)
        instead of ignoring you, so nobody thinks it froze. A second try soon after wakes it (Nov 4)."""
        if self.t - self._last_stir < STIR_WINDOW:
            self._last_stir = -1e9
            print(f"[brain] {e.name} again while it stirred: waking up")
            return self.handle(Event("wake", source=e.source, data=dict(e.data)))
        self._last_stir = self.t
        self._last_understood = self.t
        self.expr.play("yawn")
        self._sound("sleepy")
        print(f"[brain] {e.name} while asleep: it stirs (do it again to wake it)")
        return "stir"

    def _lean(self, user_head) -> None:
        """Leaning in close gets a bashful tilt, once, until you sit back (Nov 4)."""
        if user_head is None:
            return
        d = sum(v * v for v in user_head) ** 0.5
        if d > CLOSE_RESET:
            self._lean_ready = True
        elif d < CLOSE_M and self._lean_ready and self.t - self._last_close > CLOSE_COOLDOWN:
            self._lean_ready, self._last_close = False, self.t
            self.handle(Event("close", source="presence"))

    def hint(self) -> str:
        """A short line the overlay can show when someone seems stuck (Nov 4). Empty when they're doing fine."""
        if self._present_since is None or self.mode in ("recording", "shooting", "replaying"):
            return ""
        since = max(self._last_understood, self._present_since)
        if self.mode in ("sleep", "sulk"):
            return HINTS[self.mode] if self.t - max(since, self._mode_since) > HINT_STATE_AFTER else ""
        return HINTS["stuck"] if self.t - since > HINT_AFTER else ""

    def sense_body(self, hands: dict | None, head=None, roll: float | None = None) -> None:
        """A new hands message from Unity (or the robot's camera later). Only the habits wear looks,
        in memory, and only with the learning loop on. Never live mimicry (proposed D90)."""
        for w in self.wear:
            if w.name == "habits":
                w.observe(self.t, hands, head, roll)

    # ---------- learning loop v0 ----------
    def _clock_now(self):
        """The time it thinks it is: the demo clock or the time skip's, else the computer's.
        None when there's a pretend date with no time of day (a time skip household without a routine)."""
        if self.now is not None:
            return self.now
        return None if self.today is not None else datetime.now()

    def _bucket(self, cue: str) -> str:
        from .wear.responses import time_of_day
        now = self._clock_now()
        return f"{cue}|{time_of_day(now.hour) if now else 'anytime'}"

    def _decide(self, cue: str, r) -> str:
        """Pick which of the reaction's authored moves to answer with, and log it (proposed D74, D79)."""
        from .wear.responses import INTRUSION, QUIET_MAX, QUIET_S
        arms = [r.motion] + [c for c in r.choices if c != r.motion]
        quiet = self.t - self._last_cold < QUIET_S
        masked = {a for a in arms if quiet and INTRUSION.get(a, 0.5) > QUIET_MAX}
        bucket = self._bucket(cue)
        self._n_decisions += 1
        did = f"d_{self._n_decisions:04d}"
        stamp = self._clock_now() or self.today
        seed = f"{self.cartridge.droid.get('id', '')}:{stamp.isoformat()}:{self._n_decisions}"
        p = self.learner.propose(bucket, r.motion, arms, masked, seed, estimate=self.estimate_odds)
        chosen = p["chosen"]
        cue_name, tod = bucket.split("|")
        self.decisions.write({"decision_id": did, "t": round(self.t, 2), "when": stamp.isoformat(),
                              "seed": seed, "context": {"cue": cue_name, "tod": tod, "mode": self.mode},
                              "candidates": arms, "masked": sorted(masked), "probs": p["probs"], "chosen": chosen,
                              "explored": p["explored"], "learner": "bucket_ts/1",
                              "layers": {k: round(v, 2) for k, v in self.cartridge.weights(self.today).items()}})
        self._decided[did] = {"bucket": bucket, "arm": chosen, "default": r.motion, "arms": arms, "t": self.t,
                              "quiet": bool(masked)}
        if len(self._decided) > 50:
            self._decided.pop(next(iter(self._decided)))
        self.rewards.start(did, self.t)
        self.last_learning = {"line": self.learner.explain(bucket, chosen, r.motion, arms),
                              "explored": p["explored"], "reward": "", "quiet": bool(masked)}
        print(f"[learn] {did} {self.last_learning['line']}" + ("  (trying something new)" if p["explored"] else ""))
        return chosen

    def _vary(self, name: str) -> str:
        """Play a slightly varied family chirp and remember the variation, so a warm reaction
        can drift the chirp toward it (proposed D88: drift uses the same reward interpreter)."""
        dialect = next((w for w in self.wear if w.name == "dialect"), None)
        mid = name[2:]
        if dialect is None or mid not in dialect.chirps:
            return name
        o = self.rewards.open
        if o is not None and o.t == self.t and o.decision_id in self._decided:
            did = o.decision_id                              # the move it just chose for this same reaction
        else:
            self._n_decisions += 1
            did = f"c_{self._n_decisions:04d}"
            self._decided[did] = {"bucket": None, "arm": None, "t": self.t}
            self.rewards.start(did, self.t)
        seed = f"{self.cartridge.droid.get('id', '')}:{did}:{(self._clock_now() or self.today).isoformat()}"
        played, jitter = dialect.variant(mid, seed)
        self._decided[did]["chirp"] = (mid, jitter)
        self.decisions.write({"decision_id": did, "chirp": mid, "seed": seed, "jitter": {
            "pitch": round(jitter["pitch"], 4), "len": [round(x, 4) for x in jitter["len"]],
            "wobble": round(jitter["wobble"], 4)}})
        return played

    def _judge(self, event_name: str) -> None:
        """Was this event a reaction to the last move it chose? Learn from it (proposed D77)."""
        verdict = self.rewards.observe(event_name, self.t)
        if verdict is None:
            return
        did, reward, cue = verdict
        d = self._decided.get(did)
        if d is None:
            return
        if reward == 0 and not d.get("quiet"):
            # A "no" to an answer it was already keeping quiet doesn't restart the quiet window.
            # Otherwise every quiet answer met with "no" would keep it quiet forever (found Nov 3).
            self._last_cold = self.t
        self.decisions.write({"decision_id": did, "reward": reward, "cue": cue, "delay_s": round(self.t - d["t"], 2)})
        drifted = ""
        if reward == 1 and d.get("chirp"):
            dialect = next((w for w in self.wear if w.name == "dialect"), None)
            change = dialect.nudge(*d["chirp"]) if dialect is not None else None
            if change:
                drifted = f"family chirp drifted: {change}"
                print(f"[dialect] {d['chirp'][0]} {drifted}")
        if d.get("arm") is None:                             # a chirp on its own, no move was chosen
            self.last_learning = {**self.last_learning, "reward": f"{'landed' if reward else 'missed'} ({cue})",
                                  "chirp": drifted}
            return
        self.learner.learn(d["bucket"], d["arm"], reward)
        self.last_learning = {"line": self.learner.explain(d["bucket"], d["arm"], d["default"], d["arms"]),
                              "explored": False, "reward": f"{'landed' if reward else 'missed'} ({cue})",
                              "quiet": reward == 0, "chirp": drifted}
        print(f"[learn] {did} {'landed' if reward else 'missed'} ({cue}): {self.last_learning['line']}")

    def _understand(self, said: str) -> tuple[str, str] | None:
        """Words it learned from you first, then meaning. None if it really doesn't know."""
        text = normalize(said)
        if text:
            for phrase in sorted(self.vocabulary, key=len, reverse=True):
                if f" {phrase} " in f" {text} ":
                    for w in self.wear:
                        if w.name == "words":
                            w.used(phrase)
                    return self.vocabulary[phrase], "learned"
        if self.meaning is not None and text:
            event, how_sure = self.meaning.understand(said)
            if event:
                return event, f"meaning {how_sure:.2f}"
        return None

    CAPTION_WINDOW = 20.0        # seconds: how far back the shutter looks for what you were saying

    def _start_recount(self) -> None:
        """'What do you know about me?' Everything it says is read back out of the cartridge.

        A fresh droid gets one beat and it is an admission. That is not a fallback, it is the point:
        the same body with a blank file has nothing to say about you, and four minutes later it does.
        """
        pat = next((w for w in self.wear if w.name == "patina"), None)
        moves = []
        if pat is not None:
            uses = pat.uses(self.today)
            moves = [{"name": m, "uses": uses[m]} for m in sorted(uses, key=lambda m: -uses[m])]
        words = self.cartridge.read_page(self.cartridge.active.id, "words") if self.cartridge else {}
        habit = next((w.describe() for w in self.wear if w.name == "habits"), "")
        self._beats = what_it_knows(words, moves, habit, self.journal.photos(samples=False), self.journal.voices())
        self._beat_at = self.t
        self.modes["recounting"].duration = how_long(self._beats)
        print(f"[recount] {len(self._beats)} things, {how_long(self._beats):.1f}s")
        self._set_mode("recounting")
        self._play_beat(self._beats[0])

    def _play_beat(self, beat) -> None:
        self.recount_line = beat.says
        if beat.says:
            print(f"[recount] {beat.says}")
        if beat.photo is not None:
            self.show_photo(beat.photo)
        if beat.voice is not None:
            samples, sr = self.journal.load_voice(beat.voice)
            self.play_clip(to_wav_bytes(framed(tape(samples, sr), sr), sr))
        elif beat.sound:
            self.play_sound(beat.sound)          # straight past _sound: recounting is a silent mode

    def _run_recount(self) -> None:
        """Step through the beats while it is recounting, and tidy up when it ends."""
        if self.mode != "recounting":
            if self._beats:
                self._beats, self.recount_line = [], ""
                self.show_photo(None)
                # Its own closer counts as something happening, or the agenda would pipe up
                # seconds after the last beat. That one is supposed to land in silence.
                self._last_understood = self.t
                self.wants.answered()
            return
        if not self._beats:
            return
        if self.t - self._beat_at >= self._beats[0].hold:
            self._beat_at = self.t
            self._beats.pop(0)
            if self._beats:
                self._play_beat(self._beats[0])

    def _echo_of(self, e: Event) -> str | None:
        """Ask about what it just heard, in the shape you said it.

        Nov 12: every session ran out after "hi". Patina had fifteen answers and no way to
        ask anything, so there was nothing to do once you had used them up. An echo is a
        turn of its own: you said something it can't place, it hands the sentence back as a
        question, and you rephrase. The rephrasing is what teaches it (words.py), so the
        learning loop and the conversation turn out to be the same gesture.

        Nothing is echoed back at speech that was not aimed at it. Two people talking over
        a droid do not want it chirping questions at them.
        """
        audio, sr = e.data.get("audio"), e.data.get("sr", 0)
        if audio is None or not sr:
            return None                                  # no clip: falls back to the "huh" chirp
        if addressed(e.data.get("said", ""), commands()).overheard:
            return None
        said = e.data.get("said", "")
        try:
            g = echo_sound.to_genome(audio, sr)
        except Exception as err:                         # a bad clip must never take the brain down
            print(f"[echo] couldn't read that one: {err}")
            return None
        if g is None:
            return None
        if addressed(said, commands()).worth_asking:     # no clear cue: an open question, worth keeping
            self._open = ([(said, g)] + self._open)[:4]
        genome.register("echo", g)
        # Say so. An echo and the plain "huh?" chirp sound alike to someone who doesn't know
        # to listen for one, so the only way to tell them apart was to read this code (Nov 17).
        print(f"[echo] asking back about \"{said}\" in {len(g)} chirp(s)")
        for w in self.wear:
            if w.name == "words" and hasattr(w, "asked"):
                w.asked(said)
        return "echo"

    def _keep_photo(self, e: Event) -> bool:
        """Save a photo the droid just took into the cartridge journal.

        Whatever was being said around the shutter becomes the caption. It is the only
        thing that will make this picture findable in twenty years, and it costs nothing:
        the words are already transcribed, on this computer, for the listening it does anyway.
        """
        said, when = self._heard
        caption = said if self.t - when <= self.CAPTION_WINDOW else ""
        path = self.journal.save_photo(e.data.get("jpeg", b""), said=caption,
                                       how=e.data.get("how", ""))
        if path is None:
            print("[journal] can't keep a photo without a cartridge (run with --cartridge)")
            return False
        print(f"[journal] saved photo {path.name}" + (f": \"{caption}\"" if caption else ""))
        return True

    def _shooting_cues(self) -> None:
        """The countdown beeps and the shutter, timed by the 'shooting' mode."""
        mode = self.modes.get("shooting")
        if mode is None:
            return
        for cue in mode.pop_cues():
            if cue == "snap":
                self._sound("shutter")
                self.take_photo()
            else:
                self._sound(cue)

    def _keep_recording(self, e: Event) -> bool:
        """Save a voice memory into the cartridge (D33). Returns False if there was nowhere to keep it."""
        audio, sr, said = e.data.get("audio"), e.data.get("sr", 16000), e.data.get("said", "")
        path = self.journal.save_voice(audio, sr, said) if audio is not None else None
        if path is None:
            print("[journal] can't keep a recording without a cartridge (run with --cartridge)")
            self.mode = AWAKE
            return False
        print(f"[journal] saved {path.name}: \"{said}\" ({len(audio) / sr:.1f} s)")
        return True

    def _play_memory(self, e: Event) -> bool:
        """Play the voice memory asked for, through the tape filter (D33)."""
        path = self.journal.find_voice(e.data.get("said", ""))
        if path is None:
            print("[journal] no voice memories yet (say \"record this\")")
            return False
        samples, sr = self.journal.load_voice(path)
        clip = framed(tape(samples, sr), sr)                 # a soft chirp before and after: it presents the memory
        self.play_clip(to_wav_bytes(clip, sr))
        self.modes["replaying"].duration = len(clip) / sr + 0.5
        print(f"[journal] playing {path.name}")
        self._date_card(path)
        return True

    def _caption_for(self, event: str, said: str) -> None:
        """What the floating label shows for a few seconds after you talk (Nov 18).

        The echo is feedback: she hands your sentence back as a question. Heard on its own it can
        sound like any chirp, so the label says what she caught and what she did with it.
        """
        text = said.strip().rstrip(".!?")
        text = text if len(text) <= 38 else text[:36].rstrip() + "..."
        if event == "unknown":
            line = f'"{text}" (not to me)' if addressed(said, commands()).overheard else f'"{text}" ?'
        else:
            line = f'"{text}" > {event.replace("_", " ")}'
        self._caption = (line, self.t + CAPTION_SHOW)

    def _album_for(self, said: str) -> list:
        """Several photos to flip through, if that is what was asked for (Nov 18). Otherwise [].

        A time ("today", "the last hour") or a plural ("the pictures", "all", "flip through") asks for
        a set. "Show me a picture of my mug" still asks for one.
        """
        q = f" {normalize(said)} "
        when, _ = date_wanted(said, self._clock_now() or self.today)
        if when is None and not any(w in q for w in BROWSE_WORDS):
            return []
        found = self.journal.find_photos(said, self._clock_now() or self.today)
        return found if len(found) > 1 else []

    def _flip(self, step: int) -> str | None:
        """Next or previous photo while one is up. Starts a set from the whole journal if needed."""
        if self.mode != "showing" or self.showing is None:
            return None
        if not self._album:
            own = self.journal.photos(samples=False)
            if self.showing not in own or len(own) < 2:
                return None
            self._album, self._album_i = own, own.index(self.showing)
        j = self._album_i + step
        self.modes["showing"].left = BROWSE_HOLD
        self._last_understood = self.t
        if not 0 <= j < len(self._album):
            print("[journal] that was the last one" if step > 0 else "[journal] that was the first one")
            self._sound("huh")
            return "browse_end"
        self._album_i, self.showing = j, self._album[j]
        print(f"[journal] {j + 1} of {len(self._album)}: {self.showing.name}")
        self.show_photo(self.showing)
        self._sound("listen")
        return "browse"

    def _date_card(self, path) -> None:
        """While a voice memory plays, project a tape label: when it was recorded, and its first words."""
        try:
            import json as _json
            note = _json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        except Exception:
            note = {}
        try:
            from .body.cards import tape_label
            card = tape_label(stamp_of(path, note), note.get("said", ""))
        except Exception as err:                       # a label must never stop the memory playing
            print(f"[journal] no date card: {err}")
            return
        self.show_photo(card)
        self._card_up = True

    def _sync_projection(self) -> None:
        """Start projecting when 'showing' begins, stop when it ends."""
        if self._card_up and self.mode != "replaying":
            self._card_up = False
            if self.mode != "showing":
                self.show_photo(None)
        if self.mode == "showing" and self.showing is None:
            asked, self._show_asked = self._show_asked, ""
            if self._album:
                photo = self._album[self._album_i]
                self.modes["showing"].left = BROWSE_HOLD
                print(f"[journal] flipping through {len(self._album)} photos")
            else:
                photo = self.journal.find_photo(asked, self._clock_now() or self.today)
            if photo is None:
                print(f"[journal] nothing to show for \"{asked}\"" if asked
                      else "[journal] nothing to show (no photos)")
                self.mode = AWAKE
                return
            self.showing = photo
            print(f"[journal] showing {photo.name}")
            self.show_photo(photo)
        elif self.mode != "showing" and self.showing is not None:
            self.showing = None
            self._album, self._album_i = [], 0
            self.show_photo(None)

    def _unprompted(self) -> None:
        """Whether it wants anything right now, and if so, doing it (behavior/wants.py).

        Only in the plain awake state: a droid that interrupts its own nap, sulk or photo to make
        small talk is not a creature with wants, it is a bug.
        """
        if self.mode != AWAKE or self.expr.name:
            return
        seen, photos, anniversary = self._world
        if self.t - seen > 5.0:                       # the journal is on disk: don't stat it 30x a second
            found = self.journal.photos()
            anniversary = self.journal.find_photo("a year ago today",
                                                  self._clock_now() or self.today) is not None
            photos, seen = len(found), self.t
            self._world = (seen, photos, anniversary)
        bid = self.wants.step(self.t, World(quiet=self.t - self._last_understood,
                                            you_there=self._present_since is not None,
                                            unsure=len(self._open), photos=photos,
                                            anniversary=anniversary))
        if bid is None:
            return
        print(f"[wants] {bid.want}: {bid.note}")
        if bid.motion:
            self.expr.play(bid.motion)
        if bid.asks and self._open:
            said, g = self._open.pop(0)
            genome.register("echo", g)
            print(f"[wants] \"{said}\" -- it still doesn't know what that was")
            self._sound("echo")
        elif bid.shows:
            self._show_asked = "a year ago today" if bid.note.startswith("a year") else ""
            self.presence.perk(1.2, 10.0)
            self._set_mode("showing")
        elif bid.sound:
            self.presence.perk(1.5, 14.0)
            self._sound(bid.sound)

    def _reflex(self, name: str) -> None:
        """Reflexes skip reaction files and patina, so they're instant even on a brand new droid,
        and never count as a move it has practised."""
        if name == "hearing" and self.mode not in ("sleep", "sulk"):
            self.presence.perk(0.4, 18.0)          # antennas lift a little: "I hear you"
        return None

    def _accent(self, sound: str, event: str) -> str:
        """During a moment (the 10 am hello), answer with the family's chirp for it (dialect wear).
        Any other time, the core chirp everyone can read."""
        moment = getattr(self, "moment", None)
        dialect = next((w for w in self.wear if w.name == "dialect"), None)
        info = (getattr(self, "moments", {}) or {}).get(moment) if moment else None
        if dialect is None or info is None or info.get("cue") != event:
            return sound
        return dialect.voice(moment, sound)

    def _sound(self, name: str) -> None:
        current = self.modes.get(self.mode)
        if not (current and current.silent):
            self.play_sound(name)

    def _set_mode(self, name: str) -> None:
        self.mode = name
        if name != AWAKE:
            self.modes[name].enter()

    def pass_time(self, seconds: float) -> None:
        """Let time go by with nobody watching (no poses). The time skip uses this between moments,
        so a sulk or a nap runs out the way it would in real life."""
        self.t += seconds
        current = self.modes.get(self.mode)
        if current and not current.step(seconds):
            self.mode = AWAKE
        self.expr.name = None
        self._sync_projection()

    # ---------- every tick ----------
    def step(self, dt: float, user_head) -> tuple[Pose, dict]:
        self.t += dt
        self._user = user_head
        near = user_head is not None and sum(v * v for v in user_head) ** 0.5 < self.presence.cfg.notice_distance
        if near and self._present_since is None:
            self._present_since = self.t
            self.pulse.on_arrive()
        elif not near:
            self._present_since = None
        if self.mode != self._mode_seen:
            self._mode_seen, self._mode_since = self.mode, self.t
        if self.mode not in ("sleep", "sulk", "recording"):
            self._lean(user_head)
        if self.roller.step(dt) and self.mode == "rolling":    # arrived
            self.mode = AWAKE
        if self.t >= self._next_tick:                        # about once a minute, wear can notice time passing
            self._next_tick = self.t + 60.0
            if any([w.tick(self) for w in self.wear]):
                self._refresh_character()
        if self.shyness != self._shy_seen:
            # Rust also moves outside the tick: patina checks the time apart whenever it is asked
            # how a move should look, and whenever one is played. Those paths set shyness and have
            # no way to rebuild presence, so a minute-old notice distance could outlive the rust
            # that caused it. Catching it here covers every path at the cost of one compare a frame.
            self._refresh_character()
        current = self.modes.get(self.mode)
        if current and not current.step(dt):
            self.mode, current = AWAKE, None
            self._sync_projection()
        self._shooting_cues()
        self.rewards.expire(self.t)
        self._run_recount()
        self._unprompted()      # before the pose is built, so a bid shapes this same frame

        # Presence only follows you when the mode allows it (sulking, sleeping and backing off don't).
        attentive = current is None or current.attentive
        pose, info = self.presence.step(dt, user_head if attentive else None)
        ch = pose.channels()

        # Notice chirp the moment it starts attending.
        attending = info["mode"] == "attend"
        if attending and not self._last_attending:
            self._sound("notice")
        self._last_attending = attending

        # Ease every mode in or out, then let each one shape the pose.
        for name, mode in self.modes.items():
            target = mode.target() if name == self.mode else 0.0
            rate = mode.ease_in if target > self._blend[name] else mode.ease_out
            self._blend[name] += (target - self._blend[name]) * min(1.0, rate * dt)
            if self._blend[name] > 0.001:
                mode.apply(ch, self._blend[name])

        for k, v in self.expr.step(dt).items():
            ch[k] += v
        ch["drive_x"], ch["drive_z"] = self.roller.x, self.roller.z
        ch["iris"] = min(1.0, max(0.0, ch["iris"]))
        self.pulse.step(dt, self.mode, near)
        ch["light"] = min(1.0, max(0.0, ch["light"]))   # Nov 18: heartbeat glow removed from what she shows (Riya). pulse.py still runs, nothing draws it

        shown = self.mode if self.mode != AWAKE else info["mode"]
        caption = self._caption[0] if self.t < self._caption[1] else ""
        return Pose(**ch), {**info, "mode": shown, "expression": caption or self.expr.name or ""}

    # ---------- what the overlay shows ----------
    def wear_state(self) -> dict:
        """Everything the MR overlay needs to show how worn in it is (R64: make relationship
        stages visible). Without a cartridge it's a fresh droid with nothing to show.

            dials      the five dials it has today, 0..1 (0.5 = out of the box)
            limit      how far wear can ever move a dial from 0.5 (D41)
            moves      a list, most used first: name, settled 0..1 (weeks), character 0..1 (years), uses
        Plain fields and lists only, because Unity's JsonUtility can't read dictionaries.
            rust       0 = in practice, up to about 0.6 after months apart (Rule 5)
            notice_m   how far away it notices you right now, in metres
            label      which droid this is, for telling two apart side by side
        """
        pat = next((w for w in self.wear if w.name == "patina"), None)
        moves = []
        if pat is not None:
            uses = pat.uses(self.today)
            moves = [{"name": m, "settled": round(pat.settle.get(m, 0.0), 3), "character": round(pat.depth.get(m, 0.0), 3),
                      "uses": round(uses.get(m, 0.0))} for m in sorted(uses, key=lambda m: -uses[m])]
        now = self.now or datetime.now()
        return {"learning": self.cartridge is not None,
                "label": self.label,
                "clock": now.strftime("%H:%M"),
                "clock_demo": self.demo_clock,
                **self._moment_state(),
                "learn_on": self.learner is not None,
                "learn_line": self.last_learning.get("line", ""),
                "learn_reward": self.last_learning.get("reward", ""),
                "learn_explore": bool(self.last_learning.get("explored")),
                "learn_chirp": self.last_learning.get("chirp", ""),
                "habits_line": next((w.describe() for w in self.wear if w.name == "habits"), ""),
                "hint": self.hint(),
                "recount_line": self.recount_line,
                "pulse": self.pulse.state(self.mode),
                "dials": {k: round(v, 3) for k, v in self.character.dials.items()},
                "limit": self.character.wear_limit,
                "moves": moves,
                "rust": round(pat.rust, 3) if pat else 0.0,
                "notice_m": round(self.presence.cfg.notice_distance, 2)}

    def _moment_state(self) -> dict:
        """The moment part of the overlay (proposed D99, D85).
            moment         the moment happening now, e.g. "wave around 10:03", or ""
            moment_detail  one line on it: how often, since when, whose (moments.explain)
            moment_lines   the same, as short lines that fit the panel
            moment_chirp   "family chirp", "family chirp, passed down", or "" if it used the core chirp
            habits         every awake moment it knows, earliest in the day first. An old keeper's gets " · L1"
            habit_now      which of habits is happening now, or -1"""
        mom = next((w for w in self.wear if w.name == "moments"), None)
        dialect = next((w for w in self.wear if w.name == "dialect"), None)
        out = {"moment": "", "moment_detail": "", "moment_lines": [], "moment_chirp": "", "habits": [], "habit_now": -1}
        if mom is None:
            return out
        known = self.moments or {}
        active = self.cartridge.active.id
        woken = {m.get("from") for m in known.values() if m.get("from")}
        shown = [(mid, m) for mid, m in sorted(known.items(), key=lambda kv: kv[1]["at"])
                 if not m.get("dormant") and mid not in woken]          # a woken habit replaces the old keeper's copy
        out["habits"] = [(m.get("tag") or m["name"]) + ("" if m["layer"] == active else f" · {m['layer']}")
                         for _, m in shown]
        out["habit_now"] = next((i for i, (hid, _) in enumerate(shown) if hid == self.moment), -1)
        mid = self.moment
        if mid and mid in mom.known:
            m = mom.known[mid]
            out["moment"] = m.get("tag") or m["name"]
            out["moment_detail"] = mom.explain(mid)
            out["moment_lines"] = self._moment_lines(mom, m)
            rec = dialect.chirps.get(mid) if dialect is not None else None
            if rec is not None:
                out["moment_chirp"] = "family chirp, passed down" if rec.get("from") else "family chirp"
        return out

    @staticmethod
    def _moment_lines(mom, m: dict) -> list[str]:
        """Short lines for the overlay: how often, since when, whose, and where it came from."""
        from datetime import date as _date

        def keeper(lid: str) -> str:
            try:
                return f"keeper {lid} · {mom.cart.layer(lid).label}"
            except Exception:  # noqa: BLE001
                return f"keeper {lid}"

        first = _date.fromisoformat(m["first"])
        days = m["days"]
        lines = [f"seen on {days} day{'' if days == 1 else 's'} since {first:%b %Y}", keeper(m["layer"])]
        src = mom.known.get(m.get("from") or "")
        if src:
            lines.append(f"passed down from {keeper(src['layer'])}")
        return lines

    # ---------- self-check ----------
    def health(self) -> list[tuple[str, bool, str]]:
        """Every module that can check itself: (name, ok, message). For the future self-maintenance feature."""
        parts = [(f"mode {n}", m) for n, m in self.modes.items()] + [(f"wear {w.name}", w) for w in self.wear]
        if self.cartridge is not None:
            parts.append(("cartridge", self.cartridge))
        out = []
        for name, part in parts:
            try:
                ok, msg = part.health()
            except Exception as e:  # noqa: BLE001  a broken check is itself a problem worth showing
                ok, msg = False, f"health check failed: {e}"
            out.append((name, ok, msg))
        return out

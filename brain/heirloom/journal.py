"""The journal: photos (later voice memories) that live in the cartridge and pass down with the droid.

    <cartridge>/journal/*.jpg|png     the photos (D04: separate from the personality, open formats)
    <cartridge>/journal/*.json        what was said when each photo was taken, and when
    <cartridge>/journal/retired.json  photos retired with "not now" while shown (D45). Never shown again.
    <cartridge>/journal/voice/*.wav   voice memories (D33), 16-bit mono WAV exactly as recorded,
    <cartridge>/journal/voice/*.json  with what was said (Whisper, on this computer) and when

Without a cartridge, or with an empty journal, it uses brain/journal_samples/ so the projector can be
tested. Memories are only ever shown when asked (D45).

Finding one again: a journal of twelve photos does not need search, a journal of twenty years is
useless without it. Both photos and recordings are found the same two ways, and neither needs the
droid to understand a picture:

    by what you said at the time   "show me a pic of mom"      -> matches the caption Whisper heard
    by when it happened            "show me last winter"       -> matches the timestamp

The caption is whatever you were saying when the shutter fired, so the index is in your own words.
You find "mom" because you said mom; another family's droid answers to "mum" for the same reason.
"""
from __future__ import annotations

import json
import random
import re
import wave
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

SAMPLES = Path(__file__).resolve().parents[1] / "journal_samples"
_FILLER = {"play", "the", "it", "back", "one", "about", "recording", "message", "a", "my", "that", "me", "let",
           "hear", "again", "please", "heirloom", "with", "of", "to", "and",
           "show", "see", "look", "pic", "pics", "picture", "photo", "photos", "memory", "memories",
           "us", "i", "you", "can", "do", "have", "any", "some", "from", "in", "on", "at", "when"}
PHOTO_TYPES = {".jpg", ".jpeg", ".png"}
STAMP = "%Y-%m-%d_%H%M%S"

SEASONS = {"winter": (12, 1, 2), "spring": (3, 4, 5), "summer": (6, 7, 8),
           "fall": (9, 10, 11), "autumn": (9, 10, 11)}
MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}


def stamp_of(path: Path, note: dict | None = None) -> datetime | None:
    """When this was taken. The note if it has one, otherwise the filename."""
    when = (note or {}).get("when")
    if when:
        try:
            return datetime.fromisoformat(when)
        except ValueError:
            pass
    try:
        return datetime.strptime(path.stem[:17], STAMP)
    except ValueError:
        return None


def date_wanted(asked: str, now: datetime | None = None):
    """Read a date out of the question, if there is one.

    Returns (test, words_used): a function saying whether a datetime is wanted, and the
    words that said so, which are then dropped from the caption search so "mom last winter"
    only looks for "mom".
    """
    now = now or datetime.now()
    if not isinstance(now, datetime):            # the time skip hands over a plain date
        now = datetime.combine(now, datetime.min.time())
    q = " ".join(re.findall(r"[a-z']+", asked.lower()))
    if not q:
        return None, set()
    today = now.date()

    def between(lo, hi, used):
        return (lambda d: lo <= d.date() <= hi), used

    if "yesterday" in q:
        y = today - timedelta(days=1)
        return between(y, y, {"yesterday"})
    if "today" in q and "year" not in q:
        return between(today, today, {"today"})
    if "year ago" in q or "last year" in q:
        used = {"a", "year", "ago", "last", "today"}
        if "ago" in q:                       # "a year ago today": the same few days, last year
            mid = today.replace(year=today.year - 1)
            return between(mid - timedelta(days=3), mid + timedelta(days=3), used)
        return between(today.replace(year=today.year - 1, month=1, day=1),
                       today.replace(year=today.year - 1, month=12, day=31), used)
    if "last week" in q or "this week" in q:
        return between(today - timedelta(days=7), today, {"last", "this", "week"})
    if "last month" in q or "this month" in q:
        return between(today - timedelta(days=31), today, {"last", "this", "month"})
    for name, months in SEASONS.items():
        if name in q:
            return (lambda d, m=months: d.month in m), {name, "last", "this"}
    for name, month in MONTHS.items():
        if name in q:
            return (lambda d, m=month: d.month == m), {name, "last", "this"}
    return None, set()


def _overlap(asked: str, text: str, drop: set[str]) -> int:
    """How many real words the question and the caption share."""
    want = set(re.findall(r"[a-z']+", asked.lower())) - _FILLER - drop
    have = set(re.findall(r"[a-z']+", (text or "").lower()))
    return len(want & have)


class Journal:
    def __init__(self, folder: Path | None = None, rng: random.Random | None = None) -> None:
        self.folder = Path(folder) if folder else None
        self.rng = rng or random.Random()
        self._recent: list[str] = []

    @classmethod
    def for_cartridge(cls, cartridge) -> "Journal":
        return cls(cartridge.folder / "journal" if cartridge is not None else None)

    def _retired_file(self) -> Path | None:
        return self.folder / "retired.json" if self.folder else None

    def retired(self) -> set[str]:
        f = self._retired_file()
        if f is None or not f.exists():
            return set()
        try:
            return set(json.loads(f.read_text(encoding="utf-8")).get("retired", []))
        except (json.JSONDecodeError, OSError):
            return set()

    def photos(self, samples: bool = True) -> list[Path]:
        """Photos it may show: the cartridge's own, minus retired ones. Samples if it has none.

        `samples=False` means only what this droid was actually asked to keep. Anything that
        claims a photo is the owner's has to pass False, or a brand new droid will project a
        stock picture and say you took it (recount.py).
        """
        own = sorted(p for p in (self.folder.glob("*") if self.folder and self.folder.exists() else [])
                     if p.suffix.lower() in PHOTO_TYPES)
        gone = self.retired()
        own = [p for p in own if p.name not in gone]
        if not samples:
            return own
        if own or (self.folder and any(p.suffix.lower() in PHOTO_TYPES for p in self.folder.glob("*"))):
            return own                      # a journal where everything is retired stays empty
        return sorted(p for p in SAMPLES.glob("*") if p.suffix.lower() in PHOTO_TYPES)

    def pick(self) -> Path | None:
        """One photo, avoiding the last few it showed."""
        options = self.photos()
        if not options:
            return None
        avoid = self._recent[-min(3, len(options) - 1):] if len(options) > 1 else []
        fresh = [p for p in options if p.name not in avoid] or options
        choice = self.rng.choice(fresh)
        self._recent = (self._recent + [choice.name])[-3:]
        return choice

    # ---------- photos ----------

    def save_photo(self, jpeg: bytes, when: datetime | None = None,
                   said: str = "", how: str = "") -> Path | None:
        """Keep a photo the droid took (D02: only ever when asked). Needs a cartridge.

        `said` is whatever was being said when the shutter fired. It becomes the caption,
        which is the only way this photo is ever findable again by anything but its date.
        Written beside the picture the same way a recording's note is, so a photo stays a
        plain jpg that any computer in forty years can still open (D04).
        """
        if self.folder is None or not jpeg:
            return None
        when = when or datetime.now()
        self.folder.mkdir(parents=True, exist_ok=True)
        stem = when.strftime(STAMP)
        path, k = self.folder / f"{stem}.jpg", 1
        while path.exists():
            path, k = self.folder / f"{stem}_{k}.jpg", k + 1
        path.write_bytes(jpeg)
        if said or how:
            path.with_suffix(".json").write_text(
                json.dumps({"said": said, "when": when.isoformat(timespec="seconds"), "how": how},
                           indent=2), encoding="utf-8")
        return path

    def photo_notes(self) -> list[tuple[Path, dict]]:
        """Every photo it may show, oldest first, with its caption if it has one."""
        out = []
        for path in self.photos():
            try:
                note = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                note = {}
            out.append((path, note))
        return out

    def find_photo(self, asked: str = "", now: datetime | None = None) -> Path | None:
        """The photo that best answers the question, or one at random if it was not a question.

        "show me a pic of mom"   -> the caption that shares the most words
        "show me last winter"    -> the right time of year
        "show me mom last year"  -> both
        """
        found = self.photo_notes()
        if not found:
            return None
        wants_when, used = date_wanted(asked, now)
        if wants_when is not None:
            in_range = [(p, n) for p, n in found
                        if (stamp_of(p, n) is not None and wants_when(stamp_of(p, n)))]
            if in_range:
                found = in_range
            elif not _overlap(asked, "", used):
                return None                     # asked for a date it has nothing from
        scored = [(_overlap(asked, n.get("said", ""), used), i, p) for i, (p, n) in enumerate(found)]
        best = max(scored)
        if best[0] > 0:
            self._recent = (self._recent + [best[2].name])[-3:]
            return best[2]
        if wants_when is not None:              # no caption matched, but the date narrowed it
            newest = found[-1][0]
            self._recent = (self._recent + [newest.name])[-3:]
            return newest
        return self.pick()

    # ---------- voice memories (D33) ----------

    def save_voice(self, samples: np.ndarray, sr: int, said: str, when: datetime | None = None) -> Path | None:
        """Keep a recording in the cartridge, untouched. Needs a cartridge (nowhere else to keep it)."""
        if self.folder is None:
            return None
        when = when or datetime.now()
        folder = self.folder / "voice"
        folder.mkdir(parents=True, exist_ok=True)
        stem = when.strftime("%Y-%m-%d_%H%M%S")
        path = folder / f"{stem}.wav"
        k = 1
        while path.exists():
            path, k = folder / f"{stem}_{k}.wav", k + 1
        pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1, 1) * 32767).astype("<i2").tobytes()
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm)
        path.with_suffix(".json").write_text(json.dumps({"said": said, "when": when.isoformat(timespec="seconds"),
                                                         "seconds": round(len(samples) / sr, 1)}, indent=2),
                                             encoding="utf-8")
        return path

    def voices(self) -> list[tuple[Path, dict]]:
        """Every voice memory, oldest first, with its note."""
        folder = self.folder / "voice" if self.folder else None
        if folder is None or not folder.exists():
            return []
        out = []
        for wav_path in sorted(folder.glob("*.wav")):
            try:
                note = json.loads(wav_path.with_suffix(".json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                note = {}
            out.append((wav_path, note))
        return out

    def find_voice(self, asked: str = "", now: datetime | None = None) -> Path | None:
        """The recording that best matches what was asked for, or the newest one.

        "play the one about the recipe"  -> the words
        "play something from last june"  -> the date
        """
        found = self.voices()
        if not found:
            return None
        wants_when, used = date_wanted(asked, now)
        if wants_when is not None:
            in_range = [(p, n) for p, n in found
                        if (stamp_of(p, n) is not None and wants_when(stamp_of(p, n)))]
            if in_range:
                found = in_range
        scored = [(_overlap(asked, n.get("said", ""), used), i, p) for i, (p, n) in enumerate(found)]
        best = max(scored)
        if best[0] > 0:
            return best[2]
        return found[-1][0]

    @staticmethod
    def load_voice(path: Path) -> tuple[np.ndarray, int]:
        with wave.open(str(path), "rb") as w:
            sr = w.getframerate()
            data = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
        return data, sr

    def retire(self, photo: Path) -> None:
        """'Not now' while it's shown: never show this one again (D45). Samples can't be retired."""
        if self.folder is None or photo.parent != self.folder:
            return
        names = sorted(self.retired() | {photo.name})
        self.folder.mkdir(parents=True, exist_ok=True)
        self._retired_file().write_text(json.dumps({"retired": names}, indent=2), encoding="utf-8")

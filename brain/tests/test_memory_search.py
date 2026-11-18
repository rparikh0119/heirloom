"""Finding one memory again: by what you said at the time, and by when it happened.

A journal of twelve photos does not need search. A journal of twenty years is useless
without it, so this covers the part that makes the cartridge worth keeping.

Run:  python tests/test_memory_search.py
"""
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.journal import Journal, date_wanted, stamp_of  # noqa: E402

CHECKS = []
NOW = datetime(2026, 11, 15, 17, 0)


def check(label):
    def wrap(fn):
        CHECKS.append((label, fn))
        return fn
    return wrap


def journal(photos):
    """A journal of (stamp, caption) pairs. A caption of None means no note was kept."""
    folder = Path(tempfile.mkdtemp()) / "journal"
    folder.mkdir(parents=True)
    for stamp, said in photos:
        p = folder / f"{stamp}.jpg"
        p.write_bytes(b"\xff\xd8\xff" + b"0" * 32)
        if said is not None:
            p.with_suffix(".json").write_text(json.dumps(
                {"said": said, "when": datetime.strptime(stamp, "%Y-%m-%d_%H%M%S").isoformat()}),
                encoding="utf-8")
    return Journal(folder)


HOUSE = [("2026-11-14_101500", "this is mom at the lake"),
         ("2026-11-15_090000", "dad burning the toast again"),
         ("2026-02-03_120000", "snow day with my sister"),
         ("2025-11-14_180000", "mom birthday dinner"),
         ("2026-07-04_140000", "beach with the dog")]


def said_in(j, asked):
    p = j.find_photo(asked, NOW)
    return json.loads(p.with_suffix(".json").read_text())["said"] if p else None


@check("finds a photo by what was said when it was taken")
def _():
    j = journal(HOUSE)
    assert "mom at the lake" in said_in(j, "show me a pic of mom")
    assert "dog" in said_in(j, "show me the dog")
    assert "sister" in said_in(j, "i miss my sister")


@check("finds a photo by when it was taken")
def _():
    j = journal(HOUSE)
    assert "toast" in said_in(j, "show me today")
    assert "mom at the lake" in said_in(j, "show me yesterday")
    assert "snow day" in said_in(j, "show me last winter")
    assert "beach" in said_in(j, "show me something from july")


@check("a year ago today means the same week, last year")
def _():
    j = journal(HOUSE)
    assert "birthday" in said_in(j, "show me a year ago today")


@check("words and dates together: 'mom last year' is not 'mom yesterday'")
def _():
    j = journal(HOUSE)
    assert "birthday" in said_in(j, "show me mom a year ago today")
    assert "lake" in said_in(j, "show me a pic of mom")


@check("the date words are not searched for in the captions")
def _():
    # "last winter" must not match a caption just because it says "winter"
    j = journal([("2026-07-04_140000", "winter coat shopping in july"),
                 ("2026-01-10_120000", "actual snow")])
    assert "actual snow" in said_in(j, "show me last winter")


@check("asked for a date it has nothing from, it says nothing rather than guessing")
def _():
    j = journal([("2026-07-04_140000", "beach with the dog")])
    assert j.find_photo("show me yesterday", NOW) is None


@check("no question still gets a photo: 'show me a memory' is not a search")
def _():
    j = journal(HOUSE)
    assert j.find_photo("show me a memory", NOW) is not None
    assert j.find_photo("", NOW) is not None


@check("photos with no caption still work, and are still findable by date")
def _():
    j = journal([("2026-11-14_101500", None), ("2026-02-03_120000", None)])
    assert j.find_photo("show me a pic of mom", NOW) is not None     # falls back, does not crash
    got = j.find_photo("show me last winter", NOW)
    assert got is not None and got.stem.startswith("2026-02")


@check("a caption is written beside the photo, and only when there was something to say")
def _():
    folder = Path(tempfile.mkdtemp()) / "journal"
    j = Journal(folder)
    a = j.save_photo(b"\xff\xd8\xff" + b"0" * 32, when=NOW, said="mom at the lake", how="voice")
    assert a is not None and a.with_suffix(".json").exists()
    note = json.loads(a.with_suffix(".json").read_text())
    assert note["said"] == "mom at the lake" and note["how"] == "voice"
    b = j.save_photo(b"\xff\xd8\xff" + b"0" * 32, when=NOW.replace(hour=18))
    assert b is not None and not b.with_suffix(".json").exists()


@check("a photo's date survives a missing note: the filename still carries it")
def _():
    folder = Path(tempfile.mkdtemp())
    p = folder / "2026-02-03_120000.jpg"
    p.write_bytes(b"x")
    assert stamp_of(p, {}) == datetime(2026, 2, 3, 12, 0)
    assert stamp_of(folder / "not-a-date.jpg", {}) is None


@check("recordings are found by date too, not only by words")
def _():
    import numpy as np
    folder = Path(tempfile.mkdtemp()) / "journal"
    j = Journal(folder)
    tone = np.zeros(1600, dtype=np.float32)
    j.save_voice(tone, 16000, "the pasta recipe", when=datetime(2026, 2, 3, 12, 0))
    j.save_voice(tone, 16000, "happy birthday to you", when=datetime(2026, 7, 4, 14, 0))
    assert j.find_voice("play the one about the recipe", NOW).stem.startswith("2026-02")
    assert j.find_voice("play something from july", NOW).stem.startswith("2026-07")
    assert j.find_voice("", NOW).stem.startswith("2026-07")          # newest when nothing is asked


@check("an empty journal falls back to the samples, as it always has")
def _():
    j = journal([])
    shown = j.find_photo("show me a pic of mom", NOW)
    assert shown is not None and shown.parent.name == "journal_samples", shown
    assert j.find_voice("play the recipe one", NOW) is None     # there are no sample recordings


@check("date words are read out of plain speech, not just commands")
def _():
    test, used = date_wanted("what were we doing a year ago today", NOW)
    assert test is not None and test(datetime(2025, 11, 14, 12, 0))
    assert not test(datetime(2025, 6, 1, 12, 0))
    assert date_wanted("show me a pic of mom", NOW)[0] is None


def main() -> int:
    bad = 0
    for label, fn in CHECKS:
        try:
            fn()
            print(f"  ok    {label}")
        except AssertionError as e:
            bad += 1
            print(f"  FAIL  {label}  {e}")
    print(f"\n{len(CHECKS) - bad}/{len(CHECKS)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())

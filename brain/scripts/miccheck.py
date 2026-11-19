"""Does the brain actually hear you? Settle it in thirty seconds, not mid-test.

    python scripts/miccheck.py            list every input, then test the one it would use
    python scripts/miccheck.py --mic 2    test a specific one
    python scripts/miccheck.py --all      test every plausible input in turn

Nov 16's headset test lost every voice feature to a mic nobody had checked, and the cause was
never found. This checks the three things that go wrong, in the order they go wrong:

    1. Windows won't let Python near a microphone at all      (privacy settings)
    2. The stream opens but the level never moves             (muted, or the wrong device)
    3. The level is fine and Whisper still hears nothing      (too quiet, or too far away)

It uses the same sample rate, the same device index and the same model as the real listener, so
a pass here means the real thing works. Over Link, the headset mic shows up as an Oculus or Meta
device: that is the one to use, and it only exists while Link is running.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from heirloom.perception.whisper_voice import FLOOR, LOUDER_THAN_ROOM, SAMPLE_RATE  # noqa: E402

LISTEN = 6.0
# The line the brain itself draws. whisper_voice calls something speech when it is
# LOUDER_THAN_ROOM times the louder of FLOOR and the room's own hum, so anything under this
# is not quiet, it is inaudible to the droid however clearly you can hear it yourself.
NEEDED = FLOOR * LOUDER_THAN_ROOM           # 0.012
QUIET = FLOOR                                # below this there is no signal at all
GOOD = NEEDED * 2.5                          # enough headroom to stop thinking about it
BARS = 46


def inputs(sd):
    out = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            out.append((i, d["name"], d["max_input_channels"]))
    return out


def looks_like_headset(name: str) -> bool:
    n = name.lower()
    return any(k in n for k in ("oculus", "meta", "quest", "rift"))


def listen(sd, mic, seconds=LISTEN):
    """Record, showing the level live, and hand back the clip."""
    frames: list[np.ndarray] = []
    peak = [0.0]

    def on_audio(data, _frames, _t, status):
        if status:
            print(f"  [stream] {status}", file=sys.stderr)
        chunk = data[:, 0].copy()
        frames.append(chunk)
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        peak[0] = max(peak[0], rms)
        filled = min(BARS, int(rms / 0.05 * BARS))
        mark = "!" if rms > GOOD else ("." if rms > QUIET else " ")
        print("\r  [" + "#" * filled + " " * (BARS - filled) + f"] {mark}", end="", flush=True)

    with sd.InputStream(samplerate=SAMPLE_RATE, blocksize=512, dtype="float32",
                        channels=1, device=mic, callback=on_audio):
        time.sleep(seconds)
    print()
    clip = np.concatenate(frames) if frames else np.zeros(1, dtype=np.float32)
    return clip, peak[0]


def check(sd, mic, name, model=None):
    print(f"\n  mic {mic}: {name}")
    print(f"  say something for {LISTEN:.0f} seconds. \"hi there, take a picture, what do you know about me\"")
    try:
        clip, peak = listen(sd, mic)
    except Exception as err:
        print(f"  COULD NOT OPEN IT: {err}")
        print("  If this says the device is in use or access is denied, it is Windows:")
        print("  Settings > Privacy & security > Microphone > let desktop apps access your microphone.")
        return False

    rms = float(np.sqrt(np.mean(clip ** 2)))
    print(f"  loudest {peak:.4f}   average {rms:.4f}   (the brain needs {NEEDED:.4f})")
    if peak < QUIET:
        print("  SILENT. Nothing reached it at all. Wrong device, muted, or blocked by Windows.")
        return False
    if peak < NEEDED:
        short = NEEDED / max(peak, 1e-9)
        print(f"  TOO QUIET for the brain, by about {short:.1f}x. It will hear you sometimes and")
        print("  that is worse than never. Windows Sound > Recording > Properties > Levels:")
        print("  volume to 100, and add Microphone Boost if the tab offers it.")
        return False
    if peak < GOOD:
        print("  WORKS, but with no headroom. One quiet sentence will get missed.")
        print("  Raise the Windows input level if you can.")

    if model is None:
        print("  (skipping transcription)")
        return peak >= GOOD
    text, _ = model.transcribe(clip, language="en", beam_size=1)
    heard = " ".join(s.text for s in text).strip()
    if heard:
        print(f'  Whisper heard: "{heard}"')
        print("  GOOD. This is the one to run with.")
        return True
    print("  Level was fine but Whisper got nothing. Speak up, or get closer.")
    return False


def main() -> int:
    p = argparse.ArgumentParser(description="Check the brain can hear you.")
    p.add_argument("--mic", type=int, default=None)
    p.add_argument("--all", action="store_true", help="try every input in turn")
    p.add_argument("--no-model", action="store_true", help="levels only, skip Whisper")
    a = p.parse_args()

    try:
        import sounddevice as sd
    except Exception as err:
        print(f"sounddevice missing: {err}\n  python -m pip install sounddevice")
        return 1

    found = inputs(sd)
    if not found:
        print("No input devices at all. Windows is blocking Python, or nothing is plugged in.")
        return 1

    print("INPUTS\n")
    for i, name, ch in found:
        tag = "  <- headset, use this over Link" if looks_like_headset(name) else ""
        print(f"  {i:>3}  {name[:56]:<56} {ch}ch{tag}")

    model = None
    if not a.no_model:
        print("\n  loading whisper (same model as the brain)...")
        from faster_whisper import WhisperModel
        model = WhisperModel("base.en", device="cpu", compute_type="int8")

    if a.all:
        ok = [m for m, n, _ in found if check(sd, m, n, model)]
        print(f"\n  these worked: {ok if ok else 'none'}")
        return 0 if ok else 1

    if a.mic is not None:
        mic, name = a.mic, next((n for i, n, _ in found if i == a.mic), "?")
    else:
        pick = next(((i, n) for i, n, _ in found if looks_like_headset(n)), None)
        if pick is None:
            pick = (found[0][0], found[0][1])
            print("\n  No Oculus or Meta input found. Is Link running?")
            print("  Falling back to the first input.")
        mic, name = pick

    good = check(sd, mic, name, model)
    print(f"\n  run the brain with:  --mic {mic}" if good else "\n  not usable yet")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())

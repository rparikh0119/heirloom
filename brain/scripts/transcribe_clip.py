r"""Write a timestamped transcript of a 16 kHz mono WAV next to it (Nov 18).

    python scripts\transcribe_clip.py ..\footage\mom_yap_16k.wav

Uses the same Whisper model the brain already downloaded, so it works offline.
Output: the same name with .txt, one line per sentence with start and end times.
"""
import sys
from pathlib import Path

import wave

import numpy as np
from faster_whisper import WhisperModel

src = Path(sys.argv[1])
model = WhisperModel("base.en", device="cpu", compute_type="int8")
# Nov 18: this venv's PyAV is too new for faster-whisper's own decoder, so read a 16 kHz mono WAV directly.
with wave.open(str(src), "rb") as w:
    audio = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
segments, _ = model.transcribe(audio, language="en", vad_filter=True, word_timestamps=False)
lines = [f"{s.start:7.1f} {s.end:7.1f} {s.text.strip()}" for s in segments]
out = src.with_suffix(".txt")
out.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
print(f"\nwrote {out}")

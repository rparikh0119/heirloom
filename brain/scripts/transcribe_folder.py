r"""Transcribe every .wav in a folder, with timestamps, into one file (Nov 18).

    python scripts\transcribe_folder.py ..\footage\Demovid_raw\wav

Same offline Whisper model the brain uses. Writes transcripts.txt in that folder.
"""
import sys, wave
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel

folder = Path(sys.argv[1])
model = WhisperModel("base.en", device="cpu", compute_type="int8")
out = []
for src in sorted(folder.glob("*.wav"), key=lambda p: int(p.stem[1:]) if p.stem[1:].isdigit() else 0):
    with wave.open(str(src), "rb") as w:
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
    segs, _ = model.transcribe(audio, language="en", vad_filter=True)
    out.append(f"=== {src.stem}")
    for s in segs:
        line = f"{int(s.start//60)}:{s.start%60:04.1f}-{int(s.end//60)}:{s.end%60:04.1f}  {s.text.strip()}"
        out.append(line); print(src.stem, line)
(folder / "transcripts.txt").write_text("\n".join(out), encoding="utf-8")
print(f"\nwrote {folder / 'transcripts.txt'}")

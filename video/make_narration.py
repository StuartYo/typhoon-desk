"""Kokoro narration for the Typhoon Desk demo: one voice, one setting, one pipeline for every segment.
usage: python make_narration.py segments.json outdir
segments.json: [{"id": "open", "text": "...", "gap_after": 0.5}, ...]
Writes outdir/seg_<id>.wav, outdir/narration.wav (concatenated with gaps, -16 LUFS later via ffmpeg),
outdir/timeline.json (start/end of each segment and each sentence) used for the .srt and the video cuts.
"""
import json
import os
import re
import sys
import wave
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro

VOICE, SPEED = os.environ.get("KOKORO_VOICE", "af_heart"), 1.0
segs = json.load(open(sys.argv[1], encoding="utf-8"))
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
MODEL_DIR = Path(os.environ.get("KOKORO_DIR", Path(__file__).resolve().parent / "kokoro_model"))  # kokoro-v1.0.onnx and voices-v1.0.bin from github.com/thewh1teagle/kokoro-onnx releases
k = Kokoro(str(MODEL_DIR / "kokoro-v1.0.onnx"), str(MODEL_DIR / "voices-v1.0.bin"))

def write(path, x, sr):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())

full, t, timeline, sr0 = [], 0.0, [], None
for s in segs:
    sents = [x.strip() for x in re.split(r"(?<=[.?!])\s+", s["text"].strip()) if x.strip()]
    seg_start = t
    sent_tl = []
    for i, sent in enumerate(sents):
        a, sr = k.create(sent, voice=VOICE, speed=SPEED, lang="en-us")
        sr0 = sr
        full.append(a)
        sent_tl.append({"text": sent, "start": round(t, 3), "end": round(t + len(a) / sr, 3)})
        t += len(a) / sr
        pause = 0.28 if i < len(sents) - 1 else 0.0
        if pause:
            full.append(np.zeros(int(pause * sr), dtype=np.float32)); t += pause
    gap = float(s.get("gap_after", 0.45))
    timeline.append({"id": s["id"], "start": round(seg_start, 3), "end": round(t, 3), "sentences": sent_tl})
    full.append(np.zeros(int(gap * sr0), dtype=np.float32)); t += gap

x = np.concatenate(full)
write(out / "narration_raw.wav", x, sr0)
json.dump({"voice": VOICE, "speed": SPEED, "engine": "Kokoro-82M v1.0 (kokoro-onnx)", "seconds": round(t, 2),
           "segments": timeline}, open(out / "timeline.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("seconds", round(t, 2))

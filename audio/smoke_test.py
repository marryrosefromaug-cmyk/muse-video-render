#!/usr/bin/env python3
"""Audio tools smoke test for GitHub Actions: Kokoro TTS synth + faster-whisper transcribe.
Models expected in models/ (workflow downloads from official kokoro-onnx release):
  models/kokoro-v1.0.onnx, models/voices-v1.0.bin
Output: out/kokoro-demo.wav + transcript printed to log."""
import os
import sys

import soundfile as sf
from kokoro_onnx import Kokoro

MODEL = os.environ.get("KOKORO_MODEL", "models/kokoro-v1.0.onnx")
VOICES = os.environ.get("KOKORO_VOICES", "models/voices-v1.0.bin")
TEXT = "These headphones make silence by adding more sound."

for p in (MODEL, VOICES):
    if not os.path.exists(p):
        print(f"missing model file: {p}", file=sys.stderr)
        raise SystemExit(1)

kokoro = Kokoro(MODEL, VOICES)
samples, sample_rate = kokoro.create(TEXT, voice="am_michael", speed=1.0, lang="en-us")
os.makedirs("out", exist_ok=True)
sf.write("out/kokoro-demo.wav", samples, sample_rate)
print(f"kokoro ok: {len(samples) / sample_rate:.2f}s wav @ {sample_rate}Hz -> out/kokoro-demo.wav")

from faster_whisper import WhisperModel

model = WhisperModel("tiny", device="cpu", compute_type="int8")
# Pass samples array (16kHz float32) instead of file path: avoids PyAV
# version incompatibilities in faster-whisper's decode_audio.
import numpy as np

audio16k = np.interp(
    np.linspace(0, len(samples) - 1, int(len(samples) * 16000 / sample_rate)),
    np.arange(len(samples)), samples).astype(np.float32)
segments, info = model.transcribe(audio16k, language="en", word_timestamps=True)
words = []
for seg in segments:
    print(f"[{seg.start:.2f}-{seg.end:.2f}] {seg.text.strip()}")
    words.extend(w.word.strip() for w in (seg.words or []))
print(f"whisper ok: lang={info.language} words={len(words)}: {' '.join(words)}")

#!/usr/bin/env python3
"""
Chunk render interface — har episode script isi contract par chalega.

Har scene module (render/<scene>.py) ko ye dena hai:
    FPS: int
    DURATION: float          # seconds
    frame_at(t: float) -> PIL.Image (RGB, final size)

Phir ye script sirf apne hisse ke frames render karta hai:
    chunk k / N  =>  frames [k*total/N, (k+1)*total/N)

Isi liye GitHub Actions par 20 jobs parallel chal sakte hain aur
har job sirf apna tukra banata hai. Local par bhi wohi command chalegi:
    python3 render/render_chunk.py --scene episode --chunk 0 --chunks 1 --out out.mp4
"""
import argparse
import importlib
import subprocess
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True, help="render/ ke andar module ka naam")
    ap.add_argument("--chunk", type=int, required=True)
    ap.add_argument("--chunks", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    scene = importlib.import_module(args.scene)
    fps, dur = scene.FPS, scene.DURATION
    total = int(fps * dur)
    start = total * args.chunk // args.chunks
    end = total * (args.chunk + 1) // args.chunks
    print(f"scene={args.scene} chunk {args.chunk}/{args.chunks} "
          f"frames {start}..{end} of {total} @ {fps}fps", flush=True)

    first = scene.frame_at(start / fps)
    w, h = first.size
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
         "-preset", "medium", args.out],
        stdin=subprocess.PIPE,
    )
    try:
        for i in range(start, end):
            frame = first if i == start else scene.frame_at(i / fps)
            proc.stdin.write(frame.tobytes())
            if (i - start) % (fps * 5) == 0:
                print(f"  frame {i}/{end}", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        print("ffmpeg fail", file=sys.stderr)
        return proc.returncode
    print(f"done -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Flicker / garbage-frame check for a finished MP4 (added 2026-12-03 after the Juliane Short came out choppy).

  python 10_research_tools\\glitch_check.py <video.mp4>

A glitch frame differs strongly from BOTH neighbours while the two neighbours agree with each other
(a 1-2 frame flash of garbage / tiled image / jump). Hard cuts and real flashes are fine (a cut changes
for good, so the neighbours do not agree). Must print "glitch frames: 0" before a video is saved.
Needs ffmpeg on PATH (call env.bat first) and numpy.
"""
import subprocess
import sys

import numpy as np

W, H = 90, 160


def glitches(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={W}:{H}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
    bad = []
    for i in range(1, len(v) - 1):
        a, b, c = np.abs(v[i] - v[i - 1]).mean(), np.abs(v[i] - v[i + 1]).mean(), np.abs(v[i - 1] - v[i + 1]).mean()
        if min(a, b) > 12 and min(a, b) > 2.5 * c:
            bad.append(i)
    return len(v), bad


if __name__ == "__main__":
    n, bad = glitches(sys.argv[1])
    print(f"{n} frames; glitch frames: {len(bad)}")
    if bad:
        print("at frames:", bad[:200], "(seconds:", [round(i / 30, 2) for i in bad[:40]], ")")
        sys.exit(1)
    print("OK")

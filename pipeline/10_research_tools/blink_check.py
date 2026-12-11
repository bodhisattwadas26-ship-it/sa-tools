"""Blink / disturbance check for a finished MP4 (user rule 2026-12-11: every render, before upload).
  python blink_check.py video.mp4 --seams 300        (Kaggle: chunk every 300 frames)
  python blink_check.py video.mp4 --parts 20         (gh-render: 20 equal parts)
Flags: black frames, frozen stretches >= 0.5 s (except the last 2 s end card), and a jump at a render-chunk seam
(diff into the seam frame much larger than the frames around it). glitch_check.py covers 1-2 frame flashes.
Prints BLINK_OK or BLINK_FAIL lines; exit 1 on fail."""
import re, subprocess, sys
import numpy as np

path, mode, k = sys.argv[1], sys.argv[2], int(sys.argv[3])
W, H = 180, 320
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                     capture_output=True, check=True).stdout
v = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)
n = len(v); dur = n / 30
d = np.array([0.0] + [np.abs(v[i] - v[i - 1]).mean() for i in range(1, n)])  # d[i] = change into frame i
seams = range(k, n, k) if mode == "--seams" else [n * i // k for i in range(1, k)]
fails = []
med = np.median(d[1:])
for s in seams:
    around = np.median(np.r_[d[max(1, s - 5):s], d[s + 1:s + 6]])
    if d[s] > max(3 * around, 2 * med, 4): fails.append(f"seam jump at frame {s} ({s/30:.2f}s): {d[s]:.1f} vs {around:.1f}")
log = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-an", "-vf", "blackdetect=d=0.03:pix_th=0.05,freezedetect=n=0.001:d=0.5",
                      "-f", "null", "-"], capture_output=True, text=True).stderr
fails += [f"black frames at {m}s" for m in re.findall(r"black_start:([\d.]+)", log)]
fails += [f"frozen from {t}s" for t in re.findall(r"freeze_start: ([\d.]+)", log) if float(t) < dur - 2]
print(f"{n} frames, {len(list(seams))} seams checked")
for f in fails: print("BLINK_FAIL", f)
print("BLINK_OK" if not fails else f"BLINK_FAIL total {len(fails)}"); sys.exit(1 if fails else 0)

"""Pacing check with PySceneDetect + OpenCV (free, local).

Measures how "edited" a vertical video feels: hard cuts, average shot length,
cuts in the first 3 s, and STATIC stretches (seconds where almost nothing on
screen moves - the moments viewers swipe away).

Run after `call env.bat && set PYTHONUTF8=1`:

  A) Our own render (QA before saving the final MP4):
       python 10_research_tools\\pacing.py file work\\<slug>\\out\\final.mp4

  B) Benchmark: the top outlier Shorts found by research.py scan
     (downloads them small into a temp folder, measures, deletes them):
       python 10_research_tools\\pacing.py bench --out work\\<slug> --top 5
     -> appends section D to work\\<slug>\\RESEARCH.md

Rules of thumb for our cartoon-3D style (gliding cameras count as motion):
  - no static stretch longer than ~2.5 s anywhere, and none in the first 5 s
  - a visual change (cut, camera move, punch-in, text pop) for every spoken line
  - cuts/sec may be lower than live-action benchmarks, motion must not be
"""
import argparse
import glob
import json
import os
import shutil
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

STATIC_THR = 1.2      # mean abs pixel diff (0-255, 160 px wide gray) below this = "static"
STATIC_MIN_S = 2.5    # report static stretches at least this long


def cuts(path):
    from scenedetect import AdaptiveDetector, detect
    scenes = detect(path, AdaptiveDetector(), show_progress=False)
    def sec(tc):
        v = getattr(tc, "seconds", None)
        return float(v) if v is not None else tc.get_seconds()
    return [sec(s[0]) for s in scenes[1:]]


def motion(path, fps_sample=10):
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    step = max(int(round(fps / fps_sample)), 1)
    prev, series, i = None, [], 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if i % step == 0:
            ok, fr = cap.retrieve()
            if not ok:
                break
            h, w = fr.shape[:2]
            g = cv2.cvtColor(cv2.resize(fr, (160, int(160 * h / w))), cv2.COLOR_BGR2GRAY).astype(np.float32)
            if prev is not None:
                series.append((i / fps, float(np.mean(np.abs(g - prev)))))
            prev = g
        i += 1
    cap.release()
    return series, (n / fps if n else (series[-1][0] if series else 0))


def static_stretches(series):
    out, start = [], None
    for t, m in series + [(1e9, 1e9)]:
        if m < STATIC_THR:
            start = t if start is None else start
        else:
            if start is not None and t - start >= STATIC_MIN_S and t < 1e9:
                out.append((round(start, 1), round(t, 1)))
            elif start is not None and t >= 1e9 and series and series[-1][0] - start >= STATIC_MIN_S:
                out.append((round(start, 1), round(series[-1][0], 1)))
            start = None
    return out


def analyse(path):
    c = cuts(path)
    series, dur = motion(path)
    shots = [b - a for a, b in zip([0] + c, c + [dur])] if dur else []
    mot = [m for _, m in series]
    first3 = [m for t, m in series if t <= 3]
    return {
        "file": os.path.basename(path),
        "duration": round(dur, 1),
        "cuts": len(c),
        "cuts_per_10s": round(10 * len(c) / dur, 2) if dur else None,
        "avg_shot_s": round(sum(shots) / len(shots), 2) if shots else None,
        "longest_shot_s": round(max(shots), 1) if shots else None,
        "cuts_first_3s": sum(1 for t in c if t <= 3),
        "motion_avg": round(sum(mot) / len(mot), 2) if mot else None,
        "motion_first_3s": round(sum(first3) / len(first3), 2) if first3 else None,
        "static_stretches": static_stretches(series),
        "cut_times": [round(t, 2) for t in c],
    }


def print_report(r):
    print(json.dumps({k: v for k, v in r.items() if k != "cut_times"}, ensure_ascii=False, indent=1))
    bad = [s for s in r["static_stretches"]]
    early = [s for s in bad if s[0] < 5]
    if early:
        print(f"FAIL: static stretch in the first 5 s: {early}")
    elif bad:
        print(f"WARN: static stretches (add a camera move / punch-in / text pop): {bad}")
    else:
        print("OK: no static stretch >= 2.5 s")


def cmd_file(a):
    print_report(analyse(a.path))


def cmd_bench(a):
    import yt_dlp
    with open(os.path.join(a.out, "research.json"), encoding="utf-8") as f:
        data = json.load(f)
    ids = [n["id"] for n in data.get("niche", [])][: a.top]
    tmp = os.path.join(a.out, "_pacing_tmp")
    os.makedirs(tmp, exist_ok=True)
    rows = []
    try:
        opts = {"quiet": True, "no_warnings": True, "ignoreerrors": True,
                "format": "bv*[height<=480][ext=mp4]/bv*[height<=480]/b[height<=480]/worst",
                "outtmpl": os.path.join(tmp, "%(id)s.%(ext)s"),
                "js_runtimes": {"node": {}, "deno": {}}}
        with yt_dlp.YoutubeDL(opts) as y:
            y.download([f"https://www.youtube.com/shorts/{i}" for i in ids])
        for p in sorted(glob.glob(os.path.join(tmp, "*"))):
            try:
                r = analyse(p)
                r["id"] = os.path.splitext(os.path.basename(p))[0]
                rows.append(r)
            except Exception as e:  # noqa: BLE001
                print(f"  ! {p}: {e}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # never keep downloaded videos
    data["pacing_bench"] = rows
    with open(os.path.join(a.out, "research.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

    def med(key):
        v = sorted(r[key] for r in rows if r.get(key) is not None)
        return v[len(v) // 2] if v else None

    md = ["## D. Pacing benchmark of the top outliers (PySceneDetect)", "",
          "| cuts/10s | avg shot s | cuts in 0-3 s | motion avg | motion 0-3 s | static >=2.5 s | id |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['cuts_per_10s']} | {r['avg_shot_s']} | {r['cuts_first_3s']} | {r['motion_avg']} | "
                  f"{r['motion_first_3s']} | {len(r['static_stretches'])} | {r['id']} |")
    md += ["", f"Medians: cuts/10s {med('cuts_per_10s')}, avg shot {med('avg_shot_s')} s, "
           f"motion {med('motion_avg')}, motion in first 3 s {med('motion_first_3s')}.",
           "Target for our render: motion in the first 3 s at least this median; a visual change "
           "per spoken line; zero static stretches.", ""]
    with open(os.path.join(a.out, "RESEARCH.md"), "a", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("file")
    f.add_argument("path")
    b = sub.add_parser("bench")
    b.add_argument("--out", required=True)
    b.add_argument("--top", type=int, default=5)
    a = ap.parse_args()
    {"file": cmd_file, "bench": cmd_bench}[a.cmd](a)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""retention_csv.py - cloud stand-in for the Studio retention export: our last N Shorts' retention curves from
the YouTube Analytics API -> <out>/<n>.csv (seconds, % still watching) + <out>/<n>.txt = yt-retention's report.

    python cloud/retention_csv.py <out dir> [N=3]      (cwd = tools repo root; needs YT_* env like report.py)
<out>/index.txt maps n -> video id + title (private repo only; the public log prints counts only).
"""
import datetime as dt, os, subprocess, sys

sys.path.insert(0, os.getcwd())
import report  # noqa: E402  (access_token, recent_videos, analytics)

out, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3
os.makedirs(out, exist_ok=True)
auth = report.access_token()
_, vids = report.recent_videos(auth)
end = dt.date.today()
start = (end - dt.timedelta(days=90)).isoformat()
index, done = [], 0
for v in vids:
    if done >= n:
        break
    rows = report.analytics(auth, start, end.isoformat(), metrics="audienceWatchRatio",
                            dimensions="elapsedVideoTimeRatio", filters=f"video=={v['id']}").get("rows", [])
    if len(rows) < 8:
        continue  # too new / too few views for a curve
    done += 1
    secs = v["secs"] or 60
    with open(f"{out}/{done}.csv", "w") as f:
        f.writelines(f"{r[0] * secs:.2f},{r[1] * 100:.2f}\n" for r in rows)
    rep = subprocess.run([sys.executable, "pipeline/6_youtube_agent_skill/skills/yt-retention/retention.py",
                          f"{out}/{done}.csv"], capture_output=True, text=True)
    open(f"{out}/{done}.txt", "w").write(rep.stdout + rep.stderr)
    index.append(f"{done} {v['id']} {secs}s {v['title']}")
open(f"{out}/index.txt", "w").write("\n".join(index) + "\n")
print(f"retention curves: {done}")

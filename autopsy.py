"""72-hour autopsy + DOUBLE DOWN flag for OUR Shorts (idea from the old Rewired Mind autopilot, 2026-12-09).

Daily, after `snapshot.py own`:
- data/milestones.csv (PERMANENT, never pruned): each video's views/likes/comments at ~48 h and ~72 h old,
  taken from the daily snapshot closest to that age (within +-12 h).
- reports/autopsy.md:
  DOUBLE DOWN: a video whose 48 h views are >= 3x the median of our last 8 videos -> the next 2 videos reuse
  its hook type / struggle / structure with a NEW story (never the same lines).
  AUTOPSY: every video that reached 72 h in the last 10 days, against the median of our last 8: below median
  -> the stage where it lost viewers + one caution for the next video; above -> what worked.
- `python autopsy.py weekly` (Mondays) appends one block to reports/history.md, the permanent weekly summary
  (survives the 30-day deletion of data/ and dated reports).
Small-data rule: a video under 100 views is only noted, never judged and never part of a median.
"""
import csv
import datetime as dt
import os
import statistics
import sys

MILESTONES = "data/milestones.csv"
FIELDS = ["video_id", "title", "published", "secs", "h48_views", "h72_views", "h72_likes", "h72_comments"]
TOL_H = 12
LAST_N = 8          # median of our last 8 judged videos (old system's rule)
MEDIAN_SMALL = 4    # fewer judged videos than this -> the median is marked small
DOUBLE_X = 3        # 48 h views >= 3x median -> double down
MIN_VIEWS = 100     # small-data rule
RECENT_D = 10       # autopsies listed for videos that turned 72 h in the last 10 days


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def snap_time(day):  # daily snapshots run ~22:07 IST
    return dt.datetime.fromisoformat(day + "T16:30:00+00:00")


def milestones(rows, old):
    """Merge new 48 h / 72 h readings into the permanent milestone table (old readings are never overwritten)."""
    out = {r["video_id"]: dict(r) for r in old}
    for r in rows:
        m = out.setdefault(r["video_id"], {k: "" for k in FIELDS} | {"video_id": r["video_id"]})
        m.update(title=r["title"], published=r["published"], secs=r["secs"])
        age = (snap_time(r["date"]) - ts(r["published"])).total_seconds() / 3600
        for h, keys in ((48, ("h48_views",)), (72, ("h72_views", "h72_likes", "h72_comments"))):
            best = m.get(f"_d{h}")
            if abs(age - h) <= TOL_H and (not m[keys[0]] or (best is not None and abs(age - h) < best)):
                m[f"_d{h}"] = abs(age - h)
                m[keys[0]] = r["views"]
                if h == 72:
                    m["h72_likes"], m["h72_comments"] = r["likes"], r["comments"]
    return [{k: m[k] for k in FIELDS} for m in out.values()]


def backfill(ms, today):
    """Videos that missed a daily snapshot near 48/72 h (e.g. before daily own snapshots began) get those numbers
    from the Analytics API's daily views: day 0-1 = 48 h, day 0-2 = 72 h (Analytics days are Pacific time, so this
    is approximate, but the same for every video). Needs auth; skipped silently without it."""
    todo = [m for m in ms if (not m["h48_views"] or not m["h72_views"])
            and ts(m["published"]).date() <= today - dt.timedelta(days=5)]
    if not todo or not os.environ.get("YT_REFRESH_TOKEN"):
        return
    import report
    auth = report.access_token()
    for m in todo:
        start = ts(m["published"]).date()
        try:
            rows = report.analytics(auth, start.isoformat(), (start + dt.timedelta(days=2)).isoformat(),
                                    metrics="views,likes,comments", dimensions="day",
                                    filters=f"video=={m['video_id']}", sort="day").get("rows", [])
        except Exception as exc:
            print(f"backfill {m['video_id']} failed: {str(exc)[:120]}")
            continue
        if len(rows) < 3:
            continue
        cum = lambda i, k: sum(int(r[k]) for r in rows[:i])
        if not m["h48_views"]:
            m["h48_views"] = str(cum(2, 1))
        if not m["h72_views"]:
            m.update(h72_views=str(cum(3, 1)), h72_likes=str(cum(3, 2)), h72_comments=str(cum(3, 3)))


def judged(ms, key):
    return sorted([m for m in ms if m[key] and int(m[key]) >= MIN_VIEWS], key=lambda m: m["published"])


def median_before(ms, key, m):
    prev = [int(x[key]) for x in judged(ms, key) if x["published"] < m["published"]][-LAST_N:]
    return (statistics.median(prev), len(prev)) if prev else (None, 0)


def per_1k(n, views):
    return round(int(n or 0) * 1000 / views, 1) if views else 0


def retention_note(vid, secs):
    """Curve shape + line at the cliff from the Analytics API; '' when no auth/data (data lags 24-48 h)."""
    if not os.environ.get("YT_REFRESH_TOKEN"):
        return ""
    try:
        import report
        auth = report.access_token()
        end = dt.date.today().isoformat()
        r = report.retention(auth, {"id": vid, "secs": int(secs or 60)}, "2026-01-01", end)
        if not r:
            return ""
        label, detail, cliff = r["shape"]
        note = f"retention {label} ({detail}), end {r['end']:.2f}"
        if cliff is not None:
            note += f"; {report.script_note(vid, [cliff])}"
        return note
    except Exception as exc:  # never let the autopsy fail because of Analytics
        return f"retention unavailable ({str(exc)[:80]})"


def stage(views, med, likes_1k, med_likes_1k, ret):
    """Viewer-journey stage that lost the video (old system's rule 35 D, adapted to what the API shows)."""
    if "hook leak" in ret:
        return "CLICK->STAY (first 3 s)", "frame 0 = the event already happening + the number/stakes in the first line"
    if "cliff" in ret:
        return "STAY->FINISH (one moment)", "replace the beat at that second with a re-hook (new question + visual change)"
    if med and views < 0.5 * med and "slide" in ret:
        return "IMPRESSIONS->VIEW (feed did not push it)", "stronger first frame + title promise; check topic type vs winners"
    if med_likes_1k and likes_1k < 0.7 * med_likes_1k:
        return "FINISH->ACT (few likes)", "clearer payoff + side-taking dilemma before the end"
    return "REACH (unclear)", "compare its topic type and upload hour with our median videos"


def autopsy_lines(ms, today, ret_fn=retention_note):
    out, dd = [], []
    for m in judged(ms, "h48_views"):
        med, n = median_before(ms, "h48_views", m)
        if med and n >= 3 and int(m["h48_views"]) >= DOUBLE_X * med and ts(m["published"]).date() >= today - dt.timedelta(days=RECENT_D):
            dd.append(f"- DOUBLE DOWN: '{m['title'][:50]}' ({m['video_id']}) {m['h48_views']} views at 48 h = "
                      f"{int(m['h48_views']) / med:.1f}x our median ({med:.0f}, n {n}). Next 2 videos: same hook type, "
                      "same kind of struggle/structure, a NEW story and new lines.")
    for m in sorted([m for m in ms if m["h72_views"]], key=lambda m: m["published"], reverse=True):
        if ts(m["published"]).date() < today - dt.timedelta(days=RECENT_D + 3):
            continue
        views = int(m["h72_views"])
        if views < MIN_VIEWS:
            out.append(f"- NOTED ONLY: '{m['title'][:50]}' {views} views at 72 h (< {MIN_VIEWS}, too small to judge).")
            continue
        med, n = median_before(ms, "h72_views", m)
        lk = per_1k(m["h72_likes"], views)
        prev = [x for x in judged(ms, "h72_views") if x["published"] < m["published"]][-LAST_N:]
        med_lk = statistics.median(per_1k(x["h72_likes"], int(x["h72_views"])) for x in prev) if prev else None
        small = " (median_small)" if n < MEDIAN_SMALL else ""
        if med is None:
            out.append(f"- FIRST: '{m['title'][:50]}' ({m['video_id']}): {views} views at 72 h, likes/1K {lk} "
                       "(no earlier video to compare).")
            continue
        ret = ret_fn(m["video_id"], m["secs"])
        head = f"'{m['title'][:50]}' ({m['video_id']}): {views} views at 72 h vs median {med:.0f}{small}, likes/1K {lk}"
        if views < med:
            st, caution = stage(views, med, lk, med_lk, ret)
            out.append(f"- BELOW: {head}. Lost at: {st}. {ret + '. ' if ret else ''}Caution for the next video: {caution}.")
        else:
            out.append(f"- ABOVE: {head}. {ret + '. ' if ret else ''}What worked: keep its hook type, pacing and payoff timing "
                       "(process only, never its story or lines).")
    return dd, out


def write_report(ms, today):
    dd, rows = autopsy_lines(ms, today)
    lines = [f"# 72 h autopsy + DOUBLE DOWN ({today})",
             f"Median = our last {LAST_N} videos with >= {MIN_VIEWS} views at the same age. "
             "The next video reads every caution and DOUBLE DOWN line below.", "", "## DOUBLE DOWN"]
    lines += dd or ["- none (no video at >= 3x our 48 h median)"]
    lines += ["", "## Autopsies (videos that reached 72 h recently)"] + (rows or ["- none yet"])
    open("reports/autopsy.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def weekly_history(ms, today):
    """Append this week's block to reports/history.md (permanent, never pruned)."""
    week = today - dt.timedelta(days=7)
    new = sorted([m for m in ms if week < ts(m["published"]).date() <= today], key=lambda m: m["published"])
    j = judged(ms, "h72_views")[-LAST_N:]
    med = statistics.median(int(m["h72_views"]) for m in j) if j else 0
    block = [f"\n## Week ending {today}", f"- Median views at 72 h, last {len(j)} judged videos: {med:.0f}"]
    for m in new:
        v72 = m["h72_views"] or "n/a"
        block.append(f"- {m['published'][:10]} '{m['title'][:60]}' 48 h {m['h48_views'] or 'n/a'}, 72 h {v72}")
    if not new:
        block.append("- no new video this week")
    for name, title in (("autopsy.md", "Autopsy"), ("LEARNINGS.md", "Learnings")):
        p = os.path.join("reports", name)
        if os.path.exists(p):
            keep = [l for l in open(p, encoding="utf-8").read().splitlines() if l.startswith("- ") and "none" not in l][:3]
            block += [f"- {title}: {l[2:][:200]}" for l in keep]
    path = "reports/history.md"
    if not os.path.exists(path):
        open(path, "w", encoding="utf-8").write("# Permanent weekly history (never deleted)\n")
    if f"## Week ending {today}" in open(path, encoding="utf-8").read():
        return  # re-run the same day: keep one block
    open(path, "a", encoding="utf-8").write("\n".join(block) + "\n")


def main(mode):
    rows = list(csv.DictReader(open("data/own.csv", encoding="utf-8")))
    old = list(csv.DictReader(open(MILESTONES, encoding="utf-8"))) if os.path.exists(MILESTONES) else []
    today = dt.date.today()
    ms = milestones(rows, old)
    backfill(ms, today)
    with open(MILESTONES, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(sorted(ms, key=lambda m: m["published"]))
    write_report(ms, today)
    if mode == "weekly":
        weekly_history(ms, today)


def _selfcheck():
    def snap(vid, pub, day, views, likes="0"):
        return {"video_id": vid, "title": vid, "published": pub, "secs": "50", "date": day,
                "views": str(views), "likes": likes, "comments": "0"}
    rows = []
    for i, base in enumerate((200, 300, 400)):  # three normal videos, 1 day apart
        pub = f"2026-01-0{1 + i}T13:00:00Z"
        rows += [snap(f"v{i}", pub, f"2026-01-0{3 + i}", base, "10"), snap(f"v{i}", pub, f"2026-01-0{4 + i}", base + 50, "10")]
    rows += [snap("hit", "2026-01-05T13:00:00Z", "2026-01-07", 2000, "40"),  # 48 h: 2000 vs median 300 -> double down
             snap("hit", "2026-01-05T13:00:00Z", "2026-01-08", 2500, "40"),
             snap("tiny", "2026-01-05T14:00:00Z", "2026-01-08", 20)]
    ms = milestones(rows, [])
    by = {m["video_id"]: m for m in ms}
    assert by["v0"]["h48_views"] == "200" and by["v0"]["h72_views"] == "250", by["v0"]
    dd, out = autopsy_lines(ms, dt.date(2026, 1, 9), ret_fn=lambda v, s: "retention slide (-20 pts)")
    assert len(dd) == 1 and "hit" in dd[0], dd
    assert any(l.startswith("- NOTED ONLY: 'tiny'") for l in out), out
    assert any(l.startswith("- ABOVE: 'hit'") for l in out), out
    assert any(l.startswith("- FIRST: 'v0'") for l in out), out
    assert milestones(rows, ms) == ms  # re-run keeps the first readings


if __name__ == "__main__":
    _selfcheck()
    main(sys.argv[1] if len(sys.argv) > 1 else "daily")

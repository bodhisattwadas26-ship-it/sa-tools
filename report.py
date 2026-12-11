"""Weekly STICK MAN STORY report: own-channel analytics + competitor outliers.

Writes reports/latest.md (short, so Claude reads only a few lines) and a dated copy.
Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (read-only OAuth; also used for public competitor data).
"""
import collections
import datetime as dt
import json
import os
import re
import statistics
import sys

import requests

DATA = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
OUTLIER_X = 5  # flag videos at >= 5x the channel's median views
RETENTION_POINTS = (0.25, 0.5, 0.75, 1.0)
HOOK_SECONDS = 3
HOOK_LEAK = 0.25   # >= 25 points of audience lost in the first 3 s = the opening line/visual leaks
CLIFF = 0.08       # >= 8 points lost within a 2 s window after the hook...
CLIFF_SHARE = 0.3  # ...and that window is >= 30% of all post-hook loss = one moment, not a slow slide
SCRIPTS = "scripts"  # scripts/<video_id>.json committed by the laptop pipeline (format in README)


def iso_seconds(d):
    """'PT1M5S' -> 65."""
    m = re.fullmatch(r"P(?:\d+D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    h, mi, se = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return h * 3600 + mi * 60 + se


def access_token():
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"],
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def get(url, auth, **params):
    r = requests.get(url, params=params, headers={"Authorization": f"Bearer {auth}"}, timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f"{url} {r.status_code}: {r.text[:300]}")
    return r.json()


def recent_videos(auth, channel_id=None, n=30):
    """Last n uploads of a channel (or the signed-in channel) with stats."""
    q = {"mine": "true"} if channel_id is None else {"id": channel_id}
    ch = get(f"{DATA}/channels", auth, part="snippet,contentDetails,statistics", **q)["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    items = get(f"{DATA}/playlistItems", auth, part="contentDetails", playlistId=uploads,
                maxResults=min(n, 50))["items"]
    ids = ",".join(i["contentDetails"]["videoId"] for i in items)
    vids = get(f"{DATA}/videos", auth, part="snippet,statistics,contentDetails", id=ids)["items"] if ids else []
    now = dt.datetime.now(dt.timezone.utc)
    out = []
    for v in vids:
        pub = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        views = int(v["statistics"].get("viewCount", 0))
        age = max((now - pub).total_seconds() / 86400, 0.1)
        st = v["statistics"]
        out.append({"id": v["id"], "title": v["snippet"]["title"][:70], "views": views,
                    "desc": v["snippet"].get("description", "")[:500],
                    "likes": int(st.get("likeCount", 0)), "comments": int(st.get("commentCount", 0)),
                    "published": v["snippet"]["publishedAt"],
                    "age_d": age, "per_day": views / age,
                    "secs": iso_seconds(v["contentDetails"].get("duration"))})
    return ch, out


def outliers(vids):
    if not vids:
        return 0, []
    med = statistics.median(v["views"] for v in vids) or 1
    hits = [v for v in vids if v["views"] >= OUTLIER_X * med]
    return med, sorted(hits, key=lambda v: -v["views"])


def analytics(auth, start, end, **q):
    return get(ANALYTICS, auth, ids="channel==MINE", startDate=start, endDate=end, **q)


def curve_shape(rows, secs):
    """Classify a retention curve [(elapsedRatio, watchRatio), ...] the way a retention audit reads it:
    hook leak (big loss in the first 3 s), cliff (sudden drop at one second) or slide (gradual).
    Returns (label, detail, cliff_second or None). Thresholds are fixed constants, so results are reproducible."""
    secs = secs or 60
    at = lambda t: min(rows, key=lambda r: abs(r[0] * secs - t))[1]
    start = max(r[1] for r in rows if r[0] * secs <= 1 or r is rows[0])  # replays can push the start above 1
    hook_loss = start - at(HOOK_SECONDS)
    after = [r for r in rows if r[0] * secs >= HOOK_SECONDS]
    total = (after[0][1] - after[-1][1]) if after else 0
    best, cliff_s = 0, None
    for i, (x, y) in enumerate(after):  # loss inside each 2 s window after the hook
        j = max(k for k in range(i, len(after)) if (after[k][0] - x) * secs <= 2)
        if y - after[j][1] > best:
            best, cliff_s = y - after[j][1], round(x * secs)
    parts = []
    if hook_loss >= HOOK_LEAK:
        parts.append(("hook leak", f"-{hook_loss*100:.0f} pts in first {HOOK_SECONDS}s"))
    if best >= CLIFF and total > 0 and best / total >= CLIFF_SHARE:
        parts.append(("cliff", f"-{best*100:.0f} pts at {cliff_s}s"))
    else:
        cliff_s = None
    if not parts:
        parts.append(("slide", f"-{total*100:.0f} pts spread after {HOOK_SECONDS}s"))
    return " + ".join(p[0] for p in parts), "; ".join(p[1] for p in parts), cliff_s


def script_lines(vid):
    """Timed script lines for one of our videos, or None if the pipeline has not committed them."""
    path = os.path.join(SCRIPTS, f"{vid}.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return sorted(data["lines"], key=lambda l: l["start"])


def line_at(lines, t):
    """Script line playing at second t (the last line that started at or before t)."""
    if not lines:
        return None
    hit = [l for l in lines if l["start"] <= t + 0.25] or lines[:1]
    return hit[-1]["text"]


def script_note(vid, seconds):
    """'9s: "line"' for each second, or a pointer to the missing file."""
    lines = script_lines(vid)
    if lines is None:
        return f"no script timing (add {SCRIPTS}/{vid}.json)"
    return " | ".join(f'{t}s: "{line_at(lines, t)[:60]}"' for t in seconds)


def prune_scripts(by_id):
    """30-day rule for scripts/: drop timing files of videos older than 30 days or no longer in the last 30 uploads."""
    if not os.path.isdir(SCRIPTS):
        return
    for name in os.listdir(SCRIPTS):
        vid = name[:-5]
        if name.endswith(".json") and (vid not in by_id or by_id[vid]["age_d"] > 30):
            os.remove(os.path.join(SCRIPTS, name))


def retention(auth, v, start, end):
    """Hook hold at 3 s, checkpoints, and the biggest drop (in seconds) for one video."""
    rows = analytics(auth, start, end, metrics="audienceWatchRatio",
                     dimensions="elapsedVideoTimeRatio", filters=f"video=={v['id']}").get("rows", [])
    if not rows:
        return None
    at = lambda p: min(rows, key=lambda r: abs(r[0] - p))[1]
    secs = v["secs"] or 60
    hook = at(HOOK_SECONDS / secs)
    drops = [(rows[i - 1][1] - rows[i][1], rows[i][0]) for i in range(2, len(rows))]
    size, where = max(drops) if drops else (0, 0)
    steps = [(rows[i][1] - rows[i - 1][1], round(rows[i][0] * secs)) for i in range(2, len(rows))]
    return {"hook": hook, "pts": {p: at(p) for p in RETENTION_POINTS},
            "drop": size, "drop_s": where * secs, "end": rows[-1][1],
            "rises": sorted([x for x in steps if x[0] >= 0.02], reverse=True)[:2],  # replays / pulled back in
            "falls": sorted([x for x in steps if x[0] <= -0.04])[:2],  # viewers leaving
            "shape": curve_shape(rows, secs)}


def learnings_file(auth, vids, start, e):
    """reports/own-learnings.md: which second of each of our videos pulls viewers in or loses them.
    The video pipeline reads it and maps the seconds to that video's script lines before writing a new one."""
    out = [f"# What holds / loses OUR viewers ({start} to {e})",
           "Per video: + = retention rose (replays, pulled back in), - = viewers left. Map seconds to the script.", ""]
    buckets, shapes = collections.Counter(), collections.Counter()
    for v in sorted(vids, key=lambda v: v["age_d"]):
        if v["age_d"] > 30:
            continue
        r = retention(auth, v, start, e)
        if not r:
            continue
        rise = ", ".join(f"+{d*100:.0f}% at {t}s" for d, t in r["rises"]) or "none"
        fall = ", ".join(f"{d*100:.0f}% at {t}s" for d, t in r["falls"]) or "none"
        buckets.update(f"{5*(t//5)}-{5*(t//5)+5}s" for _, t in r["falls"])
        label, detail, cliff_s = r["shape"]
        shapes[label] += 1
        drops = sorted({t for _, t in r["falls"]} | ({cliff_s} if cliff_s is not None else set()))
        out.append(f"- {v['title'][:50]} ({v['secs']}s, {v['views']} views, end {r['end']:.2f}): "
                   f"**{label}** ({detail}) | holds/pulls in: {rise} | loses: {fall}"
                   + (f"\n  - lines at drops: {script_note(v['id'], drops)}" if drops else ""))
    if shapes:  # hook leak -> fix first line/visual; cliff -> fix that line; slide -> tighten pacing overall
        out.append("\nCurve shapes: " + ", ".join(f"{k} {n}" for k, n in shapes.most_common()) +
                   " (hook leak = rewrite opening; cliff = fix the line at that second; slide = faster pacing)")
    if buckets:
        out.append("\nWhere our videos usually lose people: " +
                   ", ".join(f"{b} ({n} videos)" for b, n in buckets.most_common(3)))
    os.makedirs("reports", exist_ok=True)
    open("reports/own-learnings.md", "w", encoding="utf-8").write("\n".join(out) + "\n")


def video_type(title):
    # Pipeline rule (GENERATE_STORY.md item 8): what-if titles start with "Agar", true stories never do.
    return "WHAT-IF" if re.match(r"\s*(agar|what if)\b", title, re.I) else "TRUE"


def type_section(lines, rows, by_id):
    """TRUE story vs WHAT-IF, from the 30-day per-video rows already fetched (no extra API calls)."""
    g = {}
    for vid, views, engaged, avgp, *_ in rows:
        t = video_type(by_id.get(vid, {"title": ""})["title"])
        n, v, e, a = g.get(t, (0, 0, 0, 0))
        g[t] = (n + 1, v + views, e + engaged, a + avgp)
    lines.append("\nTRUE story vs WHAT-IF (30d, by title: WHAT-IF = starts with 'Agar'):")
    lines.append("| type | videos | views/video | stayed% | avg% |")
    lines.append("|---|---|---|---|---|")
    for t in ("TRUE", "WHAT-IF"):
        n, v, e, a = g.get(t, (0, 0, 0, 0))
        lines.append(f"| {t} | {n} | {v // max(n, 1)} | {100 * e / max(v, 1):.0f} | {a / max(n, 1):.0f} |")


def own_section(lines, end, auth):
    start = (end - dt.timedelta(days=30)).isoformat()
    e = end.isoformat()
    ch, vids = recent_videos(auth)
    by_id = {v["id"]: v for v in vids}
    prune_scripts(by_id)
    s = ch["statistics"]
    lines.append(f"## Own channel: {ch['snippet']['title']} — {s.get('subscriberCount')} subs, "
                 f"{s.get('viewCount')} total views")

    rep = analytics(auth, start, e, dimensions="video", sort="-views", maxResults=50,
                    metrics="views,engagedViews,averageViewPercentage,averageViewDuration,"
                            "subscribersGained,likes,shares,comments")
    lines.append("\nTop videos, last 30 days. stayed% = engaged views / views (rest swiped away);"
                 " avg% >100 means people looped it.")
    lines.append("| video | len | views | stayed% | avg% | avg s | subs | likes | shares | comments |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    rows = rep.get("rows", [])
    for vid, views, engaged, avgp, avgd, subs, likes, shares, comm in rows[:10]:
        v = by_id.get(vid, {"title": vid, "secs": 0})
        lines.append(f"| {v['title'][:40]} | {v['secs']}s | {views} | {100*engaged/max(views,1):.0f} | "
                     f"{avgp:.0f} | {avgd} | {subs} | {likes} | {shares} | {comm} |")

    type_section(lines, rows, by_id)

    lines.append(f"\nRetention, 6 newest uploads (1.00 = everyone still watching; hook = at {HOOK_SECONDS}s, >1 = people replayed the start):")
    rets = {}
    for v in sorted(vids, key=lambda v: v["age_d"])[:6]:
        r = retention(auth, v, start, e)
        if not r:
            lines.append(f"- {v['title'][:45]}: no retention data yet")
            continue
        rets[v["id"]] = r
        pts = " ".join(f"{int(p*100)}%:{x:.2f}" for p, x in r["pts"].items())
        lines.append(f"- {v['title'][:45]} ({v['secs']}s, {v['views']} views): hook {r['hook']:.2f} | {pts}"
                     f" | biggest drop -{r['drop']:.2f} at {r['drop_s']:.0f}s | **{r['shape'][0]}** ({r['shape'][1]})")
        cliff_s = r["shape"][2]
        lines.append(f"  - line at drop: {script_note(v['id'], [cliff_s if cliff_s is not None else round(r['drop_s'])])}")

    learnings_file(auth, vids, start, e)

    for dim, label in (("country", "Countries"), ("deviceType", "Devices")):
        got = analytics(auth, start, e, metrics="views", dimensions=dim, sort="-views",
                        maxResults=5).get("rows", [])
        tot = sum(r[1] for r in got) or 1
        lines.append(f"\n{label} (30d): " + ", ".join(f"{r[0]} {100*r[1]/tot:.0f}%" for r in got))
    src = analytics(auth, start, e, metrics="views", dimensions="insightTrafficSourceType",
                    sort="-views").get("rows", [])
    tot = sum(r[1] for r in src) or 1
    lines.append("Traffic sources (30d): " + ", ".join(f"{r[0]} {100*r[1]/tot:.0f}%" for r in src[:5]))
    age = analytics(auth, start, e, metrics="viewerPercentage", dimensions="ageGroup,gender").get("rows", [])
    lines.append("Audience (signed-in viewers): " + ", ".join(
        f"{a.replace('age','')} {g[0]} {pct:.0f}%" for a, g, pct in sorted(age, key=lambda r: -r[2])[:5]))

    med, hits = outliers(vids)
    lines.append(f"\nOwn outliers (>= {OUTLIER_X}x median {med:.0f} views): " +
                 ("; ".join(f"{h['title']} {h['views']}" for h in hits[:5]) or "none"))

    # Plain-language signals for the next script (cheap rules, not advice from a model).
    tips = []
    if rows:  # stayed% is the real hook signal for Shorts (swipe-away vs watch)
        stay = sorted(rows, key=lambda r: r[2] / max(r[1], 1))
        name = lambda r: by_id.get(r[0], {"title": r[0]})["title"][:40]
        tips.append(f"Best hook (stayed%): '{name(stay[-1])}' {100*stay[-1][2]/max(stay[-1][1],1):.0f}% vs weakest "
                    f"'{name(stay[0])}' {100*stay[0][2]/max(stay[0][1],1):.0f}%: reuse the best one's first line style.")
        loop = max(rows, key=lambda r: r[3])
        tips.append(f"Most watched-through: '{name(loop)}' avg {loop[3]:.0f}% of its length.")
    for vid, r in rets.items():
        if r["drop"] >= 0.1:
            tips.append(f"'{by_id[vid]['title'][:40]}' loses {r['drop']*100:.0f}% of viewers around "
                        f"{r['drop_s']:.0f}s: check that script line.")
    lines.append("\nSignals for next video:\n" + "\n".join(f"- {t}" for t in tips[:6]))


def competitor_ids(kind=None):
    """All competitor IDs, or only kind="whatif" / kind="story" (lines tagged whatif in their comment)."""
    path = "competitors.txt"  # read from the working dir = private data repo checkout (never in the public repo)
    out = []
    for line in open(path, encoding="utf-8"):
        cid, _, note = line.partition("#")
        if cid.strip() and kind in (None, "whatif" if "whatif" in note else "story"):
            out.append(cid.strip())
    return out


def velocity_section(lines):
    """From daily snapshots: views on day 1 of new uploads, and 7-day gain leaders."""
    import csv
    hist = {}
    for path in ("data/own.csv", "data/competitors.csv"):
        if os.path.exists(path):
            for r in csv.DictReader(open(path, encoding="utf-8")):
                hist.setdefault(r["video_id"], []).append(r)
    if not hist:
        return
    today = dt.date.today()
    first_day, gain = [], []
    for snaps in hist.values():
        snaps.sort(key=lambda r: r["date"])
        last = snaps[-1]
        pub = dt.date.fromisoformat(last["published"][:10])
        d1 = next((r for r in snaps if (dt.date.fromisoformat(r["date"]) - pub).days == 1), None)
        if d1 and (today - pub).days <= 14:
            first_day.append((int(d1["views"]), last))
        week_ago = [r for r in snaps if (today - dt.date.fromisoformat(r["date"])).days >= 7]
        if week_ago:
            gain.append((int(last["views"]) - int(week_ago[-1]["views"]), last))
    lines.append("\n## Speed (from daily snapshots)")
    lines.append("Day-1 views of uploads from the last 14 days:")
    for v, r in sorted(first_day, key=lambda x: -x[0])[:8]:
        lines.append(f"- {v} | {r['channel'][:18]} | {r['secs']}s | {r['title'][:55]}")
    if gain:
        lines.append("Biggest 7-day gain:")
        for g, r in sorted(gain, key=lambda x: -x[0])[:6]:
            lines.append(f"- +{g} | {r['channel'][:18]} | {r['title'][:55]}")


def competitor_section(lines, auth):
    ids = competitor_ids()
    lines.append(f"\n## Competitor outliers (>= {OUTLIER_X}x their median, last 30 uploads)")
    for cid in ids:
        try:
            ch, vids = recent_videos(auth, channel_id=cid)
        except Exception as exc:  # one bad channel must not kill the report
            lines.append(f"- {cid}: error {exc}")
            continue
        med, hits = outliers(vids)
        name = ch["snippet"]["title"]
        lines.append(f"- **{name}** ({ch['statistics'].get('subscriberCount')} subs, median {med:.0f}):")
        for h in hits[:5]:
            lines.append(f"  - {h['views']} views ({h['views']/med:.0f}x, {h['per_day']:.0f}/day) "
                         f"{h['title']} https://youtu.be/{h['id']}")
        if not hits:
            top = max(vids, key=lambda v: v["per_day"], default=None)
            if top:
                lines.append(f"  - no outlier; fastest: {top['title']} {top['per_day']:.0f}/day")


def main():
    end = dt.date.today()
    lines = [f"# STICK MAN STORY weekly report — {end}"]
    auth = access_token()
    for name, run in (("own_section", lambda: own_section(lines, end, auth)),
                      ("competitor_section", lambda: competitor_section(lines, auth)),
                      ("velocity_section", lambda: velocity_section(lines))):
        try:
            run()
        except Exception as exc:
            lines.append(f"\n{name} failed: {exc}")
    text = "\n".join(lines) + "\n"
    os.makedirs("reports", exist_ok=True)
    cutoff = (end - dt.timedelta(days=30)).isoformat()
    for old in os.listdir("reports"):  # rolling 30-day window for dated reports too
        if old[:10] < cutoff and old[:4].isdigit():
            os.remove(os.path.join("reports", old))
    for name in ("latest.md", f"{end}.md"):
        with open(os.path.join("reports", name), "w", encoding="utf-8") as f:
            f.write(text)
    print(text)
    return 1 if "failed:" in text else 0


if __name__ == "__main__":
    sys.exit(main())

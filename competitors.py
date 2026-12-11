"""Daily deep competitor analysis -> reports/competitors.md (short, for Claude to read before a new video).

What the public API allows for other channels: views/likes/comments/length/upload time per video,
channel subscriber count (rounded by YouTube), and comments. Retention and per-video subs are private
to the owner, so "which part hooks" uses comment timestamps and "which video brings subs" uses the
daily subscriber jump on the day a video spiked (both proxies).
"""
import collections
import csv
import datetime as dt
import os
import re
import statistics

from report import DATA, access_token, competitor_ids, get, recent_videos

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
STORY = {  # title keywords -> story type (first match wins)
    "danger/disaster": r"almost|killed|disaster|crash|accident|deadly|danger|died|explod",
    "emotional/kindness": r"poor|heart|mother|father|kind|helped|emotional|touching|❤|sad|cried",
    "mystery/strange": r"myster|strange|secret|nobody knows|unsolved|weird|hidden",
    "engineering/how-it-works": r"bridge|railway|track|built|gap|design|tower|road|machine|why did they|how does",
    "history/war": r"\bwar\b|ww\d|ancient|king|soldier|history|army|\b1[5-9]\d\d\b",
    "trick/genius": r"trick|experiment|genius|smart|idea|hack|clever",
    "human body": r"body|brain|blood|dna|heart|skin|bone|surgery|human",
    "space/physics": r"space|gravity|planet|sun\b|moon|atom|earth|black hole|speed of light",
    "everyday tech": r"phone|camera|train|car\b|plane|lift|internet|ac\b|fridge",
}
HOOK = {  # title hook styles (several can match)
    "what-if": r"what if|kya hoga agar|agar .* (to|toh)",
    "question": r"\?|^(why|how|what|kya|kaise|kyun)\b",
    "superlative": r"\bmost\b|world'?s|biggest|never|only|first",
    "number": r"\b(?!3d\b)\d",  # skip "3D Animation"
    "emoji-shock": r"😱|🤯|😨",
}


OPENING = {  # opening-hook types, read from the hook line (several can match)
    "question": r"\?|^(why|how|what|kya|kaise|kyun|kabhi socha|have you)\b",
    "what-if": r"what if|kya hoga agar|\bagar\b|imagine|socho",
    "story in motion": r"^(he|she|they|a (man|woman|boy|girl|king)|one day|in \d{4}|ek (aadmi|din|ladka|ladki|raja)|\d{4} me)\b",
    "stakes/danger": r"almost|killed|died|deadly|disaster|crash|explod|danger|buried|stole|maut",
    "curiosity gap": r"\bbut\b|…|\.\.\.|what happened next|nobody|secret|lekin|par phir|until",
    "shock number": r"\b\d[\d,.]*\s*(feet|foot|km|m\b|crore|lakh|million|billion|%|years|people)",
    "superlative": r"\bmost\b|world'?s|biggest|first|only|never",
}


def hook_line(v):
    """Opening hook line + where it came from. Competitor transcripts/captions are not downloadable with the
    official API (captions.download is owner-only), so the first real sentence of the description is used,
    else the title."""
    for line in v.get("desc", "").splitlines():
        line = re.sub(r"#\S+|https?://\S+", "", line).strip(" -|•")
        if len(line) >= 15:  # skip hashtag/link/emoji-only lines
            return re.split(r"(?<=[.!?…])\s", line)[0][:120], "description"
    return re.sub(r"#\S+", "", v["title"]).strip(), "title (no description text; competitor transcripts are owner-only in the API)"


def opening_types(text):
    return [k for k, rx in OPENING.items() if re.search(rx, text, re.I)] or ["plain statement"]


def story_type(t):
    return next((k for k, rx in STORY.items() if re.search(rx, t, re.I)), "other")


def hook_types(t):
    return [k for k, rx in HOOK.items() if re.search(rx, t, re.I)] or ["plain statement"]


def length_bucket(s):
    return "<=45s" if s <= 45 else "46-60s" if s <= 60 else "61-90s" if s <= 90 else ">90s"


def pattern_table(lines, title, vids, key):
    groups = collections.defaultdict(list)
    for v in vids:
        for k in (key(v) if isinstance(key(v), list) else [key(v)]):
            groups[k].append(v["score"])
    lines.append(f"\n{title} (n | median x-channel | hit rate >=3x):")
    for k, sc in sorted(groups.items(), key=lambda kv: -statistics.median(kv[1])):
        hit = sum(s >= 3 for s in sc) / len(sc)
        lines.append(f"- {k}: {len(sc)} | {statistics.median(sc):.1f}x | {hit:.0%}")


def comment_moments(auth, vid):
    """Timestamps viewers mention (which moment people talk about) + most-liked comment."""
    try:
        items = get(f"{DATA}/commentThreads", auth, part="snippet", videoId=vid,
                    order="relevance", maxResults=100, textFormat="plainText")["items"]
    except RuntimeError:  # comments disabled
        return "comments off"
    tops = [i["snippet"]["topLevelComment"]["snippet"] for i in items]
    stamps = collections.Counter(f"{m}:{s}" for c in tops
                                 for m, s in re.findall(r"\b(\d{1,2}):([0-5]\d)\b", c["textOriginal"]))
    best = max(tops, key=lambda c: c.get("likeCount", 0), default=None)
    out = "moments: " + (", ".join(f"{t} x{n}" for t, n in stamps.most_common(3)) or "none")
    if best:
        out += f' | top comment ({best.get("likeCount", 0)} likes): "{best["textOriginal"][:80]}"'
    return out.replace("\n", " ")


def history_section(lines, names):
    """Spikes and subscriber jumps from the daily snapshots (data/competitors.csv)."""
    if not os.path.exists("data/competitors.csv"):
        return
    rows = [r for r in csv.DictReader(open("data/competitors.csv", encoding="utf-8")) if r["channel"] in names]
    per_vid = collections.defaultdict(list)
    for r in rows:
        per_vid[r["video_id"]].append(r)
    spikes, gains_by_day = [], collections.defaultdict(list)  # (channel, date) -> [(gain, row)]
    for snaps in per_vid.values():
        snaps.sort(key=lambda r: r["date"])
        deltas = []
        for a, b in zip(snaps, snaps[1:]):
            d = int(b["views"]) - int(a["views"])
            gains_by_day[(b["channel"], b["date"])].append((d, b))
            if len(deltas) >= 2 and d >= 1000 and d >= 3 * statistics.mean(deltas):
                spikes.append((d, d / max(statistics.mean(deltas), 1), b))
            deltas.append(max(d, 0))
    lines.append("\n## Sudden spikes (a day's views >= 3x that video's usual daily gain)")
    for d, x, r in sorted(spikes, key=lambda s: -s[0])[:6]:
        lines.append(f"- {r['date']} +{d} ({x:.0f}x usual) | {r['channel'][:16]} | {r['title'][:55]}")
    if not spikes:
        lines.append("- none yet (needs 3+ days of snapshots per video)")

    subs = {}
    for r in rows:
        if r.get("subs"):
            subs[(r["channel"], r["date"])] = int(r["subs"])
    jumps = []
    for (chn, day), n in subs.items():
        prev = subs.get((chn, (dt.date.fromisoformat(day) - dt.timedelta(days=1)).isoformat()))
        if prev is not None and n > prev and gains_by_day.get((chn, day)):
            g, r = max(gains_by_day[(chn, day)], key=lambda x: x[0])
            jumps.append((n - prev, g, r, day))
    lines.append("\n## Subscriber magnets (channel's daily sub jump, credited to that day's fastest video; "
                 "YouTube rounds sub counts, so treat as rough)")
    for s, g, r, day in sorted(jumps, key=lambda j: -j[0])[:5]:
        lines.append(f"- {day} +{s} subs | +{g} views that day ({1000*s/max(g,1):.1f} subs/1k views) | "
                     f"{r['channel'][:16]} | {r['title'][:50]}")
    if not jumps:
        lines.append("- none yet (needs 2+ days of snapshots)")


def analyse(lines, auth, ids, label):
    lines.append(f"\n# {label}")
    pool = []
    for cid in ids:
        try:
            ch, vids = recent_videos(auth, channel_id=cid, n=50)
        except Exception as exc:  # one bad channel must not kill the report
            lines.append(f"- {cid}: error {exc}")
            continue
        med = statistics.median(v["views"] for v in vids) or 1
        for v in vids:
            pub = dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00")).astimezone(IST)
            v.update(channel=ch["snippet"]["title"], score=v["views"] / med, hour=f"{pub.hour:02d}h IST",
                     story=story_type(v["title"]), hooks=hook_types(v["title"]),
                     cpk=1000 * v["comments"] / max(v["views"], 1))
            v["hook_line"], v["hook_src"] = hook_line(v)
            v["opening"] = opening_types(v["hook_line"])
        pool += vids
        lines.append(f"- **{ch['snippet']['title']}**: {ch['statistics'].get('subscriberCount')} subs, "
                     f"median {med:.0f} views, {len(vids)} uploads checked")

    mature = [v for v in pool if v["age_d"] >= 2]  # brand-new videos haven't had time yet
    top = sorted(mature, key=lambda v: -v["score"])[:8]
    lines.append("\n## Top over-performers (vs own channel)")
    for v in top:
        lines.append(f"- {v['score']:.1f}x | {v['views']} views | {v['secs']}s | {v['channel'][:14]} | {v['story']} | "
                     f"{'+'.join(v['hooks'])} | {v['hour']} | {v['cpk']:.1f} comments/1k | "
                     f"{v['title']} https://youtu.be/{v['id']}")
        lines.append(f"  - opening hook [{'+'.join(v['opening'])}] from {v['hook_src']}: \"{v['hook_line']}\"")
    lines.append("\n## What viewers react to in the top 3 (comment timestamps = moments people noticed)")
    for v in top[:3]:
        lines.append(f"- {v['title'][:45]}: {comment_moments(auth, v['id'])}")

    rising = sorted((v for v in pool if v["age_d"] < 2), key=lambda v: -v["per_day"])[:3]
    if rising:
        lines.append("\n## Rising now (< 2 days old, views/day)")
        lines += [f"- {v['per_day']:.0f}/day | {v['channel'][:16]} | {v['title']}" for v in rising]

    if mature:
        pattern_table(lines, "## Topic types that win", mature, lambda v: v["story"])
        pattern_table(lines, "## Title hook styles", mature, lambda v: v["hooks"])
        pattern_table(lines, "## Opening hook types that win (from each video's hook line)", mature,
                      lambda v: v["opening"])
        pattern_table(lines, "## Length", mature, lambda v: length_bucket(v["secs"]))
        pattern_table(lines, "## Upload hour", mature, lambda v: v["hour"])
    return {v["channel"] for v in pool}


GROUPS = {"story": "TRUE-STORY", "whatif": "WHAT-IF"}


def main(kind):
    """One group per day (alternating) so each file Claude reads stays small; snapshots still cover both daily."""
    auth = access_token()
    today = dt.date.today()
    lines = [f"# {GROUPS[kind]} competitor analysis — {today}",
             "x-channel = views / that channel's median of last 50 uploads (removes channel size)."]
    names = analyse(lines, auth, competitor_ids(kind), f"{GROUPS[kind]} competitors")
    history_section(lines, names)
    os.makedirs("reports", exist_ok=True)
    text = "\n".join(lines) + "\n"
    open(f"reports/competitors-{kind}.md", "w", encoding="utf-8").write(text)
    print(text)


if __name__ == "__main__":
    import sys
    # even day-of-year = true-story competitors, odd = what-if; or pass "story"/"whatif"
    main(sys.argv[1] if len(sys.argv) > 1 else ("story", "whatif")[dt.date.today().toordinal() % 2])

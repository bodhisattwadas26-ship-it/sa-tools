"""Weekly comment mining (idea from the old Rewired Mind autopilot, 2026-12-09) -> reports/comments.md.

Reads the top ~20 comments (by relevance) of:
- the strongest competitor over-performers of the last snapshot (>= 3x their channel median, top 6), and
- every one of OUR videos from the last 30 days that has comments.
Then sorts them into groups (story/fact doubt, voice, music/sound, animation, length/pacing, requests, praise)
and lists the viewers' own phrases. The next script takes hook/title words from these phrases first.
EVIDENCE rule: the same complaint/wish in >= 3 comments (or in >= 2 of our videos) is evidence for a change;
a single comment never changes anything. No usernames are stored.
"""
import collections
import csv
import datetime as dt
import re
import statistics

from report import DATA, access_token, get

TOP_COMP = 6
OUTLIER_X = 3
PER_VIDEO = 20
EVIDENCE_N = 3
GROUPS = {  # Hinglish + Hindi + English keywords -> group (several can match)
    "story/fact doubt": r"fake|jhooth|jhut|galat|wrong|sach|true\b|real\b|asli|proof|source|myth|झूठ|सच",
    "voice": r"voice|awaaz|awaj|aawaz|narrat|bolne|आवाज",
    "music/sound": r"music|song|bgm|sound|gaana|गाना",
    "animation/visual": r"animation|animat|graphic|drawing|visual|cartoon|3d\b|editing",
    "length/pacing": r"short|chhota|chota|long|lamba|fast|slow|jaldi|part\s?2|full video",
    "request/next": r"part\s?2|next|aur banao|banao|please make|make (a|one)|upload|bhai .*(pe|par) video",
    "praise": r"best|amazing|awesome|nice|great|mast|badhiya|zabardast|love|❤|🔥|👍|wow",
    "question": r"\?|kya|kaise|kyun|why|how",
}


def top_comments(auth, vid):
    try:
        items = get(f"{DATA}/commentThreads", auth, part="snippet", videoId=vid, order="relevance",
                    maxResults=PER_VIDEO, textFormat="plainText").get("items", [])
    except Exception:  # comments disabled / private
        return []
    out = []
    for it in items:
        s = it["snippet"]["topLevelComment"]["snippet"]
        out.append((re.sub(r"\s+", " ", s.get("textDisplay", "")).strip(), int(s.get("likeCount", 0))))
    return out


def groups_of(text):
    t = text.lower()
    return [g for g, rx in GROUPS.items() if re.search(rx, t)]


def mine(videos_comments):
    """{video: [(text, likes)]} -> (counts per group, examples per group, videos per group)."""
    counts, examples, vids = collections.Counter(), collections.defaultdict(list), collections.defaultdict(set)
    for vid, cs in videos_comments.items():
        for text, likes in cs:
            for g in groups_of(text):
                counts[g] += 1
                vids[g].add(vid)
                examples[g].append((likes, text[:120]))
    return counts, {g: [t for _, t in sorted(e, reverse=True)[:3]] for g, e in examples.items()}, vids


def latest_rows(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    last = max((r["date"] for r in rows), default="")
    return [r for r in rows if r["date"] == last]


def competitor_winners(rows):
    by_ch = collections.defaultdict(list)
    for r in rows:
        by_ch[r["channel"]].append(r)
    wins = []
    for ch, vs in by_ch.items():
        med = statistics.median(int(v["views"]) for v in vs) or 1
        wins += [(int(v["views"]) / med, v) for v in vs if int(v["views"]) >= OUTLIER_X * med]
    return [v for _, v in sorted(wins, key=lambda x: -x[0])[:TOP_COMP]]


def section(lines, title, vc):
    counts, ex, vids = mine(vc)
    n = sum(len(c) for c in vc.values())
    lines.append(f"\n## {title} ({len(vc)} videos, {n} comments)")
    if not n:
        lines.append("- no comments yet")
        return
    for g, c in counts.most_common():
        ev = " **EVIDENCE**" if c >= EVIDENCE_N or (title.startswith("OUR") and len(vids[g]) >= 2) else ""
        lines.append(f"- {g}: {c}{ev} | e.g. " + " / ".join(f'"{t}"' for t in ex[g]))
    phrases = sorted((x for cs in vc.values() for x in cs), key=lambda x: -x[1])[:8]
    lines.append("- Most-liked phrases (viewers' own words, use for hooks/titles/pinned question): "
                 + " / ".join(f'"{t[:90]}" ({l}👍)' for t, l in phrases))


def main():
    auth = access_token()
    lines = [f"# Comment mining ({dt.date.today()})",
             "Viewers' own words. A group marked EVIDENCE (>= 3 comments, or our own videos in >= 2) "
             "may change the next script; a single comment never does. No usernames stored."]
    comp = {f"{v['channel']}: {v['title'][:50]}": top_comments(auth, v["video_id"])
            for v in competitor_winners(latest_rows("data/competitors.csv"))}
    section(lines, "Competitor over-performers", comp)
    own = {v["title"][:50]: top_comments(auth, v["video_id"])
           for v in latest_rows("data/own.csv") if int(v["comments"] or 0) > 0}
    section(lines, "OUR videos (last 30 days)", own)
    open("reports/comments.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))


def _selfcheck():
    assert "request/next" in groups_of("Bhai part 2 banao please")
    assert "story/fact doubt" in groups_of("ye fake hai")
    counts, ex, vids = mine({"a": [("Awaaz bahut achhi hai", 5), ("music too loud", 1)], "b": [("voice 🔥", 2)]})
    assert counts["voice"] == 2 and vids["voice"] == {"a", "b"}, counts
    r = [{"channel": "c", "views": str(v), "title": f"t{v}", "video_id": str(v)} for v in (100, 100, 100, 900)]
    assert [w["video_id"] for w in competitor_winners(r)] == ["900"]


if __name__ == "__main__":
    _selfcheck()
    main()

"""Pre-video research for the Stick Man Story channel (free, no API keys).

Built from these open-source tools (all MIT/Unlicense/BSD):
  - yt-dlp                     : search, video stats, our own channel's Shorts,
                                 and YouTube's "Most replayed" heat map
                                 (same data that ytb-most-replayed / youtube-heatmap read)
  - youtube-transcript-api     : what top Shorts actually SAY in their first seconds (hooks)
  - youtube-comment-downloader : what the audience reacts to (top comments)

Two phases (run after `call env.bat && set PYTHONUTF8=1`):

  1) BEFORE picking a story - what works right now:
       python 10_research_tools\\research.py scan --out work\\<slug>
     -> work\\<slug>\\RESEARCH.md (+ research.json)
        * our own Shorts ranked (views, like-rate, comment-rate)  -> what OUR audience wants
        * niche outlier Shorts (views far above the channel's size), their hook lines,
          lengths, and the words people use in comments

  2) AFTER picking the story - where the story's best moment is:
       python 10_research_tools\\research.py story --story "Gimli Glider" --out work\\<slug>
     -> appends to RESEARCH.md
        * "Most replayed" peaks of the biggest long videos on that story, with the
          words spoken at the peak  -> the moment people rewind = our hook / snap
        * existing Shorts on the same story (so we do it in a DIFFERENT way, never copy)

Every network step is wrapped: if YouTube blocks one call, the rest still runs.
"""
import argparse
import datetime as dt
import itertools
import json
import os
import re
import sys
import time
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
MIN_VIEWS, MIN_OUTLIER = 1000, 0.1
BLUEPRINT = os.path.dirname(HERE)
CHANNEL_SHORTS = "https://www.youtube.com/@stickmanstory-n2t/shorts"


# ---------------------------------------------------------------- yt-dlp
def _ydl(flat=False):
    import yt_dlp
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "ignoreerrors": True,
        "socket_timeout": 30,
        "extractor_retries": 2,
        # YouTube needs a JS runtime now; Node is on PATH via env.bat
        "js_runtimes": {"node": {}, "deno": {}},
    }
    if flat:
        opts["extract_flat"] = "in_playlist"
    return yt_dlp.YoutubeDL(opts)


def flat_list(url, limit):
    try:
        with _ydl(flat=True) as y:
            info = y.extract_info(url, download=False) or {}
    except Exception as e:  # noqa: BLE001
        print(f"  ! list failed for {url}: {e}")
        return []
    return [e for e in itertools.islice(info.get("entries") or [], limit) if e]


def full_info(vid):
    url = f"https://www.youtube.com/watch?v={vid}"
    try:
        with _ydl() as y:
            info = y.extract_info(url, download=False)
        time.sleep(1.0)  # be gentle with YouTube
    except Exception as e:  # noqa: BLE001
        print(f"  ! info failed for {vid}: {e}")
        info = None
    info = info or api_info(vid)
    if not info.get("heatmap") and (info.get("duration") or 999) > 180:  # yt-dlp blocked -> web JSON (Shorts have none)
        from heatmap import get as heatmap_get
        hm = heatmap_get(vid)
        if hm:
            info["heatmap"] = hm
    return info


_TOKEN = []


def api_info(vid):
    """yt-dlp-shaped stats from the YouTube Data API (cloud fallback when yt-dlp is bot-blocked).
    Needs YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN in the env (GitHub secrets); else {}."""
    import urllib.parse
    import urllib.request
    try:
        if not _TOKEN:
            body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"],
                                           "client_secret": os.environ["YT_CLIENT_SECRET"],
                                           "refresh_token": os.environ["YT_REFRESH_TOKEN"],
                                           "grant_type": "refresh_token"}).encode()
            _TOKEN.append(json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", body, timeout=30))["access_token"])

        def get(path, **q):
            req = urllib.request.Request(f"https://www.googleapis.com/youtube/v3/{path}?{urllib.parse.urlencode(q)}",
                                         headers={"Authorization": f"Bearer {_TOKEN[0]}"})
            return json.load(urllib.request.urlopen(req, timeout=30))["items"]
        v = get("videos", part="snippet,statistics,contentDetails", id=vid)[0]
        sn, st = v["snippet"], v.get("statistics", {})
        ch = get("channels", part="statistics", id=sn["channelId"])
        d = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", v["contentDetails"]["duration"])
        dur = sum(int(x or 0) * k for x, k in zip(d.groups(), (86400, 3600, 60, 1))) if d else None
        return {"id": vid, "title": sn["title"], "channel": sn["channelTitle"], "tags": sn.get("tags") or [],
                "upload_date": sn["publishedAt"][:10].replace("-", ""), "duration": dur,
                "view_count": int(st.get("viewCount", 0)), "like_count": int(st.get("likeCount", 0)),
                "comment_count": int(st.get("commentCount", 0)),
                "channel_follower_count": int(ch[0]["statistics"].get("subscriberCount", 0)) if ch else 0}
    except Exception as e:  # noqa: BLE001
        print(f"  ! api_info failed for {vid}: {str(e)[:120]}")
        return {}


def days_since(upload_date):
    try:
        d = dt.datetime.strptime(upload_date, "%Y%m%d").date()
        return max((dt.date.today() - d).days, 1)
    except Exception:  # noqa: BLE001
        return None


def slim(info, entry=None):
    entry = entry or {}
    v = info.get("view_count") or entry.get("view_count") or 0
    likes = info.get("like_count") or 0
    com = info.get("comment_count") or 0
    subs = info.get("channel_follower_count") or 0
    days = days_since(info.get("upload_date") or "")
    return {
        "id": info.get("id") or entry.get("id"),
        "title": info.get("title") or entry.get("title"),
        "channel": info.get("channel") or entry.get("channel"),
        "subs": subs,
        "views": v,
        "likes": likes,
        "comments": com,
        "duration": info.get("duration") or entry.get("duration"),
        "upload_date": info.get("upload_date"),
        "days": days,
        "views_per_day": round(v / days) if days else None,
        "like_rate_pct": round(100 * likes / v, 2) if v else None,
        "comment_rate_pct": round(100 * com / v, 3) if v else None,
        "outlier_x": round(v / max(subs, 1000), 1) if v else None,
        "tags": (info.get("tags") or [])[:15],
        "heatmap": info.get("heatmap"),
    }


# ---------------------------------------------------------------- transcripts / comments
def transcript(vid):
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        try:
            fetched = api.fetch(vid, languages=["hi", "hi-IN", "en", "en-US", "en-IN"])
        except Exception:  # noqa: BLE001
            tl = api.list(vid)
            fetched = next(iter(tl)).fetch()
        return [{"t": round(s.start, 2), "d": round(s.duration, 2), "text": s.text}
                for s in fetched]
    except Exception as e:  # noqa: BLE001
        return {"error": str(e).splitlines()[0][:160]}


def text_between(tr, t0, t1):
    if not isinstance(tr, list):
        return ""
    return " ".join(s["text"] for s in tr if s["t"] + s["d"] >= t0 and s["t"] <= t1).strip()


def top_comments(vid, n=25):
    try:
        from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader
        d = YoutubeCommentDownloader()
        gen = d.get_comments_from_url(f"https://www.youtube.com/watch?v={vid}",
                                      sort_by=SORT_BY_POPULAR)
        out = []
        for c in itertools.islice(gen, n):
            if c.get("reply"):
                continue
            out.append({"votes": c.get("votes"), "text": (c.get("text") or "")[:220]})
        return out
    except Exception as e:  # noqa: BLE001
        return [{"votes": "", "text": f"(comments unavailable: {str(e)[:120]})"}]


STOP = set("""the and for that this with you are was but not have has what his her they them
just like from your when who how its it's very all can will about there their out one more
been than then into because would could should also only some any yes no our we i me my
hai hain ka ki ke ko se ne ye yeh wo woh ek aur bhi tha thi the toh to kya jo kar karo kuch
mein main nahi nhi par pe ho hota hoti raha rahi gaya gayi sir bhai video""".split())


def word_cloud(comments, n=25):
    c = Counter()
    for x in comments:
        for w in re.findall(r"[\wऀ-ॿ']+", (x.get("text") or "").lower()):
            if len(w) > 2 and w not in STOP and not w.isdigit():
                c[w] += 1
    return c.most_common(n)


# ---------------------------------------------------------------- heat map
def heat_peaks(heatmap, k=3, min_gap=0.08):
    """Top-k "Most replayed" peaks. Ignores the first 3% (start is always high)."""
    if not heatmap:
        return []
    total = heatmap[-1]["end_time"] or 1
    pts = [h for h in heatmap if h["start_time"] > 0.03 * total]
    local = [p for i, p in enumerate(pts)
             if (i == 0 or p["value"] >= pts[i - 1]["value"])
             and (i == len(pts) - 1 or p["value"] >= pts[i + 1]["value"])]
    local.sort(key=lambda p: p["value"], reverse=True)
    chosen = []
    for p in local:
        if all(abs(p["start_time"] - q["start_time"]) > min_gap * total for q in chosen):
            chosen.append(p)
        if len(chosen) == k:
            break
    return [{"start": round(p["start_time"], 1), "end": round(p["end_time"], 1),
             "pct": round(100 * p["start_time"] / total), "heat": round(p["value"], 2)}
            for p in chosen]


# ---------------------------------------------------------------- helpers
def fmt_n(n):
    if n is None:
        return "-"
    n = float(n)
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= div:
            return f"{n / div:.1f}{unit}"
    return str(int(n))


def read_queries(kind="all"):
    names = {"true": ["niche_queries.txt"], "whatif": ["niche_queries_whatif.txt"],
             "all": ["niche_queries.txt", "niche_queries_whatif.txt"]}[kind]
    out = []
    for name in names:
        p = os.path.join(HERE, name)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                out += [q.strip() for q in f if q.strip() and not q.startswith("#")]
    return out


def load(out):
    p = os.path.join(out, "research.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save(out, data, md_lines, mode):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "research.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    with open(os.path.join(out, "RESEARCH.md"), mode, encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")


def is_short(e):
    d = e.get("duration")
    url = e.get("url") or ""
    return (d is not None and d <= 75) or "/shorts/" in url


# ---------------------------------------------------------------- phase 1: scan
def cmd_scan(a):
    data = load(a.out)
    md = [f"# RESEARCH ({dt.date.today()})", ""]

    # --- our own channel
    print("1/3 our own Shorts ...")
    own = []
    for e in flat_list(CHANNEL_SHORTS, a.own):
        own.append(slim(full_info(e["id"]), e))
    own = [o for o in own if o["views"] is not None]
    data["own"] = own
    md += ["## A. Our own Shorts (what OUR audience rewards)", ""]
    if own:
        md += ["| views | views/day | like % | comment % | sec | title |", "|---|---|---|---|---|---|"]
        for o in sorted(own, key=lambda x: x["views"], reverse=True):
            md.append(f"| {fmt_n(o['views'])} | {fmt_n(o['views_per_day'])} | {o['like_rate_pct']} | "
                      f"{o['comment_rate_pct']} | {o['duration']} | {o['title']} |")
        med = sorted(o["views"] for o in own)[len(own) // 2]
        md += ["", f"Median views: {fmt_n(med)}. Winners = above 2x median; study what they share "
               "(topic type, first line, first visual, title words) and repeat that PATTERN with a new story."]
    else:
        md.append("(could not read our channel this time)")
    md.append("")

    # --- niche outliers
    print("2/3 niche Shorts search ...")
    seen, pool = set(), []
    for q in read_queries(a.type):
        for e in flat_list(f"ytsearch{a.per_query}:{q}", a.per_query):
            if e.get("id") in seen or not is_short(e):
                continue
            seen.add(e["id"])
            pool.append(e)
    pool.sort(key=lambda e: e.get("view_count") or 0, reverse=True)
    niche = [slim(full_info(e["id"]), e) for e in pool[: a.deep]]
    # drop junk: tiny views or no breakout for the channel's size (user rule 2026-12-08)
    n_all = len([n for n in niche if n["views"]])
    niche = [n for n in niche if n["views"] and n["views"] >= MIN_VIEWS and (n["outlier_x"] or 0) >= MIN_OUTLIER]
    dropped = n_all - len(niche)
    # score: very viral for the channel's size AND recent
    for n in niche:
        n["score"] = round((n["outlier_x"] or 0) ** 0.5 * (n["views_per_day"] or 0) ** 0.5)
    niche.sort(key=lambda n: n["score"], reverse=True)

    print("3/3 hooks + comments of the top outliers ...")
    all_comments = []
    for n in niche[: a.study]:
        tr = transcript(n["id"])
        n["hook_0_3s"] = text_between(tr, 0, 3)
        n["first_10s"] = text_between(tr, 0, 10)
        n["transcript_error"] = tr.get("error") if isinstance(tr, dict) else None
        n["top_comments"] = top_comments(n["id"], a.comments)
        all_comments += n["top_comments"]
    data["niche"] = niche
    data["comment_words"] = word_cloud(all_comments)

    md += ["## B. Niche outlier Shorts right now", "",
           "outlier = views / subscribers. score = sqrt(outlier) x sqrt(views per day).",
           f"Kept only Shorts with >= {MIN_VIEWS} views and outlier >= {MIN_OUTLIER}x ({dropped} weak results dropped).", "",
           "| score | views | outlier | views/day | like % | sec | channel | title |",
           "|---|---|---|---|---|---|---|---|"]
    for n in niche:
        md.append(f"| {n['score']} | {fmt_n(n['views'])} | {n['outlier_x']}x | {fmt_n(n['views_per_day'])} | "
                  f"{n['like_rate_pct']} | {n['duration']} | {n['channel']} | {n['title']} |")
    if not niche:
        md += ["", "(YouTube search failed this time. Fallback: TubeLab `search_outliers` / vidIQ "
               "`vidiq_outliers` tools if connected, else web search for trending Hindi history Shorts.)"]
    durs = sorted(n["duration"] for n in niche if n["duration"])
    if durs:
        md += ["", f"Median length of these outliers: {durs[len(durs) // 2]} s."]
    md += ["", "### Hooks of the top outliers (first 3 s / first 10 s as spoken)", ""]
    for n in niche[: a.study]:
        md.append(f"- **{n['title']}** ({fmt_n(n['views'])}, https://youtu.be/{n['id']})")
        if n.get("transcript_error"):
            md.append(f"  - transcript: not available ({n['transcript_error']}); judge from the title")
        else:
            md.append(f"  - 0-3 s: {n['hook_0_3s'] or '(no speech)'}")
            md.append(f"  - 0-10 s: {n['first_10s']}")
        best = [c['text'].replace('\n', ' ') for c in n["top_comments"][:3]]
        if best:
            md.append(f"  - top comments: {' || '.join(best)}")
    md += ["", "### Words the audience uses most in comments", "",
           ", ".join(f"{w} ({c})" for w, c in data["comment_words"]) or "(none)", "",
           "### How to use section B (do NOT copy any video)",
           "- Note the hook TYPE each winner uses (shock number, question, 'yeh dekho', countdown, "
           "contradiction) and pick a type that our top own Shorts also support.",
           "- Prefer story types close to the winners, but a story nobody in the table has done.",
           "- Use the audience's own comment words in the title/subtitle where they fit naturally.",
           "- Target length near the outlier median, never over 60 s.", ""]
    save(a.out, data, md, "w")
    print(f"done -> {os.path.join(a.out, 'RESEARCH.md')}")


# ---------------------------------------------------------------- phase 2: story
def cmd_story(a):
    data = load(a.out)
    md = [f"## C. Story deep-dive: {a.story}", ""]

    print("1/2 long videos on the story -> most-replayed peaks ...")
    longs = [e for e in flat_list(f"ytsearch15:{a.story}", 15)
             if (e.get("duration") or 0) > 180]
    longs.sort(key=lambda e: e.get("view_count") or 0, reverse=True)
    peaks_out = []
    for e in longs[:3]:
        info = full_info(e["id"])
        peaks = heat_peaks(info.get("heatmap"))
        tr = transcript(e["id"]) if peaks else []
        for p in peaks:
            p["said"] = text_between(tr, p["start"] - 3, p["end"] + 3)[:300]
        peaks_out.append({"id": e["id"], "title": info.get("title") or e.get("title"),
                          "views": info.get("view_count") or e.get("view_count"),
                          "duration": info.get("duration"), "peaks": peaks})
    data["story_peaks"] = peaks_out
    md += ["### Most-replayed moments (where viewers rewind = the most gripping beat)", ""]
    if not any(x["peaks"] for x in peaks_out):
        md.append("(no heat map found - YouTube only shows it on longer videos with enough views)")
    for x in peaks_out:
        md.append(f"- **{x['title']}** ({fmt_n(x['views'])} views, {x['duration']} s, https://youtu.be/{x['id']})")
        for p in x["peaks"]:
            md.append(f"  - {p['start']}-{p['end']} s ({p['pct']}% in, heat {p['heat']}): {p['said'] or '(no transcript)'}")
    md += ["", "Use: the beat that is replayed in several videos is the story's strongest moment. "
           "Show it (or tease it) in the first 3 s, and make it the snap/payoff.", ""]

    print("2/2 existing Shorts on the same story ...")
    same = [e for e in flat_list(f"ytsearch20:{a.story} shorts", 20) if is_short(e)]
    same.sort(key=lambda e: e.get("view_count") or 0, reverse=True)
    rows = []
    for e in same[:5]:
        tr = transcript(e["id"])
        rows.append({"id": e["id"], "title": e.get("title"), "views": e.get("view_count"),
                     "hook": text_between(tr, 0, 4)})
    data["story_shorts"] = rows
    md += ["### Shorts already made on this story (find the angle they MISSED)", ""]
    for r in rows:
        md.append(f"- {fmt_n(r['views'])} - {r['title']} (https://youtu.be/{r['id']}) - opens with: {r['hook'] or '-'}")
    if not rows:
        md.append("(none found - fresh story, good sign)")
    md += ["", "Our version must open with a different first visual and a different first line than all of these.", ""]
    save(a.out, data, md, "a")
    print(f"done -> {os.path.join(a.out, 'RESEARCH.md')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--out", required=True)
    s.add_argument("--type", choices=["true", "whatif", "all"], default="all", help="which niche query file(s)")
    s.add_argument("--own", type=int, default=20, help="how many of our Shorts to read")
    s.add_argument("--per-query", type=int, default=25)
    s.add_argument("--deep", type=int, default=15, help="how many niche Shorts to read in detail")
    s.add_argument("--study", type=int, default=6, help="how many top outliers get transcript + comments")
    s.add_argument("--comments", type=int, default=25)
    t = sub.add_parser("story")
    t.add_argument("--story", required=True)
    t.add_argument("--out", required=True)
    a = ap.parse_args()
    # relative --out is always taken from the System Blueprint folder, whatever the current folder is
    if not os.path.isabs(a.out):
        a.out = os.path.join(BLUEPRINT, a.out)
    {"scan": cmd_scan, "story": cmd_story}[a.cmd](a)


if __name__ == "__main__":
    main()

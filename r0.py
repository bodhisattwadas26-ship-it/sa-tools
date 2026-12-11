"""R0 verifier (TRIAL: R0 rules, started 2026-12-08): is each of OUR Shorts still spreading in its first 72 h?

Reads data/own.csv (snapshot.py own runs daily now) and writes reports/own-r0.md.
R0 proxy = views gained since the previous snapshot, scaled to 24 h / average daily views since publish.
> 1 = still accelerating (each day brings more than the average day), < 1 = fading.
The first ~24 h has no earlier snapshot, so R0 is only measured from the second daily run (~24-72 h old).
"""
import csv
import datetime as dt
from collections import defaultdict

WINDOW_H = 72


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def r0_rows(rows):
    by_vid = defaultdict(list)
    for r in rows:
        by_vid[r["video_id"]].append(r)
    out = []
    for snaps in by_vid.values():
        snaps.sort(key=lambda r: r["date"])
        pub = ts(snaps[0]["published"])
        for prev, cur in zip(snaps, snaps[1:]):
            # snapshots run ~22:07 IST (16:37 UTC); date column is the run day
            t_cur = dt.datetime.fromisoformat(cur["date"] + "T16:30:00+00:00")
            t_prev = dt.datetime.fromisoformat(prev["date"] + "T16:30:00+00:00")
            age_h = (t_cur - pub).total_seconds() / 3600
            if age_h > WINDOW_H + 12 or t_cur <= t_prev or int(cur["views"]) == 0:  # 0 = private/not out yet
                continue
            views, gained = int(cur["views"]), int(cur["views"]) - int(prev["views"])
            day_rate = gained * 24 / ((t_cur - t_prev).total_seconds() / 3600)
            avg_daily = views / max(age_h / 24, 1)
            out.append({"title": cur["title"][:45], "id": cur["video_id"], "age_h": round(age_h),
                        "views": views, "r0": round(day_rate / avg_daily, 2) if avg_daily else 0,
                        "likes_1k": round(int(cur["likes"]) * 1000 / views, 1) if views else 0,
                        "comments_1k": round(int(cur["comments"]) * 1000 / views, 2) if views else 0})
    return out


def main():
    rows = list(csv.DictReader(open("data/own.csv", encoding="utf-8")))
    res = sorted(r0_rows(rows), key=lambda r: (r["id"], r["age_h"]))
    lines = [f"# Our Shorts: R0 in first {WINDOW_H} h ({dt.date.today()})",
             "R0 = last-24h views / avg daily views since publish. >1 spreading, <1 fading. "
             "Next video's research: for every row with R0 < 1, note which trigger (verdict/dilemma, side-taking moment, "
             "'tell someone' fact) was weak in that video's script.", "",
             "| Video | id | Age h | Views | R0 | Likes/1K | Comments/1K |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r['title']} | {r['id']} | {r['age_h']} | {r['views']} | {r['r0']}{' ✅' if r['r0'] > 1 else ' ❌'} "
              f"| {r['likes_1k']} | {r['comments_1k']} |" for r in res]
    if not res:
        lines.append("| (no video in its first 72 h with two snapshots yet) | | | | | | |")
    open("reports/own-r0.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"{len(res)} R0 rows")


if __name__ == "__main__":
    # self-check: 100 views day 1, +150 on day 2 -> avg 125/day, R0 1.2
    t = r0_rows([{"video_id": "x", "title": "t", "published": "2026-01-01T16:30:00Z", "date": d, "views": v,
                  "likes": "0", "comments": "0"} for d, v in (("2026-01-02", "100"), ("2026-01-03", "250"))])
    assert t[0]["r0"] == 1.2, t
    main()

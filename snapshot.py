"""Snapshot recent uploads' stats into a rolling 30-day CSV.

`python snapshot.py competitors` (daily) -> data/competitors.csv
`python snapshot.py own` (Mondays)        -> data/own.csv
report.py reads both to show view speed (first-day views, 7-day gain).
"""
import csv
import datetime as dt
import os
import sys

from report import access_token, competitor_ids, recent_videos

KEEP_DAYS = 30  # rolling window: older rows are deleted every run
FIELDS = ["date", "channel", "video_id", "published", "secs", "views", "likes", "comments", "title", "subs"]


def main(which):
    auth = access_token()
    today = dt.date.today().isoformat()
    rows = []
    for cid in ([None] if which == "own" else competitor_ids()):
        ch, vids = recent_videos(auth, channel_id=cid, n=15)
        for v in vids:
            rows.append({"date": today, "channel": ch["snippet"]["title"], "video_id": v["id"],
                         "published": v["published"], "secs": v["secs"], "views": v["views"],
                         "likes": v["likes"], "comments": v["comments"], "title": v["title"],
                         "subs": ch["statistics"].get("subscriberCount", "")})
    os.makedirs("data", exist_ok=True)
    path = f"data/{which}.csv"
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    old = []
    if os.path.exists(path):
        old = [r for r in csv.DictReader(open(path, encoding="utf-8"))
               if r["date"] > cutoff and r["date"] != today]  # re-run same day replaces that day
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(old + rows)
    print(f"{len(rows)} rows for {today}, {len(old)} kept from last {KEEP_DAYS} days")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "competitors"
    assert which in ("own", "competitors"), which
    main(which)

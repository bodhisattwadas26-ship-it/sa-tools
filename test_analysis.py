"""Self-check for the retention/hook analysis (no API calls): python test_analysis.py"""
import json
import os
import tempfile

import report
from competitors import hook_line, opening_types


def curve(fn, secs=50):
    return [(i / 100, fn(i / 100 * secs)) for i in range(1, 101)]


# hook leak: 1.0 -> 0.6 in 3 s, then gentle
hl = curve(lambda t: 1 - 0.4 * min(t, 3) / 3 - 0.004 * max(t - 3, 0))
assert report.curve_shape(hl, 50)[0] == "hook leak", report.curve_shape(hl, 50)
# cliff: good hook, sudden 15-pt drop at 20 s
cl = curve(lambda t: 0.9 - 0.002 * t - (0.15 if t >= 20 else 0))
lab, _, sec = report.curve_shape(cl, 50)
assert lab == "cliff" and 18 <= sec <= 20, (lab, sec)
# slide: steady loss
sl = curve(lambda t: 0.95 - 0.01 * t)
assert report.curve_shape(sl, 50)[0] == "slide", report.curve_shape(sl, 50)

with tempfile.TemporaryDirectory() as d:
    report.SCRIPTS = d
    assert "no script timing" in report.script_note("abc", [9])
    json.dump({"video_id": "abc", "lines": [{"start": 0, "end": 2.5, "text": "Ek galti"},
                                            {"start": 8.6, "end": 11, "text": "Phir NASA ne dekha"}]},
              open(os.path.join(d, "abc.json"), "w"))
    assert report.script_note("abc", [9]) == '9s: "Phir NASA ne dekha"', report.script_note("abc", [9])
    assert report.line_at(report.script_lines("abc"), 1) == "Ek galti"
    open(os.path.join(d, "old.json"), "w").write("{}")
    report.prune_scripts({"abc": {"age_d": 3}})
    assert sorted(os.listdir(d)) == ["abc.json"]

line, src = hook_line({"desc": "#shorts #story\nIn 1919 a tank burst and flooded Boston. Here is why.", "title": "x"})
assert line.startswith("In 1919") and src == "description", (line, src)
assert hook_line({"desc": "#bts", "title": "Why Loops? 🎢 #shorts"})[1].startswith("title")
assert "question" in opening_types("Why Roller Coaster Loops Aren't Circular")
assert "story in motion" in opening_types("He Was Buried Alive… and Rang the Bell")
print("ok")

# learn.py: parses the generated reports into growth rules + ASK USER proposals
import datetime as dt
import learn
own = ["- 3 KM Upar (52s, 1693 views, end 0.46): **hook leak** (-30 pts in first 3s) | holds/pulls in: none | loses: -15% at 2s",
       '  - lines at drops: 2s: "3 KM upar se"',
       "- Pound vs Newton (59s, 1380 views, end 0.22): **cliff** (-11 pts at 9s) | holds/pulls in: none | loses: -11% at 9s",
       "- Tiny (40s, 12 views, end 0.90): **slide** (-5 pts spread after 3s) | holds/pulls in: none | loses: none"]
vids = learn.own_videos(own)
assert [v["label"] for v in vids] == ["hook leak", "cliff", "slide"] and "3 KM upar" in vids[0]["drop_lines"], vids
big = [v for v in vids if v["views"] >= learn.MIN_VIEWS]
les = learn.own_lessons(big, "")
assert les[0][0] == "hook-leak" and "Hook leak in 1 of 2" in les[0][2] and "near 9 s" in les[1][2], les
assert learn.metric("end", big) == 0.34 and learn.metric("noleak", big) == 0.5
comp = ["## Opening hook types that win (from each video's hook line) (n | median x-channel | hit rate >=3x):",
        "- stakes/danger: 3 | 8.3x | 100%", "- question: 7 | 1.0x | 14%",
        "## Length (n | median x-channel | hit rate >=3x):", "- 61-90s: 9 | 1.2x | 33%", "- 46-60s: 3 | 0.4x | 0%"]
assert "'stakes/danger' wins" in learn.competitor_lessons(comp, "T")[0][2]
assert "61-90s" in learn.length_proposal(comp, "T")[0]
assert learn.type_proposal({"TRUE": (5, 70.0), "WHAT-IF": (2, 50.0)})[0].startswith("VIDEO TYPE MIX: TRUE")
assert learn.r0_rows(["| 30 Saal | x5 | 51 | 10098 | 1.6 ✅ | 6.7 | 0.1 |"])[0]["r0"] == 1.6
# growth loop: max 3 active, 14-day expiry judged vs baseline, a 4th candidate replaces the weakest
d0 = dt.date(2026, 12, 14)
L = [(f"k{i}", "end", f"rule {i}") for i in range(5)]
st = learn.grow({"rules": []}, L, big, d0)
act = [r for r in st["rules"] if r["status"] == "active"]
assert [r["key"] for r in act] == ["k0", "k1", "k2"] and act[0]["baseline"] == 0.34 and act[0]["expires"] == "2026-12-28"
st = learn.grow(st, L, big, d0 + dt.timedelta(days=7))  # week 2: one swap
assert [r["key"] for r in st["rules"] if r["status"] == "active"] == ["k1", "k2", "k3"], st
newer = big + [{"title": "New", "views": 500, "end": "0.60", "label": "slide"}]
st = learn.grow(st, L, newer, d0 + dt.timedelta(days=14))  # k1, k2 expire: new video's end 0.60 >= 0.34
assert {r["key"]: r["status"] for r in st["rules"]}["k1"] == "kept", st
assert [r["key"] for r in st["rules"] if r["status"] == "active"] == ["k3", "k4"], st  # kept graduate, k0 rests
print("learn ok")

"""reports/LEARNINGS.md + reports/growth_rules.json: this week's lessons for the next video, written from the
reports the other scripts already made (no API calls, no model: same input -> same output).

Runs on Mondays right after report.py. The laptop pipeline reads reports/LEARNINGS.md in STEP 0.
- ACTIVE RULES (growth loop): at most 3 tactical rules, each with a metric, a baseline, the date added and an
  expiry 14 days later. At expiry a rule is KEPT if its metric on videos made since it was added beat the
  baseline, else RETIRED. When 3 are active, one new candidate per week replaces the weakest.
- ASK USER: bigger rule changes (length, video type mix): shown to the user, never applied by the pipeline.
- Small-data rule: a video under 100 views is only noted, never used for a lesson or a metric.
"""
import datetime as dt
import json
import os
import re

R = "reports"
RULES = os.path.join(R, "growth_rules.json")
LEAK_LINE = re.compile(r"^- (?P<title>.+?) \((?P<secs>\d+)s, (?P<views>\d+) views, end (?P<end>[\d.]+)\): "
                       r"\*\*(?P<label>[^*]+)\*\* \((?P<detail>[^)]*)\) \| holds/pulls in: (?P<rise>.*?) \| loses: (?P<fall>.*)$")
TABLE_LINE = re.compile(r"^- (?P<k>.+?): (?P<n>\d+) \| (?P<med>[\d.]+)x \| (?P<hit>\d+)%$")
MIN_VIEWS = 100    # small-data rule
MIN_N = 2          # a pattern needs at least this many videos before we act on it
PROPOSE_X = 2.0    # a length bucket must beat ours by this factor (and n >= 3) to propose a rule change
TYPE_GAP = 15      # stayed% gap (points) between TRUE and WHAT-IF before proposing a change to the mix
MAX_ACTIVE, LIFE_DAYS = 3, 14
METRICS = {"end": "avg end retention", "noleak": "share of videos without a hook leak"}


def read(name):
    p = os.path.join(R, name)
    return open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []


def own_videos(lines):
    """Parse own-learnings.md: one dict per video, with the 'lines at drops' note if the script timing exists."""
    out = []
    for i, l in enumerate(lines):
        m = LEAK_LINE.match(l)
        if m:
            v = m.groupdict()
            v["views"] = int(v["views"])
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            v["drop_lines"] = nxt.split("lines at drops: ", 1)[1] if "lines at drops: " in nxt else ""
            out.append(v)
    return out


def table(lines, heading):
    """Rows of a pattern table (k, n, median x, hit%) under a heading that starts with `heading`."""
    rows, on = [], False
    for l in lines:
        if l.startswith("## "):
            on = l.startswith(heading)
            continue
        m = TABLE_LINE.match(l) if on else None
        if m:
            rows.append((m["k"], int(m["n"]), float(m["med"]), int(m["hit"])))
    return rows


def r0_rows(lines):
    out = []
    for l in lines:
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) == 7 and c[3].isdigit() and re.match(r"^[\d.]+", c[4]):
            out.append({"title": c[0], "id": c[1], "views": int(c[3]), "r0": float(re.match(r"[\d.]+", c[4])[0])})
    return out


def type_rows(lines):
    """TRUE vs WHAT-IF table in latest.md -> {type: (videos, stayed%)}."""
    out = {}
    for l in lines:
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) == 5 and c[0] in ("TRUE", "WHAT-IF") and c[1].isdigit():
            out[c[0]] = (int(c[1]), float(c[3]))
    return out


def metric(name, vids):
    """Metric value over videos (already >= MIN_VIEWS), or None when there are none."""
    if not vids:
        return None
    if name == "noleak":
        return round(sum("hook leak" not in v["label"] for v in vids) / len(vids), 2)
    return round(sum(float(v["end"]) for v in vids) / len(vids), 2)


# Lessons = (key, metric, text). key identifies the rule across weeks; the order = priority.
def own_lessons(vids, usual):
    out = []
    leaks = [v for v in vids if "hook leak" in v["label"]]
    if leaks:
        out.append(("hook-leak", "noleak", f"Hook leak in {len(leaks)} of {len(vids)} videos (>= 25 pts gone in 3 s): "
                    + "; ".join(f"'{v['title'][:40]}' {v['detail']}" + (f" [{v['drop_lines']}]" if v["drop_lines"] else "")
                                for v in leaks[:3])
                    + " -> frame 0 = the event already happening + the number/stakes in the first spoken line; no setup."))
    for v in [v for v in vids if "cliff" in v["label"]][:2]:
        sec = re.search(r"at (\d+)s", v["detail"])
        out.append((f"cliff-{sec[1] if sec else '?'}s", "end", f"Cliff in '{v['title'][:40]}' ({v['detail']})"
                    + (f", line: {v['drop_lines']}" if v["drop_lines"] else ", line unknown (no script timing)")
                    + f" -> never put that kind of beat (background, date, explanation) near {sec[1] if sec else '?'} s;"
                      " put a re-hook (new question + visual change) there instead."))
    slides = [v for v in vids if v["label"].strip() == "slide"]
    if len(slides) >= MIN_N:
        out.append(("slide", "end", f"Slow slide in {len(slides)} videos -> tighter pacing: pauses <= 0.3 s, a new visual every <= 2 s."))
    if usual:
        win = re.match(r"([\d-]+s)", usual)
        out.append((f"drop-window-{win[1] if win else ''}", "end",
                    f"Usual drop window: {usual} -> put the strongest re-hook just before the worst window."))
    if vids:
        best = max(vids, key=lambda v: float(v["end"]))
        out.append(("copy-best", "end", f"Best end-retention: '{best['title'][:45]}' (end {best['end']}, {best['secs']}s, "
                    f"{best['label']}) -> copy its process (hook type, pacing, payoff timing), never its story or lines."))
    return out


def r0_lessons(rows):
    latest = {}
    for r in rows:  # last row per video = its newest measurement
        if r["views"] >= MIN_VIEWS:
            latest[r["id"]] = r
    out = []
    bad = [r for r in latest.values() if r["r0"] <= 1]
    if bad:
        out.append(("r0-trigger", "end", "R0 <= 1 (fading): " + ", ".join(f"'{r['title'][:35]}' {r['r0']}" for r in bad)
                    + " -> next script needs a stronger dilemma + a side-taking moment before the end."))
    good = [r for r in latest.values() if r["r0"] > 1]
    if good:
        out.append(("r0-keep", "end", "R0 > 1 (spreading): " + ", ".join(f"'{r['title'][:35]}' {r['r0']}" for r in good)
                    + " -> keep its comment/share trigger type (verdict, side-taking, tell-someone fact)."))
    return out


def competitor_lessons(lines, label):
    out = []
    hooks = sorted([r for r in table(lines, "## Opening hook types that win") if r[1] >= MIN_N], key=lambda r: -r[2])
    if len(hooks) >= 2 and hooks[0][2] > hooks[-1][2]:
        win, lose = hooks[0], hooks[-1]
        out.append((f"hook-type-{label}-{win[0]}", "noleak",
                    f"{label} competitors, opening hook types: '{win[0]}' wins ({win[2]}x, n {win[1]}), "
                    f"'{lose[0]}' loses ({lose[2]}x, n {lose[1]}) -> write the first line as '{win[0]}', avoid '{lose[0]}'."))
    topics = [r for r in table(lines, "## Topic types that win") if r[1] >= MIN_N and r[3] >= 50]
    if topics:
        t = max(topics, key=lambda r: r[2])
        out.append((f"topic-{label}-{t[0]}", "end", f"{label} competitors, topic type now: '{t[0]}' ({t[2]}x, hit {t[3]}%, "
                    f"n {t[1]}) -> prefer it when picking the story."))
    return out


def length_proposal(lines, label):
    rows = {r[0]: r for r in table(lines, "## Length")}
    ours = rows.get("46-60s")
    for k, n, med, hit in rows.values():
        if k in ("46-60s", "<=45s") or n < 3 or not ours or ours[1] < 3:
            continue
        if med >= PROPOSE_X * max(ours[2], 0.1):
            return [f"LENGTH ({label}): competitors' {k} Shorts win {med}x (n {n}) vs 46-60s {ours[2]}x (n {ours[1]}). "
                    f"Proposal: test ONE video at {k} (our rule says <= 60 s). Needs the user's OK."]
    return []


def type_proposal(types):
    if len(types) < 2 or min(n for n, _ in types.values()) < MIN_N:
        return []
    (t1, (n1, s1)), (t2, (n2, s2)) = sorted(types.items(), key=lambda kv: -kv[1][1])
    if s1 - s2 >= TYPE_GAP:
        return [f"VIDEO TYPE MIX: {t1} stayed {s1:.0f}% (n {n1}) vs {t2} {s2:.0f}% (n {n2}). "
                f"Proposal: make {t1} more often than strict alternation. Needs the user's OK."]
    return []


def grow(state, lessons, vids, today):
    """Growth loop: judge expired rules, then fill / replace up to MAX_ACTIVE. Mutates and returns state."""
    titles = {v["title"] for v in vids}
    since = lambda r: [v for v in vids if v["title"] not in r["seen"]]  # our videos made after the rule was added
    for r in state["rules"]:
        if r["status"] == "active" and today >= dt.date.fromisoformat(r["expires"]):
            now = metric(r["metric"], since(r))
            r["result"] = now
            r["status"] = ("untested" if now is None or r["baseline"] is None  # no data: never call it proven
                           else "kept" if now >= r["baseline"] else "retired")
            r["judged"] = today.isoformat()
    active = [r for r in state["rules"] if r["status"] == "active"]
    cool = (today - dt.timedelta(days=LIFE_DAYS)).isoformat()  # retired/replaced keys rest 14 days; kept ones graduated
    keys = {r["key"] for r in state["rules"] if r["status"] in ("active", "kept")
            or (r["status"] in ("retired", "replaced", "untested") and r.get("judged", "") > cool)}
    new = [l for l in lessons if l[0] not in keys]
    for key, m, text in new[:MAX_ACTIVE - len(active)] if len(active) < MAX_ACTIVE else []:
        active.append(add(state, key, m, text, vids, titles, today))
    if len(active) == MAX_ACTIVE and new and not any(r["added"] == today.isoformat() for r in active):  # one swap a week
        weakest = min(active, key=lambda r: ((metric(r["metric"], since(r)) or r["baseline"] or 0) - (r["baseline"] or 0), r["added"]))
        weakest.update(status="replaced", judged=today.isoformat(), result=metric(weakest["metric"], since(weakest)))
        key, m, text = new[0]
        add(state, key, m, text, vids, titles, today)
    for r in state["rules"]:  # keep the text of active rules current
        hit = next((l for l in lessons if l[0] == r["key"]), None)
        if r["status"] == "active" and hit:
            r["text"] = hit[2]
    state["rules"] = [r for r in state["rules"] if r["status"] in ("active", "kept")
                      or r.get("judged", "") >= (today - dt.timedelta(days=90)).isoformat()]  # 90-day history
    return state


def add(state, key, m, text, vids, titles, today):
    r = {"key": key, "text": text, "metric": m, "baseline": metric(m, vids), "added": today.isoformat(),
         "expires": (today + dt.timedelta(days=LIFE_DAYS)).isoformat(), "status": "active", "seen": sorted(titles)}
    state["rules"].append(r)
    return r


def build(today=None, state=None):
    today = today or dt.date.today()
    state = state if state is not None else (json.load(open(RULES, encoding="utf-8")) if os.path.exists(RULES) else {"rules": []})
    own = read("own-learnings.md")
    usual = next((l.split(": ", 1)[1] for l in own if l.startswith("Where our videos usually lose people")), "")
    allv = own_videos(own)
    vids = [v for v in allv if v["views"] >= MIN_VIEWS]
    small = [v for v in allv if v["views"] < MIN_VIEWS]
    story, whatif = read("competitors-story.md"), read("competitors-whatif.md")
    lessons = (own_lessons(vids, usual) + r0_lessons(r0_rows(read("own-r0.md")))
               + competitor_lessons(story, "TRUE-STORY") + competitor_lessons(whatif, "WHAT-IF"))
    grow(state, lessons, vids, today)
    ask = type_proposal(type_rows(read("latest.md")))  # no length proposals: user rule 2026-12-09 = 35-45 s, never longer
    act = [r for r in state["rules"] if r["status"] == "active"]
    out = [f"# LEARNINGS (auto, weekly) - {today}",
           "Written by learn.py from own-learnings.md, own-r0.md, competitors-*.md and latest.md "
           "(rules + history in growth_rules.json). The video pipeline reads this in STEP 0.",
           "", f"## ACTIVE RULES (max {MAX_ACTIVE}; the next script MUST follow them)"]
    out += [f"- [{r['key']}] {r['text']} (metric: {METRICS[r['metric']]}, baseline {r['baseline'] if r['baseline'] is not None else 'n/a (no own data yet)'}, "
            f"added {r['added']}, judged {r['expires']})" for r in act] or ["- none yet (not enough data)"]
    kept = [r for r in state["rules"] if r["status"] == "kept"]
    if kept:
        out += ["", "## KEPT RULES (proven: their metric beat the baseline, keep doing them)"]
        out += [f"- [{r['key']}] {r['text']}" for r in kept]
    done = [r for r in state["rules"] if r["status"] != "active"]
    out += ["", "## Rule history (kept = metric beat its baseline on videos made since)"]
    out += [f"- {r['judged']} {r['status'].upper()} [{r['key']}] {METRICS[r['metric']]} {r['baseline']} -> {r.get('result')}"
            for r in sorted(done, key=lambda r: r["judged"], reverse=True)[:10]] or ["- none yet"]
    out += ["", f"## Other lessons this week (not active rules; use only if they do not clash)"]
    out += [f"- {t}" for k, _, t in lessons if k not in {r['key'] for r in act}] or ["- none"]
    if small:
        out += ["", f"## Noted only (< {MIN_VIEWS} views: never used for a lesson)"]
        out += [f"- {v['title'][:50]} ({v['views']} views, {v['label']})" for v in small]
    out += ["", "## ASK USER (big rule changes: show to the user, never apply silently)"]
    out += [f"- {a}" for a in ask] or ["- none this week"]
    return "\n".join(out) + "\n", state


def main():
    text, state = build()
    os.makedirs(R, exist_ok=True)
    open(os.path.join(R, "LEARNINGS.md"), "w", encoding="utf-8").write(text)
    with open(RULES, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    print(text)


if __name__ == "__main__":
    main()

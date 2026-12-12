#!/usr/bin/env python3
"""proof_gate.py - MUST-USE skills gate (user rule 2026-12-09, enforced 2026-12-12). run-upload runs it
before uploading; exit 1 = upload blocked.

    python cloud/proof_gate.py <data repo dir> <tools repo dir>

Reads <data>/work/proof.json written by the session during the run:
    {"<item>": {"status": "done" | "failed", "evidence": "<path in data repo, or short text>", "reason": "..."}}
Every item in ITEMS must be there. "done" needs its evidence (file checks below). "failed" is accepted ONLY for
items in CAN_FAIL (things the cloud really cannot always reach) and only with a real reason; any other
"failed" blocks the upload. The gate also re-runs hookscore.py, title.py and swipe.py itself, so a proof line
can't be written without the skill having actually produced output.
Writes <data>/work/proof/PROOF_LINE.txt = the line to paste into the STORIES_DONE row.
"""
import json, os, re, subprocess, sys

# item -> what counts as proof
ITEMS = {
    "research_py":   "work/research/STATUS.txt from the research workflow",
    "youtube_api":   "work/proof/api.md: videos found + top 3 outliers",
    "retention":     "work/research/retention/*.txt (yt-retention on our last 3 Shorts, research workflow)",
    "studio":        "Studio 'stayed to watch' (cloud has no Studio: failed + reason is fine)",
    "helper_sheet":  "work/proof/helper_sheet.md: drop points + fix in the new script",
    "tubelab":       "work/proof/tubelab.md: outliers (search or free reads) + BEAT LAYOUTS of top 2-3",
    "learnings":     "work/proof/learnings.md: the 2-3 past mistakes this script fixes",
    "viral_skills":  "work/proof/viral_skills.md: >=3 pipeline/9_viral_skills files read + VVSA + hook checklist",
    "yt_script":     "work/proof/hooks.txt: 5 hooks, best hookscore >= 70 (gate re-scores)",
    "yt_viral":      "work/proof/collected.json: competitor videos for swipe.py (gate re-runs)",
    "yt_package":    "title from work/upload.json through title.py (gate re-runs) + yt-seo read",
    "remotion":      "work/proof/remotion_skills.md: >=3 pipeline/7_remotion_skills files read",
    "threejs":       "work/proof/threejs_skills.md: >=2 pipeline/8_threejs_skills files read",
    "craft_refs":    "work/proof/craft_refs.md: MOTION_CHECKLIST + RENDER_RULES per-shot check",
    "qa":            "work/qa/qa.txt: glitch frames: 0 + BLINK_OK",
    "remotion_tmp":  "work/proof/remotion_tmp.md: local Remotion temp dir + size before cleanup",
}
CAN_FAIL = {"research_py", "studio", "tubelab", "helper_sheet"}  # outside services; reason required
HOOK_MIN = 70
SKILLS = "pipeline/6_youtube_agent_skill/skills"


def main(data, tools):
    bad, line = [], []
    p = os.path.join(data, "work", "proof.json")
    proof = json.load(open(p)) if os.path.exists(p) else {}
    if not proof:
        bad.append("work/proof.json missing")

    def text(rel):
        f = os.path.join(data, rel)
        return open(f, encoding="utf-8", errors="replace").read() if os.path.isfile(f) else ""

    def files_named(t, folder, n):
        """paths under <tools>/<folder> mentioned in t that really exist"""
        hits = {m for m in re.findall(r"[\w./-]+\.md", t) if os.path.isfile(os.path.join(tools, folder, m.split(folder + "/")[-1]))}
        return len(hits) >= n, f"{len(hits)} real {folder} files named (need {n})"

    def run(script, *args):
        r = subprocess.run([sys.executable, os.path.join(tools, SKILLS, script), *args, "--json"],
                           capture_output=True, text=True)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None

    checks = {
        "research_py": lambda: (bool(text("work/research/STATUS.txt")), "STATUS.txt"),
        "youtube_api": lambda: (len(text("work/proof/api.md")) > 200, "api.md"),
        "retention": lambda: (any(f.endswith(".txt") for f in os.listdir(os.path.join(data, "work/research/retention")))
                              if os.path.isdir(os.path.join(data, "work/research/retention")) else False, "retention/*.txt"),
        "studio": lambda: (len(text("work/proof/studio.md")) > 50, "studio.md"),
        "helper_sheet": lambda: (len(text("work/proof/helper_sheet.md")) > 150, "helper_sheet.md"),
        "tubelab": lambda: (len(text("work/proof/tubelab.md")) > 300 and "BEAT" in text("work/proof/tubelab.md").upper(), "tubelab.md + BEAT LAYOUTS"),
        "learnings": lambda: (len(text("work/proof/learnings.md")) > 150, "learnings.md"),
        "viral_skills": lambda: files_named(text("work/proof/viral_skills.md"), "pipeline/9_viral_skills", 3),
        "remotion": lambda: files_named(text("work/proof/remotion_skills.md"), "pipeline/7_remotion_skills", 3),
        "threejs": lambda: files_named(text("work/proof/threejs_skills.md"), "pipeline/8_threejs_skills", 2),
        "craft_refs": lambda: (all(k in text("work/proof/craft_refs.md") for k in ("MOTION_CHECKLIST", "RENDER_RULES")), "craft_refs.md"),
        "qa": lambda: ("glitch frames: 0" in text("work/qa/qa.txt") and "BLINK_OK" in text("work/qa/qa.txt"), "qa.txt"),
        "remotion_tmp": lambda: (bool(re.search(r"\d", text("work/proof/remotion_tmp.md"))), "remotion_tmp.md"),
    }

    def yt_script():
        f = os.path.join(data, "work/proof/hooks.txt")
        r = run("yt-script/hookscore.py", f) if os.path.isfile(f) else None
        if not r: return False, "hooks.txt missing or hookscore failed"
        return len(r) >= 5 and r[0]["verdict"] >= HOOK_MIN, f"{len(r)} hooks, best {r[0]['verdict']}"

    def yt_viral():
        f = os.path.join(data, "work/proof/collected.json")
        r = run("yt-viral/swipe.py", f) if os.path.isfile(f) else None
        if r is None: return False, "collected.json missing or swipe.py failed"
        return True, f"{len(r['outliers'])} outliers"

    def yt_package():
        try: title = json.load(open(os.path.join(data, "work/upload.json")))["title"]
        except Exception: return False, "work/upload.json title missing"
        r = run("yt-package/title.py", "--title", title)
        return (r is not None, f"title score {r[0]['score']}" if r else "title.py failed")

    checks.update(yt_script=yt_script, yt_viral=yt_viral, yt_package=yt_package)

    for k in ITEMS:
        e = proof.get(k) or {}
        st, reason = e.get("status"), (e.get("reason") or "").strip()
        if st == "failed":
            if k in CAN_FAIL and len(reason) >= 10:
                line.append(f"{k} FAILED: {reason[:80]}")
            else:
                bad.append(f"{k}: failed is not allowed" if k not in CAN_FAIL else f"{k}: failed needs a real reason")
            continue
        ok, why = checks[k]()
        if st != "done":
            bad.append(f"{k}: no done/failed entry in proof.json ({ITEMS[k]})")
        elif not ok:
            bad.append(f"{k}: evidence check failed - {why} ({ITEMS[k]})")
        else:
            line.append(f"{k} OK {why}")

    os.makedirs(os.path.join(data, "work/proof"), exist_ok=True)
    open(os.path.join(data, "work/proof/PROOF_LINE.txt"), "w").write("PROOF: " + " | ".join(line) + "\n")
    print(f"proof gate: {len(ITEMS) - len(bad)}/{len(ITEMS)} items OK")  # public log: item names only
    for b in bad:
        print("BLOCKED", b.split(":")[0])
    if bad:
        open(os.path.join(data, "work/proof/GATE_BLOCKED.txt"), "w").write("\n".join(bad) + "\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))

"""Laptop side of the stickman-analytics repo (auth = this PC's Git Credential Manager, no token file).

  python analytics_sync.py pull
      STEP 0: copies the repo's reports/LEARNINGS.md into this folder's LEARNINGS.md (between the
      REPO-LEARNINGS markers, replaced each week) and prints it.
  python analytics_sync.py push-script VIDEO_ID FINAL.mp4 [voice_text.txt]
      After upload: Whisper word times from the FINAL video (so no offset errors), aligned to the voice
      text if given, grouped into subtitle-size lines, committed as scripts/<VIDEO_ID>.json on main.

Run after env.bat (needs git, ffmpeg, faster-whisper). Repo: env ANALYTICS_REPO, else analytics_repo= in
CHANNEL_CONFIG.txt (portable copy), else the default below.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BLUEPRINT = os.path.dirname(HERE)
DEFAULT_REPO = "https://github.com/bodhisattwadas26-ship-it/stickman-analytics.git"
START, END = "<!-- REPO-LEARNINGS START -->", "<!-- REPO-LEARNINGS END -->"


def repo_url():
    if os.environ.get("ANALYTICS_REPO"):
        return os.environ["ANALYTICS_REPO"]
    cfg = os.path.join(BLUEPRINT, "CHANNEL_CONFIG.txt")
    if os.path.exists(cfg):
        for line in open(cfg, encoding="utf-8"):
            if line.startswith("analytics_repo="):
                return line.split("=", 1)[1].strip()  # empty = this channel has no analytics repo
    return DEFAULT_REPO


def git(*args, cwd=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


def clone():
    url = repo_url()
    if not url:
        sys.exit("no analytics_repo set for this channel: skip")
    d = tempfile.mkdtemp(prefix="sa_", dir=os.environ.get("TEMP"))
    git("clone", "-q", "--depth", "1", url, d)
    return d


def merge_block(old, block):
    """Replace (or append) the marked repo block in LEARNINGS.md; everything else stays as it is."""
    new = f"{START}\n{block.strip()}\n{END}"
    if START in old and END in old:
        return old[:old.index(START)] + new + old[old.index(END) + len(END):]
    return old.rstrip() + "\n\n" + new + "\n"


def pull():
    d = clone()
    try:
        src = os.path.join(d, "reports", "LEARNINGS.md")
        if os.path.exists(src):
            block = open(src, encoding="utf-8").read()
            dst = os.path.join(HERE, "LEARNINGS.md")
            old = open(dst, encoding="utf-8").read() if os.path.exists(dst) else ""
            open(dst, "w", encoding="utf-8").write(merge_block(old, block))
            print(block)
        else:
            print("repo has no reports/LEARNINGS.md yet (first Monday run pending)")
        for extra in ("autopsy.md", "comments.md"):  # STEP 0 reads these too (repo PR #4)
            p = os.path.join(d, "reports", extra)
            print(f"\n===== reports/{extra} =====\n" + (open(p, encoding="utf-8").read() if os.path.exists(p) else "(not in the repo yet)"))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def group_lines(words, max_words=6, max_gap=0.35, max_len=3.0):
    """Subtitle-size lines: break at sentence punctuation, a pause, 6 words or 3 s."""
    lines, cur = [], []
    for w in words:
        if cur and (w["start"] - cur[-1]["end"] > max_gap or len(cur) >= max_words
                    or w["end"] - cur[0]["start"] > max_len):
            lines.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.!?।|]$", w["word"]):
            lines.append(cur)
            cur = []
    if cur:
        lines.append(cur)
    return [{"start": round(l[0]["start"], 2), "end": round(l[-1]["end"], 2),
             "text": " ".join(w["word"] for w in l)} for l in lines]


def script_data(video_id, mp4, text_file=None):
    if not re.fullmatch(r"[\w-]{11}", video_id):
        sys.exit(f"bad video id {video_id!r} (the 11 characters after youtu.be/ or shorts/)")
    sys.path.insert(0, BLUEPRINT)
    import whisper_words as ww
    words = ww.whisper_words(mp4)
    if text_file:
        words = ww.align_to_script(words, open(text_file, encoding="utf-8").read())
    return {"video_id": video_id, "source": "whisper on final mp4" + (" + voice text" if text_file else ""),
            "lines": group_lines(words)}


def write_script(video_id, mp4, out_dir):
    """Backfill helper: write <out_dir>/<video_id>.json only, no git."""
    data = script_data(video_id, mp4)
    with open(os.path.join(out_dir, f"{video_id}.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{video_id}: {len(data['lines'])} lines, ends {data['lines'][-1]['end']}s")


def push_script(video_id, mp4, text_file=None):
    data = script_data(video_id, mp4, text_file)
    d = clone()
    try:
        os.makedirs(os.path.join(d, "scripts"), exist_ok=True)
        with open(os.path.join(d, "scripts", f"{video_id}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        git("add", f"scripts/{video_id}.json", cwd=d)
        if not git("status", "--porcelain", cwd=d).strip():
            print("unchanged")
            return
        git("-c", "user.name=stickman-pipeline", "-c", "user.email=pipeline@users.noreply.github.com",
            "commit", "-q", "-m", f"Script timing {video_id}", cwd=d)
        for _ in range(3):  # the daily Action may push at the same time
            try:
                git("pull", "-q", "--rebase", cwd=d)
                git("push", "-q", cwd=d)
                break
            except subprocess.CalledProcessError:
                continue
        else:
            sys.exit("push failed 3 times")
        print(f"pushed scripts/{video_id}.json ({len(data['lines'])} lines, ends {data['lines'][-1]['end']}s)")
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        ws = [{"word": w, "start": s, "end": s + 0.3} for w, s in (("Ek", 0), ("galti.", 0.3), ("Phir", 1.5), ("NASA", 1.8))]
        assert [l["text"] for l in group_lines(ws)] == ["Ek galti.", "Phir NASA"], group_lines(ws)
        assert merge_block(f"a\n{START}\nold\n{END}\nb", "new") == f"a\n{START}\nnew\n{END}\nb"
        assert merge_block("a", "new").endswith(f"{START}\nnew\n{END}\n")
        print("ok")
    elif len(sys.argv) > 1 and sys.argv[1] == "pull":
        pull()
    elif len(sys.argv) == 5 and sys.argv[1] == "write-script":
        write_script(*sys.argv[2:])
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "push-script":
        push_script(*sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(1)

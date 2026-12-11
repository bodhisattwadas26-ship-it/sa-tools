"""Word timings -> word-synced Hinglish subtitles (.ass) in the GENERATE_STORY.md caption style.

usage: python cloud/make_subs.py words.json out.ass ACCENT_HEX [--big word1,word2,...]
  words.json: [{"word","start","end"}] in seconds (pipeline/whisper_words.py or ElevenLabs transcribe output)
  ACCENT_HEX: theme accent colour, e.g. FFC83C (the spoken word turns this colour and pops ~8%)
  --big: key words (numbers, names, twist) shown bigger
Rules: one line, 1-3 words, max ~16 chars, new group after . , ? ! … ; white text, thick dark outline,
bottom of text at ~68% of frame height, right 12% kept clear. Font: Noto Sans Black (Segoe UI Black is
Windows-only; the runner installs fonts-noto-core).
"""
import json, sys

FONT, SIZE, W, H = "Noto Sans Black", 84, 1080, 1920
MARGIN_V = round(H * (1 - 0.68))  # baseline at ~68% of the height (safe band 60-72%)


def groups(words):
    out, cur = [], []
    for w in words:
        if cur and (len(cur) == 3 or len(" ".join(x["word"] for x in cur + [w])) > 16):
            out.append(cur); cur = []
        cur.append(w)
        if w["word"].rstrip()[-1:] in ".,?!…;":
            out.append(cur); cur = []
    return out + ([cur] if cur else [])


def t(s):
    cs = round(max(s, 0) * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def bgr(hex6):
    return f"&H00{hex6[4:6]}{hex6[2:4]}{hex6[0:2]}&".upper()


def make(words, accent, big=()):
    acc = bgr(accent)
    big = {b.lower() for b in big}
    lines = []
    gs = groups(words)
    for gi, g in enumerate(gs):
        g_end = gs[gi + 1][0]["start"] if gi + 1 < len(gs) else g[-1]["end"] + 0.4
        for i, w in enumerate(g):
            start, end = w["start"], (g[i + 1]["start"] if i + 1 < len(g) else g_end)
            parts = []
            for j, x in enumerate(g):
                txt = x["word"].replace("{", "(").replace("}", ")")
                size = r"\fs100" if x["word"].strip(".,?!…;\"'").lower() in big else ""
                if j == i:  # spoken word: accent colour + gentle pop (108% then settle)
                    parts.append(rf"{{\c{acc}{size}\fscx108\fscy108\t(0,120,\fscx100\fscy100)}}{txt}{{\r}}")
                else:
                    parts.append(rf"{{{size}}}{txt}{{\r}}" if size else txt)
            lines.append(f"Dialogue: 0,{t(start)},{t(max(end, start + 0.05))},Sub,,0,0,0,,{' '.join(parts)}")
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Sub,{FONT},{SIZE},&H00FFFFFF,&H00FFFFFF,&H00140A12,&H64000000,-1,0,0,0,100,100,1,0,1,8,2,2,60,{round(W * 0.12)},{MARGIN_V},1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    return head + "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    big = sys.argv[sys.argv.index("--big") + 1].split(",") if "--big" in sys.argv else ()
    words = json.load(open(sys.argv[1], encoding="utf-8"))
    open(sys.argv[2], "w", encoding="utf-8").write(make(words, sys.argv[3].lstrip("#"), big))
    print(f"{len(words)} words -> {sys.argv[2]}")

"""Free local word timings for a voice file (faster-whisper, model 'small', Hindi).

Usage (run after env.bat so the D: python is used):
  python whisper_words.py voice.wav words.json [script.txt]

- voice.wav : the ElevenLabs voice (wav or mp3)
- words.json: output, list of {"word", "start", "end"} in seconds
- script.txt: OPTIONAL, the exact voice text. If given, the output words are the
  script's own words (correct spelling) with times taken from Whisper; words
  Whisper missed get times interpolated between their neighbours.
"""
import json
import re
import sys
import difflib

from faster_whisper import WhisperModel


def norm(w):
    return re.sub(r"[^\wऀ-ॿ]", "", w).lower()


def whisper_words(audio):
    model = WhisperModel("small", device="cpu", compute_type="int8", local_files_only=True)
    if isinstance(audio, str):  # decode with ffmpeg: PyAV's decoder breaks on this PC
        import subprocess, numpy as np
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True, check=True).stdout
        audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    segments, _ = model.transcribe(
        audio, language="hi", word_timestamps=True, vad_filter=False, beam_size=5
    )
    out = []
    for seg in segments:
        for w in seg.words or []:
            t = w.word.strip()
            if t:
                out.append({"word": t, "start": round(w.start, 3), "end": round(w.end, 3)})
    return out


def align_to_script(heard, script_text):
    words = script_text.split()
    a = [norm(w["word"]) for w in heard]
    b = [norm(w) for w in words]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    res = [None] * len(words)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            h = heard[blk.a + k]
            res[blk.b + k] = [h["start"], h["end"]]
    # interpolate the gaps
    end_total = heard[-1]["end"] if heard else 0.0
    i = 0
    while i < len(res):
        if res[i] is not None:
            i += 1
            continue
        j = i
        while j < len(res) and res[j] is None:
            j += 1
        t0 = res[i - 1][1] if i > 0 else 0.0
        t1 = res[j][0] if j < len(res) else end_total
        n = j - i
        step = (t1 - t0) / n if n else 0
        for k in range(n):
            res[i + k] = [round(t0 + step * k, 3), round(t0 + step * (k + 1), 3)]
        i = j
    return [{"word": w, "start": r[0], "end": r[1]} for w, r in zip(words, res)]


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    audio, out_path = sys.argv[1], sys.argv[2]
    heard = whisper_words(audio)
    if len(sys.argv) > 3:
        with open(sys.argv[3], encoding="utf-8") as f:
            result = align_to_script(heard, f.read())
    else:
        result = heard
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"{len(result)} words, ends at {result[-1]['end'] if result else 0}s -> {out_path}")


if __name__ == "__main__":
    main()

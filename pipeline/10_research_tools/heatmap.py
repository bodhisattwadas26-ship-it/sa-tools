"""'Most replayed' heat map without yt-dlp: YouTube's public web JSON (youtubei/v1/next), stdlib only.

The bot check that blocks yt-dlp on datacenter IPs sits on the *player* (stream) request;
the heat map lives in the /next response (same JSON the watch page embeds), so try that,
then the watch page HTML. Output matches yt-dlp's info["heatmap"]: [{start_time, end_time, value}].

usage: python heatmap.py <video_id> [...]   -> prints JSON {id: heatmap|null}
"""
import json
import re
import sys
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CTX = {"client": {"clientName": "WEB", "clientVersion": "2.20241210.01.00", "hl": "en", "gl": "IN"}}


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def parse(data):
    """Heat map from a /next or ytInitialData JSON, or None."""
    for d in _walk(data):
        ml = d.get("markersList")  # new format (macroMarkersListEntity)
        if isinstance(ml, dict) and ml.get("markerType") == "MARKER_TYPE_HEATMAP" and ml.get("markers"):
            return [{"start_time": int(m["startMillis"]) / 1000,
                     "end_time": (int(m["startMillis"]) + int(m["durationMillis"])) / 1000,
                     "value": float(m["intensityScoreNormalized"])} for m in ml["markers"]]
        hm = d.get("heatmapRenderer")  # older format
        if isinstance(hm, dict) and hm.get("heatMarkers"):
            out = []
            for x in hm["heatMarkers"]:
                r = x.get("heatMarkerRenderer") or {}
                s = int(r.get("timeRangeStartMillis", 0))
                out.append({"start_time": s / 1000, "end_time": (s + int(r.get("markerDurationMillis", 0))) / 1000,
                            "value": float(r.get("heatMarkerIntensityScoreNormalized", 0))})
            return out
    return None


def _open(req, timeout=20):
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def via_next(vid):
    body = json.dumps({"context": CTX, "videoId": vid}).encode()
    req = urllib.request.Request("https://www.youtube.com/youtubei/v1/next?prettyPrint=false", body,
                                 {"Content-Type": "application/json", "User-Agent": UA,
                                  "X-Youtube-Client-Name": "1", "X-Youtube-Client-Version": CTX["client"]["clientVersion"]})
    return parse(json.loads(_open(req)))


def via_watch(vid):
    req = urllib.request.Request(f"https://www.youtube.com/watch?v={vid}&hl=en",
                                 headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
                                          "Cookie": "CONSENT=YES+1; SOCS=CAI"})  # consent page only, not a login
    html = _open(req)
    if "confirm you" in html and "not a bot" in html:
        raise RuntimeError("bot check page")
    m = re.search(r"ytInitialData\s*=\s*(\{.+?\});\s*</script>", html, re.S)
    return parse(json.loads(m.group(1))) if m else None


def get(vid):
    """Heat map list or None (no heat map / blocked). Never raises."""
    for f in (via_next, via_watch):  # watch page only if /next itself failed (it rate-limits sooner)
        try:
            return f(vid)
        except Exception as e:  # noqa: BLE001
            print(f"  ! heatmap {f.__name__} {vid}: {str(e)[:120]}", file=sys.stderr)
    return None


if __name__ == "__main__":
    print(json.dumps({v: get(v) for v in sys.argv[1:]}))

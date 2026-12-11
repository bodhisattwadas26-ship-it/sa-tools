"""YouTube Data API uploader (videos.insert, resumable). Uses only stdlib + requests.

  python upload_api.py auth                 one-time browser consent -> secrets\\token_upload.json
  python upload_api.py check                dry run: refresh token, show channel + scopes + default tags (uploads nothing)
  python upload_api.py tags                 rebuild default_tags.txt from the tags shared by the last uploads
  python upload_api.py upload FILE.mp4 --title "..." --desc-file desc.txt --extra-tag "emu war"

Uploads are always PRIVATE, AI label on (containsSyntheticMedia), not made for kids, category left to YouTube.
Never prints tokens or the client secret. secrets\\token.json (analytics) is never touched.
"""
import argparse, base64, hashlib, http.server, json, os, secrets as rnd, sys, time, urllib.parse, webbrowser
import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
SECRETS = os.path.join(os.path.dirname(ROOT), "secrets")
CLIENT = os.path.join(SECRETS, "client_secret.json")
TOKEN = os.path.join(SECRETS, "token_upload.json")
DEFAULT_TAGS = os.path.join(ROOT, "default_tags.txt")
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
API = "https://www.googleapis.com/youtube/v3"


def client():
    if os.environ.get("YT_CLIENT_ID"):  # cloud: GitHub secrets (same OAuth client as the analytics jobs)
        return {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"]}
    c = json.load(open(CLIENT, encoding="utf-8"))
    return c.get("installed") or c.get("web")


def auth():
    c = client()
    verifier = rnd.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = rnd.token_urlsafe(16)
    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" in q or "error" in q:
                got.update({k: v[0] for k, v in q.items()})
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write("Done. You can close this tab.".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    redirect = f"http://127.0.0.1:{srv.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent", "state": state,
        "code_challenge": challenge, "code_challenge_method": "S256"})
    print("Opening the Google consent page in your browser. Pick the channel's Google account and allow access.")
    print("If no browser opens, copy this link:\n" + url)
    webbrowser.open(url)
    while not got:
        srv.handle_request()
    if got.get("state") != state or "code" not in got:
        sys.exit("Consent failed or was cancelled: " + got.get("error", "state mismatch"))
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "code": got["code"], "client_id": c["client_id"], "client_secret": c["client_secret"],
        "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier}, timeout=30)
    r.raise_for_status()
    tok = r.json()
    if "refresh_token" not in tok:
        sys.exit("Google returned no refresh token; run auth again.")
    json.dump({"refresh_token": tok["refresh_token"], "scope": tok.get("scope", "")}, open(TOKEN, "w"))
    print("Saved secrets\\token_upload.json. Scopes:", tok.get("scope"))


def access_token():
    if os.environ.get("YOUTUBE_UPLOAD_TOKEN"):  # cloud: GitHub secret holding token_upload.json
        c, t = client(), json.loads(os.environ["YOUTUBE_UPLOAD_TOKEN"])
    elif not os.path.exists(TOKEN):
        sys.exit("No secrets\\token_upload.json yet: run  upload_api.bat auth  once.")
    else:
        c, t = client(), json.load(open(TOKEN))
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "refresh_token": t["refresh_token"], "client_id": c["client_id"], "client_secret": c["client_secret"],
        "grant_type": "refresh_token"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"Token refresh failed ({r.status_code}): {r.json().get('error')}. Run  upload_api.bat auth  again.")
    return r.json()["access_token"], r.json().get("scope", "")


def get(tok, path, **params):
    r = requests.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    return r.json()


def tag_chars(tags):
    # YouTube's 500 limit: tags joined by commas, a tag with a space counts its 2 quotes too
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(len(tags) - 1, 0)


def read_default_tags():
    if not os.path.exists(DEFAULT_TAGS):
        sys.exit("default_tags.txt missing: run  upload_api.bat tags  first.")
    return [l.strip() for l in open(DEFAULT_TAGS, encoding="utf-8") if l.strip()]


def build_tags(extra):
    tags = read_default_tags()
    if extra and extra.lower() not in {t.lower() for t in tags}:
        if tag_chars(tags + [extra]) <= 500:
            tags.append(extra)
        else:
            print(f"Extra tag '{extra}' skipped: over the 500-character limit.")
    return tags


def tags_cmd():
    tok, _ = access_token()
    uploads = get(tok, "channels", part="contentDetails", mine="true")["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = get(tok, "playlistItems", part="contentDetails", playlistId=uploads, maxResults=10)["items"]
    items.sort(key=lambda i: i["contentDetails"].get("videoPublishedAt", ""), reverse=True)
    ids = [i["contentDetails"]["videoId"] for i in items]
    tags = {v["id"]: v["snippet"].get("tags", []) for v in get(tok, "videos", part="snippet", id=",".join(ids))["items"]}
    lists = [tags[i] for i in ids if tags.get(i)][:2]
    if len(lists) < 2:
        sys.exit("Not enough tagged uploads to find the default tags.")
    # shortcut: defaults = tags shared by the 2 newest uploads (each story tag is unique); rerun after changing defaults in Studio
    common = [t for t in lists[0] if t in lists[1]]
    open(DEFAULT_TAGS, "w", encoding="utf-8").write("\n".join(common) + "\n")
    print(f"default_tags.txt: {len(common)} tags shared by {len(lists)} uploads, {tag_chars(common)}/500 chars.")


def check():
    tok, scope = access_token()
    ch = get(tok, "channels", part="snippet", mine="true")["items"][0]
    ok = "youtube.upload" in scope
    print("Channel:", ch["snippet"]["title"], f"({ch['id']})")
    print("Upload scope:", "YES" if ok else "NO - run  upload_api.bat auth")
    if os.path.exists(DEFAULT_TAGS):
        t = read_default_tags()
        print(f"Default tags: {len(t)} ({tag_chars(t)}/500 chars)")
    else:
        print("Default tags: default_tags.txt missing (run  upload_api.bat tags)")
    sys.exit(0 if ok else 1)


def upload(a):
    assert os.path.getsize(a.file) > 0, "empty video file"
    desc = open(a.desc_file, encoding="utf-8").read().strip()
    assert 0 < len(a.title) <= 100, "title must be 1-100 characters"
    assert len(desc.encode("utf-8")) <= 5000 and "<" not in desc and ">" not in desc, "description too long or has < >"
    body = {
        "snippet": {"title": a.title, "description": desc, "tags": build_tags(a.extra_tag),
                    "defaultLanguage": "hi-Latn", "defaultAudioLanguage": "hi"},  # Hindi audio; title/desc = Hindi (Latin)
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }
    tok, _ = access_token()
    size = os.path.getsize(a.file)
    def start():
        return requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                             json=body, timeout=60, headers={"Authorization": f"Bearer {tok}",
                             "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    r = start()
    if r.status_code == 400 and "anguage" in r.text:  # hi-Latn is not in i18nLanguages; fall back to plain Hindi
        print("hi-Latn refused, using defaultLanguage=hi")
        body["snippet"]["defaultLanguage"] = "hi"
        r = start()
    if r.status_code != 200:
        sys.exit(f"Upload start failed ({r.status_code}): {r.text[:400]}")
    url, sent, tries = r.headers["Location"], 0, 0
    chunk = 8 * 1024 * 1024
    with open(a.file, "rb") as f:
        while True:
            f.seek(sent)
            data = f.read(chunk)
            hdr = {"Authorization": f"Bearer {tok}", "Content-Range": f"bytes {sent}-{sent + len(data) - 1}/{size}"}
            try:
                r = requests.put(url, data=data, headers=hdr, timeout=300)
            except requests.RequestException as e:
                r = None; err = str(e)
            if r is not None and r.status_code in (200, 201):
                v = r.json(); break
            if r is not None and r.status_code == 308:
                rng = r.headers.get("Range")
                sent = int(rng.split("-")[1]) + 1 if rng else 0
                tries = 0
                print(f"  {sent * 100 // size}%", flush=True)
                continue
            tries += 1
            if tries > 5 or (r is not None and r.status_code < 500):
                sys.exit(f"Upload failed: {r.status_code if r is not None else err} {r.text[:400] if r is not None else ''}")
            time.sleep(2 ** tries)
            q = requests.put(url, headers={"Authorization": f"Bearer {tok}", "Content-Range": f"bytes */{size}"}, timeout=60)
            if q.status_code in (200, 201):
                v = q.json(); break
            rng = q.headers.get("Range")
            sent = int(rng.split("-")[1]) + 1 if rng else 0
    s = v.get("status", {})
    print(f"VIDEO_ID={v['id']}")
    print(f"privacy={s.get('privacyStatus')} syntheticMedia={s.get('containsSyntheticMedia')} tags={len(v['snippet'].get('tags', []))}")
    print(f"Studio: https://studio.youtube.com/video/{v['id']}/edit")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["auth", "check", "tags", "upload"])
    p.add_argument("file", nargs="?")
    p.add_argument("--title"); p.add_argument("--desc-file"); p.add_argument("--extra-tag", default="")
    a = p.parse_args()
    if a.cmd == "upload" and not (a.file and a.title and a.desc_file):
        p.error("upload needs FILE --title --desc-file")
    assert tag_chars(["a b", "cd"]) == 8  # self-check of the 500-char rule
    {"auth": auth, "check": check, "tags": tags_cmd}.get(a.cmd, lambda: upload(a))()

"""Save the final MP4 into Google Drive  "Youtube automation by claude ai/videos"  (cloud runs).
  python drive_save.py auth        one-time, on the laptop next to upload_api.py: browser consent (drive.file =
                                   only files this script creates), creates a Drive folder "videos" and writes
                                   secrets\\token_drive.json {refresh_token, scope, folder_id}
  python drive_save.py save FILE   upload FILE into that folder (cloud: env DRIVE_UPLOAD_TOKEN = token_drive.json)
Never prints tokens. Uses the same OAuth client as upload_api.py.
"""
import json, os, sys
import requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # laptop embeddable Python skips the script dir
import upload_api as u

u.SCOPES = "https://www.googleapis.com/auth/drive.file"
u.TOKEN = os.path.join(u.SECRETS, "token_drive.json")


def access_token(t):
    c = u.client()
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "refresh_token": t["refresh_token"], "client_id": c["client_id"], "client_secret": c["client_secret"],
        "grant_type": "refresh_token"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"Drive token refresh failed ({r.status_code}): {r.json().get('error')}. Run  drive_save.py auth  again.")
    return r.json()["access_token"]


def auth():
    u.auth()  # writes {refresh_token, scope} to u.TOKEN
    t = json.load(open(u.TOKEN))
    r = requests.post("https://www.googleapis.com/drive/v3/files", headers={"Authorization": "Bearer " + access_token(t)},
                      json={"name": "videos", "mimeType": "application/vnd.google-apps.folder"}, timeout=30)
    r.raise_for_status()
    t["folder_id"] = r.json()["id"]
    json.dump(t, open(u.TOKEN, "w"))
    print("Saved secrets\\token_drive.json. Drive folder created: https://drive.google.com/drive/folders/" + t["folder_id"])
    print("Now drag that 'videos' folder into 'Youtube automation by claude ai' in Drive.")


def save(path):
    t = json.loads(os.environ["DRIVE_UPLOAD_TOKEN"]) if os.environ.get("DRIVE_UPLOAD_TOKEN") else json.load(open(u.TOKEN))
    h = {"Authorization": "Bearer " + access_token(t)}
    meta = {"name": os.path.basename(path), "parents": [t["folder_id"]]}
    r = requests.post("https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable", headers=h, json=meta, timeout=30)
    r.raise_for_status()
    with open(path, "rb") as f:
        r = requests.put(r.headers["Location"], headers=h, data=f, timeout=1800)
    r.raise_for_status()
    print("DRIVE_FILE_ID=" + r.json()["id"])


if __name__ == "__main__":
    {"auth": lambda: auth(), "save": lambda: save(sys.argv[2])}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()

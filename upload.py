import os, sys, shutil, pathlib, requests

QUEUE = pathlib.Path("videos")
DONE = pathlib.Path("uploaded")

videos = sorted(QUEUE.glob("*.mp4"))
if not videos:
    print("No videos waiting. Add .mp4 files to the videos folder.")
    sys.exit(0)

video = videos[0]
info = video.with_suffix(".txt")

# Optional text file: line 1 = title, remaining lines = description
title = video.stem.replace("_", " ").replace("-", " ")
description = ""
if info.exists():
    lines = info.read_text(encoding="utf-8-sig").strip().splitlines()
    if lines:
        title = lines[0]
        description = "\n".join(lines[1:]).strip()

# Get a fresh access token
r = requests.post("https://oauth2.googleapis.com/token", data={
    "client_id": os.environ["YT_CLIENT_ID"],
    "client_secret": os.environ["YT_CLIENT_SECRET"],
    "refresh_token": os.environ["YT_REFRESH_TOKEN"],
    "grant_type": "refresh_token",
}, timeout=60)
if not r.ok:
    sys.exit(f"Login failed: {r.text}")
token = r.json()["access_token"]

body = {
    "snippet": {
        "title": title[:100],
        "description": (description + "\n\n#Shorts").strip(),
        "categoryId": "24",  # Entertainment
    },
    "status": {
        "privacyStatus": "public",
        "selfDeclaredMadeForKids": False,
        # True = realistic AI-generated or altered content
        "containsSyntheticMedia": True,
    },
}

# Start the upload, then send the file
start = requests.post(
    "https://www.googleapis.com/upload/youtube/v3/videos",
    params={"uploadType": "resumable", "part": "snippet,status"},
    headers={"Authorization": f"Bearer {token}",
             "X-Upload-Content-Type": "video/mp4",
             "X-Upload-Content-Length": str(video.stat().st_size)},
    json=body, timeout=60)
if not start.ok:
    sys.exit(f"Could not start upload: {start.text}")

with video.open("rb") as f:
    done = requests.put(start.headers["Location"], data=f,
                        headers={"Content-Type": "video/mp4"}, timeout=900)
if not done.ok:
    sys.exit(f"Upload failed: {done.text}")

result = done.json()
print(f"Uploaded: https://youtube.com/shorts/{result['id']}")
print(f"Privacy: {result['status']['privacyStatus']}")

# Move the files so they are never uploaded twice
DONE.mkdir(exist_ok=True)
shutil.move(str(video), DONE / video.name)
if info.exists():
    shutil.move(str(info), DONE / info.name)

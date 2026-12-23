"""Cosmic Bites: script -> voice -> captions -> video -> quality check -> YouTube."""
import asyncio, json, os, pathlib, random, re, subprocess, sys, time
import requests, edge_tts

WORK = pathlib.Path("work"); WORK.mkdir(exist_ok=True)
HISTORY = pathlib.Path("history.txt")
MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
VOICE = "en-US-ChristopherNeural"
FINAL = WORK / "short.mp4"


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def write_script():
    used = HISTORY.read_text().splitlines()[-100:] if HISTORY.exists() else []
    prompt = f"""Write a YouTube Short for the space channel "Cosmic Bites".
One surprising, well-established space fact. No speculation, no invented numbers.
65 to 80 spoken words. Strong hook first. End by asking viewers to follow Cosmic Bites.
Do not repeat these topics: {used}
Return only JSON:
{{"title": "under 80 characters", "description": "2 sentences",
"hashtags": ["#space"],
"scenes": [{{"text": "narration", "search": "1-3 word NASA image search"}}]}}
Use 6 scenes."""
    for model in MODELS:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"responseMimeType": "application/json"}},
            timeout=120)
        if r.ok:
            return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        print(model, r.status_code, r.text[:300])
        time.sleep(20)
    raise RuntimeError("Gemini did not answer")


def get_image(query, path, seen):
    for q in (query, "nebula", "galaxy"):
        r = requests.get("https://images-api.nasa.gov/search",
                         params={"q": q, "media_type": "image"}, timeout=60)
        r.raise_for_status()
        items = r.json()["collection"]["items"][:25]
        random.shuffle(items)
        for item in items:
            nid = item["data"][0]["nasa_id"]
            if nid in seen:
                continue
            a = requests.get(f"https://images-api.nasa.gov/asset/{requests.utils.quote(nid)}", timeout=60)
            if not a.ok:
                continue
            urls = [x["href"] for x in a.json()["collection"]["items"]]
            for size in ("~large.jpg", "~orig.jpg", "~medium.jpg"):
                url = next((u for u in urls if u.lower().endswith(size)), None)
                if url:
                    img = requests.get(url.replace("http://", "https://"), timeout=120)
                    if img.ok:
                        path.write_bytes(img.content)
                        seen.add(nid)
                        return
    raise RuntimeError(f"No image for {query}")


async def speak(text, path):
    words = []
    tts = edge_tts.Communicate(text, VOICE, boundary="WordBoundary")
    with open(path, "wb") as f:
        async for c in tts.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                start = c["offset"] / 1e7
                words.append((start, start + c["duration"] / 1e7, c["text"]))
    return words


def stamp(t):
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}"


def write_captions(words, path):
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,DejaVu Sans,82,&H0000FFFF,&H00000000,&H64000000,-1,1,6,2,2,90,90,480,1

[Events]
Format: Layer, Start, End, Style, Text
"""
    lines = []
    for i in range(0, len(words), 3):
        group = words[i:i + 3]
        end = words[i + 3][0] if i + 3 < len(words) else group[-1][1] + 0.3
        text = " ".join(w[2] for w in group).upper().replace("{", "").replace("}", "")
        lines.append(f"Dialogue: 0,{stamp(group[0][0])},{stamp(end)},Cap,{text}")
    path.write_text(head + "\n".join(lines), encoding="utf-8")


def build_video(data):
    scenes = data["scenes"]
    voice = WORK / "voice.mp3"
    words = asyncio.run(speak(" ".join(s["text"] for s in scenes), voice))
    if not words:
        raise RuntimeError("No word timings from voice service")
    total = words[-1][1] + 0.8
    if not 20 <= total <= 40:
        raise RuntimeError(f"Length {total:.1f}s is outside 20-40s")
    write_captions(words, WORK / "captions.ass")

    counts = [len(s["text"].split()) for s in scenes]
    seen, clips = set(), []
    for i, (scene, n) in enumerate(zip(scenes, counts)):
        img, clip = WORK / f"{i}.jpg", WORK / f"{i}.mp4"
        get_image(scene["search"], img, seen)
        frames = round(total * n / sum(counts) * 60)
        run("ffmpeg", "-y", "-i", str(img), "-vf",
            "scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
            f"zoompan=z='1+0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s=1080x1920:fps=60,setsar=1",
            "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "16", "-pix_fmt", "yuv420p", str(clip))
        clips.append(f"file '{clip.name}'")
    (WORK / "list.txt").write_text("\n".join(clips))
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "list.txt"),
        "-i", str(voice), "-vf", f"ass={WORK / 'captions.ass'}",
        "-af", "loudnorm=I=-14:TP=-1.5,apad", "-t", f"{total:.2f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(FINAL))


def check_quality():
    info = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-show_format",
                          "-of", "json", str(FINAL)).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    length = float(info["format"]["duration"])
    log = run("ffmpeg", "-i", str(FINAL), "-vf", "blackdetect=d=1",
              "-af", "volumedetect", "-f", "null", "-").stderr
    volume = re.search(r"mean_volume: (-?[\d.]+)", log)
    checks = {
        "1080x1920": (v["width"], v["height"]) == (1080, 1920),
        "60 fps": v["r_frame_rate"] == "60/1",
        "20-40 seconds": 20 <= length <= 40.1,
        "audible voice": bool(volume) and float(volume[1]) > -30,
        "no black gaps": "black_start" not in log,
    }
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    if not all(checks.values()):
        raise RuntimeError("Quality check failed")


def upload(data):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"],
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token"}, timeout=60)
    if not r.ok:
        sys.exit(f"Login failed: {r.text}")
    tags = list(dict.fromkeys(["#CosmicBites", "#Shorts"] + data["hashtags"]))[:8]
    body = {
        "snippet": {
            "title": data["title"].replace("<", "").replace(">", "")[:100],
            "description": f"{data['description']}\n\nImages: NASA\n\n{' '.join(tags)}",
            "tags": ["cosmic bites", "space", "space facts", "astronomy", "shorts"],
            "categoryId": "28"},
        "status": {"privacyStatus": os.environ.get("PRIVACY") or "public",
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}}
    start = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={"Authorization": f"Bearer {r.json()['access_token']}",
                 "X-Upload-Content-Type": "video/mp4"}, json=body, timeout=60)
    if not start.ok:
        sys.exit(f"Could not start upload: {start.text}")
    with FINAL.open("rb") as f:
        done = requests.put(start.headers["Location"], data=f,
                            headers={"Content-Type": "video/mp4"}, timeout=900)
    if not done.ok:
        sys.exit(f"Upload failed: {done.text}")
    print(f"Uploaded: https://youtube.com/shorts/{done.json()['id']}")
    with HISTORY.open("a") as h:
        h.write(data["title"].replace("\n", " ") + "\n")


def main():
    for attempt in range(1, 4):
        try:
            data = write_script()
            print("Title:", data["title"])
            build_video(data)
            check_quality()
            break
        except Exception as e:
            print(f"Attempt {attempt} failed: {e}")
            if isinstance(e, subprocess.CalledProcessError):
                print(e.stderr[-2000:])
    else:
        sys.exit("No video passed. Nothing was uploaded.")
    upload(data)


if __name__ == "__main__":
    main()

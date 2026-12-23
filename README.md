# Cosmic Bites Auto Shorts

Every day: writes a space fact, adds voice and captions, builds a 1080×1920 60 fps video from NASA images, checks it, and uploads it to YouTube.

## Files
- `main.py`
- `.github/workflows/upload.yml`

## Google and YouTube setup
1. At console.cloud.google.com, create a project and enable **YouTube Data API v3**.
2. In **Google Auth Platform**, choose **External**, then **Publish app**.
3. Create a **Web application** client with redirect URI `https://developers.google.com/oauthplayground`.
4. In the OAuth Playground, open the gear, tick **Use your own OAuth credentials**, authorize the scope `https://www.googleapis.com/auth/youtube.upload`, and copy the refresh token.
5. Create a free Gemini API key at aistudio.google.com.

## Secrets (Settings → Secrets and variables → Actions)
- `GEMINI_API_KEY`
- `YT_CLIENT_ID`
- `YT_CLIENT_SECRET`
- `YT_REFRESH_TOKEN`

## Run
**Actions → Cosmic Bites → Run workflow**. Manual runs upload as **private** by default. Scheduled runs upload as **public**. Download the `short` artifact to watch the video.

## Notes
- The quality check is technical only. It does not check that facts are true or that images match.
- If a run shows `invalid_grant`, get a new refresh token.

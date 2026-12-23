# YouTube Shorts Auto Uploader

GitHub Actions uploads one video from this repository to YouTube every day. It does not create videos.

## Files

| Path | Purpose |
|---|---|
| `upload.py` | Uploads the next video |
| `.github/workflows/upload.yml` | Runs the upload daily |
| `videos/` | Videos waiting to be posted |
| `uploaded/` | Videos already posted (created automatically) |

## 1. Google setup

At [console.cloud.google.com](https://console.cloud.google.com), signed in with your channel’s Gmail:

1. Create a new project.
2. Enable **YouTube Data API v3**.
3. Open **Google Auth Platform**, fill in the app name and emails, and choose **External**.
4. Under **Audience**, select **Publish app**. In Testing mode your login expires after 7 days.
5. Under **Clients**, create a **Web application** client with this redirect URI: `https://developers.google.com/oauthplayground`
6. Copy the **Client ID** and **Client secret**.

## 2. Get the refresh token

1. Open [OAuth Playground](https://developers.google.com/oauthplayground).
2. Tap the gear icon, tick **Use your own OAuth credentials**, and paste your Client ID and secret.
3. Enter the scope `https://www.googleapis.com/auth/youtube.upload` and tap **Authorize APIs**.
4. Choose your channel. On the “unverified app” warning, tap **Advanced** and continue.
5. Tap **Exchange authorization code for tokens** and copy the **refresh token**.

## 3. Add secrets

In this repository: **Settings → Secrets and variables → Actions → New repository secret**

- `YT_CLIENT_ID`
- `YT_CLIENT_SECRET`
- `YT_REFRESH_TOKEN`

Never put these values in a code file.

## 4. Add videos

1. Create `videos/episode1.txt`. Line 1 is the title, the rest is the description.
2. Upload `videos/episode1.mp4` with the same name.

Videos post in alphabetical order, so number them `episode01`, `episode02`, and so on.

- Use vertical or square video, up to 3 minutes.
- Use lowercase `.mp4`.
- The browser upload limit on GitHub is 25 MB per file.

## 5. Test

Go to **Actions → Upload Short → Run workflow**. This posts a **public** video. A green tick means success, and the log shows the link.

## Settings

- **Time:** edit `cron: "30 12 * * *"` in `upload.yml`. It uses UTC, and runs can be late.
- **Privacy:** change `"public"` in `upload.py` to `"private"` for testing.
- **AI label:** set `containsSyntheticMedia` to `False` if your videos are not realistic AI or altered content.

## Problems

| Message | Fix |
|---|---|
| `Login failed` / `invalid_grant` | Get a new refresh token (step 2) and update the secret |
| `No videos waiting` | Add an `.mp4` to `videos/` |
| `quotaExceeded` or `uploadLimitExceeded` | Wait a day and run again |
| Error at “Save progress” | The video may already be posted. Move it to `uploaded/` or delete it before the next run |

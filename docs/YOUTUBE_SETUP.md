# Connecting your YouTube channel

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen and add your own Google account as a test user.
3. Create an **OAuth client ID** of type **Desktop app** and download the JSON file.
4. In ZervxAiEditor, open **YouTube Studio**, choose that file and connect.
5. Use **Show channel** to verify the connected channel and **List my videos** to view
   recent uploads. Enter a listed video ID and choose **Open selected video** to view it.
6. To switch Google accounts, open **Settings → Change YouTube account**, confirm the
   disconnect, then return to **YouTube Studio → Connect** and choose the other account.

Keep the JSON file private and never commit it. Tokens are encrypted with Windows DPAPI.
The app requests YouTube upload and read-only access; Google sign-in happens in your
browser, and the app never asks for your Google password.

## Editing videos already on YouTube

The YouTube Data API can list your channel's videos and upload finished files, but it does
not provide a downloadable source-video file. To edit an existing upload, use YouTube's
supported download/export options where available, or use your original local video file,
then import that file in **AI Video Editor**. ZervxAiEditor can then process/export the
local file and send the finished result through the publishing queue. It does not bypass
YouTube access controls or download videos by scraping.

Notes:
- While the consent screen is in "Testing", Google expires sign-ins after a few days.
- Google applies quotas and may limit uploads from projects that have not passed its
  audit (for example, keeping them private). Check each video's visibility after upload.

# Connecting your YouTube channel

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen and add your own Google account as a test user.
3. Create an **OAuth client ID** of type **Desktop app** and download the JSON file.
4. In ZervxAiEditor, open **YouTube Studio**, choose that file and connect.
5. Use **Show channel** to verify the connected channel and **List my videos** to view
   recent uploads. Choose a video from the channel-video dropdown and select it; its title
   and ID are filled in for the editing/publishing workflow. Use **Open selected video** to
   view it, or **Import local original** to load your local source into AI Video Editor.
6. Edit the local source, export the finished video, then add that exported file to the
   publishing queue. Review the title, description, visibility and made-for-kids setting;
   publishing always asks for confirmation first.
7. To switch Google accounts, open **Settings → Change YouTube account**, confirm the
   disconnect, then return to **YouTube Studio → Connect** and choose the other account.

Keep the JSON file private and never commit it. Tokens are encrypted with Windows DPAPI.
The app requests YouTube upload and read-only access; Google sign-in happens in your
browser, and the app never asks for your Google password.

## Editing videos already on YouTube

The YouTube Data API can list your channel's videos and upload finished files, but it does
not provide a downloadable source-video file. The dropdown selects the channel item; the
**Import local original** action asks you to choose a local copy you already have. Use
YouTube's supported download/export options where available, or your original local file.
ZervxAiEditor processes that local file and uploads the finished export through the queue.
It does not bypass YouTube access controls or download videos by scraping.

Notes:
- While the consent screen is in "Testing", Google expires sign-ins after a few days.
- Google applies quotas and may limit uploads from projects that have not passed its
  audit (for example, keeping them private). Check each video's visibility after upload.

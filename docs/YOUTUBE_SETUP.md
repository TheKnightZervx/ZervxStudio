# Connecting your YouTube channel

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Configure the OAuth consent screen and add your own Google account as a test user.
3. Create an **OAuth client ID** of type **Desktop app** and download the JSON file.
4. In ZervxAiEditor, open **YouTube Studio**, choose that file and connect.

Keep the JSON file private and never commit it. Tokens are encrypted with Windows DPAPI.

Notes:
- While the consent screen is in "Testing", Google expires sign-ins after a few days.
- Google applies quotas and may limit uploads from projects that have not passed its
  audit (for example, keeping them private). Check each video's visibility after upload.

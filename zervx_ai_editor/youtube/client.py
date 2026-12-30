"""Official YouTube Data API v3 over HTTPS: sign-in, channel, upload and status.

Sign-in happens in your browser on Google's page. This program never sees a password.
"""
import base64
import datetime
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from zervx_ai_editor.core.jobs import JobControl
from zervx_ai_editor.youtube.tokens import TokenStore, YouTubeError

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
SCOPES = ("https://www.googleapis.com/auth/youtube.upload "
          "https://www.googleapis.com/auth/youtube.readonly")
CHUNK = 8 * 1024 * 1024        # must be a multiple of 256 KiB


@dataclass
class Upload:
    path: Path
    title: str
    description: str = ""
    tags: list = field(default_factory=list)
    privacy: str = "private"
    publish_at: datetime.datetime | None = None
    made_for_kids: bool | None = None
    category: str = "22"

    def body(self) -> dict:
        if (not isinstance(self.title, str) or not self.title.strip()
                or len(self.title) > 100 or any(c in self.title for c in "<>")):
            raise YouTubeError("The title needs 1-100 characters, without < or >.")
        if (not isinstance(self.description, str) or len(self.description.encode()) > 5000
                or any(c in self.description for c in "<>")):
            raise YouTubeError("The description is too long or contains < or >.")
        if not isinstance(self.tags, list) or any(not isinstance(tag, str) for tag in self.tags):
            raise YouTubeError("Tags must be a list of text values.")
        if self.privacy not in ("private", "unlisted", "public"):
            raise YouTubeError("Visibility must be private, unlisted or public.")
        if not isinstance(self.made_for_kids, bool):
            raise YouTubeError("Say whether this video is made for kids.")
        if (self.publish_at is not None
                and not isinstance(self.publish_at, datetime.datetime)):
            raise YouTubeError("The scheduled publish time must be a date and time.")
        status = {"privacyStatus": self.privacy,
                  "selfDeclaredMadeForKids": bool(self.made_for_kids)}
        if self.publish_at:
            when = self.publish_at.astimezone(datetime.timezone.utc)
            if when <= datetime.datetime.now(datetime.timezone.utc):
                raise YouTubeError("The scheduled time must be in the future.")
            if self.privacy != "private":
                raise YouTubeError("Scheduled videos must be private until they publish.")
            status["publishAt"] = when.strftime("%Y-%m-%dT%H:%M:%SZ")
        return {"snippet": {"title": self.title, "description": self.description,
                            "tags": self.tags, "categoryId": self.category},
                "status": status}


def read_client_file(path) -> tuple[str, str]:
    """Read the OAuth "Desktop app" JSON downloaded from Google Cloud Console."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))["installed"]
        return data["client_id"], data.get("client_secret", "")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise YouTubeError("Choose the OAuth 'Desktop app' client file from Google Cloud.") \
            from exc


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):   # 308 means "continue uploading", not a redirect
        return None


def _default_transport(method, url, headers, data):
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=300) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def _reason(body: bytes) -> str:
    try:
        error = json.loads(body)["error"]
        if isinstance(error, str):
            return error
        return (error.get("errors") or [{}])[0].get("reason") or error.get("message", "")
    except (ValueError, KeyError, TypeError, AttributeError):
        return "unknown error"


def _validate_upload_session(url: str) -> str:
    """Only send OAuth credentials to Google's expected resumable-upload endpoint."""
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except (TypeError, ValueError) as exc:
        raise YouTubeError("Google returned an invalid upload session URL.") from exc
    if (parsed.scheme != "https" or parsed.hostname != "www.googleapis.com"
            or port not in (None, 443) or parsed.username is not None
            or parsed.password is not None or parsed.path != "/upload/youtube/v3/videos"
            or not urllib.parse.parse_qs(parsed.query).get("upload_id")):
        raise YouTubeError("Google returned an unsafe upload session URL; no video data was sent.")
    return url


class YouTubeClient:
    def __init__(self, client_id, client_secret, store: TokenStore,
                 transport=_default_transport, sleep=time.sleep):
        self.client_id, self.client_secret = client_id, client_secret
        self.store, self.transport, self.sleep = store, transport, sleep

    # --- sign-in ---------------------------------------------------------
    def connect(self, open_browser=webbrowser.open, timeout=180,
                control: JobControl | None = None) -> None:
        verifier = secrets.token_urlsafe(64)
        state = secrets.token_urlsafe(24)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        answer: dict = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
                ok = query.get("state") == state
                if ok:
                    answer.update(query)
                self.send_response(200 if ok else 400)
                self.end_headers()
                self.wfile.write(b"You can close this window and return to ZervxAiEditor.")

            def log_message(self, *args):    # never log the code in the URL
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            server.timeout = 1
            redirect = f"http://127.0.0.1:{server.server_port}"
            open_browser(AUTH_URL + "?" + urllib.parse.urlencode({
                "client_id": self.client_id, "redirect_uri": redirect, "response_type": "code",
                "scope": SCOPES, "state": state, "code_challenge": challenge,
                "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent select_account"}))
            deadline = time.monotonic() + timeout
            while not answer and time.monotonic() < deadline:
                if control:
                    control.checkpoint()
                server.handle_request()
        if "code" not in answer:
            raise YouTubeError("Sign-in was cancelled or timed out.")
        self._token_request({"grant_type": "authorization_code", "code": answer["code"],
                             "redirect_uri": redirect, "code_verifier": verifier})

    def _token_request(self, fields: dict) -> str:
        fields = {**fields, "client_id": self.client_id, "client_secret": self.client_secret}
        status, _, body = self.transport(
            "POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"},
            urllib.parse.urlencode(fields).encode())
        if status != 200:
            raise YouTubeError(f"Google sign-in failed ({_reason(body)}). Connect again.")
        token = json.loads(body)
        saved = self.store.load() or {}
        saved.update(token)
        saved["expires_at"] = time.time() + int(token.get("expires_in", 3600)) - 60
        self.store.save(saved)
        return saved["access_token"]

    def access_token(self) -> str:
        token = self.store.load()
        if not token:
            raise YouTubeError("Connect your YouTube channel first.")
        if token.get("expires_at", 0) > time.time():
            return token["access_token"]
        return self._token_request({"grant_type": "refresh_token",
                                    "refresh_token": token.get("refresh_token", "")})

    def disconnect(self) -> None:
        self.store.delete()

    # --- API -------------------------------------------------------------
    def _get(self, resource, **query) -> dict:
        status, _, body = self.transport(
            "GET", f"{API}/{resource}?{urllib.parse.urlencode(query)}",
            {"Authorization": "Bearer " + self.access_token()}, None)
        if status != 200:
            raise YouTubeError(f"YouTube refused the request: {_reason(body)}")
        return json.loads(body)

    def channel(self) -> dict:
        items = self._get("channels", part="snippet,statistics", mine="true").get("items")
        if not items:
            raise YouTubeError("This Google account has no YouTube channel.")
        stats = items[0].get("statistics", {})
        return {"id": items[0]["id"], "title": items[0]["snippet"]["title"],
                "subscribers": stats.get("subscriberCount", "hidden"),
                "videos": stats.get("videoCount", "0")}

    def my_videos(self, limit: int = 10) -> list[dict]:
        """Return recent uploads from the connected channel; never downloads media."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise YouTubeError("Video list limit must be between 1 and 50.")
        channels = self._get("channels", part="contentDetails", mine="true").get("items", [])
        if not channels:
            raise YouTubeError("This Google account has no YouTube channel.")
        uploads_id = channels[0].get("contentDetails", {}).get(
            "relatedPlaylists", {}).get("uploads")
        if not uploads_id:
            raise YouTubeError("YouTube did not return an uploads playlist for this channel.")
        items = self._get("playlistItems", part="snippet,contentDetails",
                          playlistId=uploads_id, maxResults=limit).get("items", [])
        videos = []
        for item in items:
            snippet = item.get("snippet", {})
            video_id = item.get("contentDetails", {}).get("videoId")
            if video_id:
                videos.append({
                    "video_id": video_id,
                    "title": snippet.get("title", "Untitled video"),
                    "published_at": snippet.get("publishedAt", ""),
                })
        return videos

    def video_status(self, video_id: str) -> dict:
        items = self._get("videos", part="status,processingDetails", id=video_id).get("items")
        if not items:
            raise YouTubeError("Video not found.")
        return {**items[0].get("status", {}),
                "processing": items[0].get("processingDetails", {}).get("processingStatus", "")}

    def upload(self, upload: Upload, *, approved: bool,
               control: JobControl | None = None) -> str:
        """Upload in resumable chunks and return the video id. Requires your approval."""
        if approved is not True:
            raise YouTubeError("Publishing needs your approval.")
        control = control or JobControl()
        body = json.dumps(upload.body()).encode()
        path = Path(upload.path)
        if not path.is_file() or not path.stat().st_size:
            raise YouTubeError(f"Video file not found or empty: {path}")
        size = path.stat().st_size
        status, headers, reply = self.transport(
            "POST", UPLOAD_URL + "?uploadType=resumable&part=snippet,status",
            {"Authorization": "Bearer " + self.access_token(),
             "Content-Type": "application/json; charset=UTF-8",
             "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/*"}, body)
        session = {k.lower(): v for k, v in headers.items()}.get("location")
        if status != 200 or not session:
            raise YouTubeError(f"Upload was not accepted: {_reason(reply)}")
        # The session URL is server-provided. Validate it before forwarding the
        # OAuth bearer token or any video bytes to that destination.
        session = _validate_upload_session(session)

        offset, failures, query = 0, 0, False
        with path.open("rb") as handle:
            while True:
                control.checkpoint()
                if query:           # ask how much arrived before resending
                    chunk, span = b"", f"bytes */{size}"
                else:
                    handle.seek(offset)
                    chunk = handle.read(CHUNK)
                    span = f"bytes {offset}-{offset + len(chunk) - 1}/{size}"
                try:
                    status, headers, reply = self.transport(
                        "PUT", session, {"Authorization": "Bearer " + self.access_token(),
                                         "Content-Range": span}, chunk)
                except OSError:
                    status, headers, reply = 503, {}, b""
                if status in (200, 201):
                    control.progress(1.0)
                    return json.loads(reply)["id"]
                if status == 308:
                    received = {k.lower(): v for k, v in headers.items()}.get("range")
                    new = int(received.rsplit("-", 1)[1]) + 1 if received else 0
                    if new > offset:
                        failures = 0
                    offset, query = new, False
                    control.progress(offset / size)
                    continue
                if status not in (500, 502, 503, 504):
                    raise YouTubeError(f"Upload failed: {_reason(reply)}")
                failures += 1
                if failures > 5:
                    raise YouTubeError("Upload kept failing. Check your connection and retry.")
                self.sleep(2 ** failures)
                query = True

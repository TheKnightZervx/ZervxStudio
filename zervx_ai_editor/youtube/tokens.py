"""Store OAuth tokens encrypted with Windows DPAPI (tied to your Windows account)."""
import json
import math
import os
from pathlib import Path

from zervx_ai_editor.core.errors import ZervxError


class YouTubeError(ZervxError):
    pass


def _dpapi(data: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise YouTubeError("Token storage needs Windows. Tokens are never saved unencrypted.")
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source, result = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    function = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise YouTubeError("Windows could not protect the sign-in data.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel = ctypes.WinDLL("kernel32")
        kernel.LocalFree.argtypes = [ctypes.c_void_p]
        kernel.LocalFree(result.data)


def _validate_token(token: object) -> dict:
    """Reject malformed decrypted data before the client can use it."""
    if not isinstance(token, dict):
        raise YouTubeError("Saved sign-in data is invalid. Disconnect and sign in again.")
    access_token = token.get("access_token")
    if not isinstance(access_token, str) or not access_token.strip():
        raise YouTubeError("Saved sign-in has no valid access token. Connect again.")
    refresh_token = token.get("refresh_token")
    if refresh_token is not None and (not isinstance(refresh_token, str) or not refresh_token):
        raise YouTubeError("Saved sign-in has an invalid refresh token. Connect again.")
    expires_at = token.get("expires_at", 0)
    try:
        valid_expiry = (not isinstance(expires_at, bool)
                        and isinstance(expires_at, (int, float))
                        and math.isfinite(expires_at))
    except (OverflowError, TypeError, ValueError):
        valid_expiry = False
    if not valid_expiry:
        raise YouTubeError("Saved sign-in has an invalid expiry. Connect again.")
    return token


class TokenStore:
    MAX_TOKEN_BYTES = 64 * 1024

    def __init__(self, path, protect=None, unprotect=None):
        self.path = Path(path)
        self._protect = protect or (lambda d: _dpapi(d, True))
        self._unprotect = unprotect or (lambda d: _dpapi(d, False))

    def save(self, token: dict) -> None:
        token = _validate_token(token)
        try:
            raw = json.dumps(token, allow_nan=False, separators=(",", ":")).encode("utf-8")
            if len(raw) > self.MAX_TOKEN_BYTES:
                raise YouTubeError("Sign-in data is unexpectedly large.")
            blob = self._protect(raw)
            if not isinstance(blob, bytes) or not blob:
                raise YouTubeError("Windows could not protect the sign-in data.")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_name(self.path.name + ".tmp")
            try:
                with temp.open("wb") as stream:
                    stream.write(blob)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temp, self.path)
            finally:
                temp.unlink(missing_ok=True)
        except YouTubeError:
            raise
        except (OSError, TypeError, ValueError, OverflowError) as exc:
            raise YouTubeError("Could not safely save the YouTube sign-in.") from exc

    def load(self) -> dict | None:
        if not self.path.exists():
            return None
        try:
            if self.path.stat().st_size > self.MAX_TOKEN_BYTES:
                raise YouTubeError("Saved sign-in data is unexpectedly large. Disconnect and sign in again.")
            raw = self._unprotect(self.path.read_bytes())
            if not isinstance(raw, (bytes, bytearray)) or len(raw) > self.MAX_TOKEN_BYTES:
                raise YouTubeError("Saved sign-in data is invalid. Disconnect and sign in again.")
            return _validate_token(json.loads(raw.decode("utf-8")))
        except YouTubeError:
            raise
        except (OSError, UnicodeError, ValueError, TypeError, OverflowError) as exc:
            raise YouTubeError("Saved sign-in cannot be read. Disconnect and sign in again.") \\
                from exc

    def delete(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
            self.path.with_name(self.path.name + ".tmp").unlink(missing_ok=True)
        except OSError as exc:
            raise YouTubeError("Could not remove the saved YouTube sign-in.") from exc

"""Store OAuth tokens encrypted with Windows DPAPI (tied to your Windows account)."""
import json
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


class TokenStore:
    def __init__(self, path, protect=None, unprotect=None):
        self.path = Path(path)
        self._protect = protect or (lambda d: _dpapi(d, True))
        self._unprotect = unprotect or (lambda d: _dpapi(d, False))

    def save(self, token: dict) -> None:
        blob = self._protect(json.dumps(token).encode())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(self.path.name + ".tmp")
        temp.write_bytes(blob)
        os.replace(temp, self.path)

    def load(self) -> dict | None:
        if not self.path.exists():
            return None
        try:
            return json.loads(self._unprotect(self.path.read_bytes()))
        except (ValueError, YouTubeError) as exc:
            raise YouTubeError("Saved sign-in cannot be read. Disconnect and sign in again.") \
                from exc

    def delete(self) -> None:
        self.path.unlink(missing_ok=True)

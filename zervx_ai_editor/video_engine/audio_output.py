"""PCM playback through the Windows waveOut API (ctypes; no extra dependency)."""
import ctypes
import os
import threading
import time

RATE, CHANNELS, SAMPLE_BYTES = 48000, 2, 2
FRAME_BYTES = CHANNELS * SAMPLE_BYTES
BYTES_PER_SECOND = RATE * FRAME_BYTES
MAX_QUEUED = 5
_DONE = 0x00000001


class AudioDeviceError(Exception):
    """No usable audio output. Preview continues without sound."""


class _Format(ctypes.Structure):
    _fields_ = [("tag", ctypes.c_uint16), ("channels", ctypes.c_uint16),
                ("rate", ctypes.c_uint32), ("bytes_per_second", ctypes.c_uint32),
                ("block_align", ctypes.c_uint16), ("bits", ctypes.c_uint16),
                ("extra", ctypes.c_uint16)]


class _Header(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("length", ctypes.c_uint32),
                ("recorded", ctypes.c_uint32), ("user", ctypes.c_size_t),
                ("flags", ctypes.c_uint32), ("loops", ctypes.c_uint32),
                ("next", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]


class _Time(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("value", ctypes.c_uint32), ("pad", ctypes.c_uint32)]


def _load_winmm():
    if os.name != "nt":
        raise AudioDeviceError("Sound preview needs Windows.")
    winmm = ctypes.WinDLL("winmm")
    handle, header = ctypes.c_void_p, ctypes.POINTER(_Header)
    winmm.waveOutOpen.argtypes = [ctypes.POINTER(handle), ctypes.c_uint32,
                                  ctypes.POINTER(_Format), ctypes.c_size_t, ctypes.c_size_t,
                                  ctypes.c_uint32]
    for name in ("waveOutPrepareHeader", "waveOutWrite", "waveOutUnprepareHeader"):
        getattr(winmm, name).argtypes = [handle, header, ctypes.c_uint32]
    winmm.waveOutGetPosition.argtypes = [handle, ctypes.POINTER(_Time), ctypes.c_uint32]
    for name in ("waveOutPause", "waveOutRestart", "waveOutReset", "waveOutClose"):
        getattr(winmm, name).argtypes = [handle]
    return winmm


class WaveOutPlayer:
    """48 kHz stereo 16-bit output. Safe to call from several threads."""

    def __init__(self, winmm=None):
        self._winmm = winmm or _load_winmm()
        self._lock = threading.RLock()
        self._queued = []                 # (header, buffer) still owned by Windows
        self._handle = ctypes.c_void_p()
        fmt = _Format(1, CHANNELS, RATE, BYTES_PER_SECOND, FRAME_BYTES, 8 * SAMPLE_BYTES, 0)
        code = self._winmm.waveOutOpen(ctypes.byref(self._handle), 0xFFFFFFFF,
                                       ctypes.byref(fmt), 0, 0, 0)
        if code:
            raise AudioDeviceError(f"No audio output device is available (error {code}).")

    def _collect(self):
        while self._queued and self._queued[0][0].flags & _DONE:
            header, _ = self._queued.pop(0)
            self._winmm.waveOutUnprepareHeader(self._handle, ctypes.byref(header),
                                               ctypes.sizeof(header))

    def write(self, data: bytes, stop: threading.Event) -> bool:
        """Queue one block, waiting while the device is full. False if stopped."""
        while not stop.is_set():
            with self._lock:
                if self._handle is None:
                    return False
                self._collect()
                if len(self._queued) < MAX_QUEUED:
                    buffer = ctypes.create_string_buffer(data, len(data))
                    header = _Header(data=ctypes.cast(buffer, ctypes.c_void_p), length=len(data))
                    size = ctypes.sizeof(header)
                    code = self._winmm.waveOutPrepareHeader(self._handle, ctypes.byref(header),
                                                            size)
                    if not code:
                        self._queued.append((header, buffer))
                        code = self._winmm.waveOutWrite(self._handle, ctypes.byref(header), size)
                    if code:
                        raise AudioDeviceError(f"The audio device stopped (error {code}).")
                    return True
            time.sleep(0.01)
        return False

    def position(self) -> float:
        """Seconds of sound actually played."""
        with self._lock:
            if self._handle is None:
                return 0.0
            now = _Time(type=4)           # ask for bytes; drivers may answer differently
            if self._winmm.waveOutGetPosition(self._handle, ctypes.byref(now),
                                              ctypes.sizeof(now)):
                raise AudioDeviceError("The audio device stopped responding.")
            per_second = {1: 1000, 2: RATE, 4: BYTES_PER_SECOND}.get(now.type)
            if per_second is None:
                raise AudioDeviceError("The audio device reports an unknown time format.")
            return now.value / per_second

    def pause(self):
        with self._lock:
            if self._handle is not None:
                self._winmm.waveOutPause(self._handle)

    def resume(self):
        with self._lock:
            if self._handle is not None:
                self._winmm.waveOutRestart(self._handle)

    def close(self):
        with self._lock:
            if self._handle is None:
                return
            self._winmm.waveOutReset(self._handle)     # returns every queued buffer
            for header, _ in self._queued:
                self._winmm.waveOutUnprepareHeader(self._handle, ctypes.byref(header),
                                                   ctypes.sizeof(header))
            self._queued.clear()
            self._winmm.waveOutClose(self._handle)
            self._handle = None

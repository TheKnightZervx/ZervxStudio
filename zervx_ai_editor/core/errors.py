"""Errors whose messages are safe and useful to show to the user."""


class ZervxError(Exception):
    """Base class for expected, explainable failures."""


class ConfigError(ZervxError):
    pass


class MediaError(ZervxError):
    pass


class FFmpegNotFoundError(MediaError):
    pass


class FFmpegError(MediaError):
    pass


class CancelledError(ZervxError):
    pass

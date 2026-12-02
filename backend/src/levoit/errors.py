"""Errors shown to API clients, and their classification from VeSync failures."""

from enum import StrEnum
from http import HTTPStatus

from aiohttp import ClientError
from pyvesync.utils.errors import (
    VeSyncError,
    VeSyncLoginError,
    VeSyncRateLimitError,
    VeSyncServerError,
    VeSyncTokenError,
)


class ErrorCode(StrEnum):
    SIGNED_OUT = "signed_out"
    SIGN_IN_REJECTED = "sign_in_rejected"
    DEVICE_NOT_FOUND = "device_not_found"
    DEVICE_OFFLINE = "device_offline"
    DISPLAY_FOLLOWS_LIGHT_DETECTION = "display_follows_light_detection"
    TIMER_ACTIVE = "timer_active"
    TIMER_MISSING = "timer_missing"
    RATE_LIMITED = "rate_limited"
    VESYNC_REJECTED = "vesync_rejected"
    VESYNC_UNREACHABLE = "vesync_unreachable"
    VESYNC_TIMEOUT = "vesync_timeout"


HTTP_STATUS = {
    ErrorCode.SIGNED_OUT: HTTPStatus.UNAUTHORIZED,
    ErrorCode.SIGN_IN_REJECTED: HTTPStatus.UNAUTHORIZED,
    ErrorCode.DEVICE_NOT_FOUND: HTTPStatus.NOT_FOUND,
    ErrorCode.DEVICE_OFFLINE: HTTPStatus.SERVICE_UNAVAILABLE,
    ErrorCode.DISPLAY_FOLLOWS_LIGHT_DETECTION: HTTPStatus.CONFLICT,
    ErrorCode.TIMER_ACTIVE: HTTPStatus.CONFLICT,
    ErrorCode.TIMER_MISSING: HTTPStatus.CONFLICT,
    ErrorCode.RATE_LIMITED: HTTPStatus.TOO_MANY_REQUESTS,
    ErrorCode.VESYNC_REJECTED: HTTPStatus.BAD_GATEWAY,
    ErrorCode.VESYNC_UNREACHABLE: HTTPStatus.BAD_GATEWAY,
    ErrorCode.VESYNC_TIMEOUT: HTTPStatus.GATEWAY_TIMEOUT,
}


class LevoitError(Exception):
    """A failure with a stable code and a message suitable for display."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def classify(error: Exception) -> LevoitError | None:
    """Translate a failure of a VeSync operation, or return None for an unexpected one."""
    if isinstance(error, LevoitError):
        return error
    if isinstance(error, VeSyncRateLimitError):
        return LevoitError(
            ErrorCode.RATE_LIMITED,
            "VeSync is limiting requests. Wait a minute before trying again.",
        )
    # A token error escapes pyvesync only after its automatic re-login failed.
    if isinstance(error, VeSyncLoginError | VeSyncTokenError):
        return LevoitError(ErrorCode.SIGNED_OUT, "VeSync ended the session. Sign in again.")
    if isinstance(error, TimeoutError):
        return LevoitError(ErrorCode.VESYNC_TIMEOUT, "VeSync took too long to respond.")
    if isinstance(error, VeSyncServerError | ClientError):
        return LevoitError(ErrorCode.VESYNC_UNREACHABLE, "Could not reach VeSync.")
    if isinstance(error, VeSyncError):
        return LevoitError(
            ErrorCode.VESYNC_REJECTED,
            "VeSync returned an error or an unreadable response.",
        )
    return None

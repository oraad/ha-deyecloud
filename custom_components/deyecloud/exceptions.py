"""Exceptions for the DeyeCloud integration."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN


class DeyeCloudError(HomeAssistantError):
    """Base class for DeyeCloud errors."""


class DeyeCloudAuthError(DeyeCloudError):
    """Raised when authentication fails."""

    def __init__(self, message: str = "Authentication failed") -> None:
        """Initialize auth error."""
        super().__init__(
            message,
            translation_domain=DOMAIN,
            translation_key="auth_failed",
            translation_placeholders={"error": message},
        )


class DeyeCloudConnectionError(DeyeCloudError):
    """Raised when the API is unreachable."""

    def __init__(self, message: str = "Connection failed") -> None:
        """Initialize connection error."""
        super().__init__(
            message,
            translation_domain=DOMAIN,
            translation_key="connection_failed",
            translation_placeholders={"error": message},
        )


class DeyeCloudRateLimitError(DeyeCloudError):
    """Raised when the API answers HTTP 429."""

    def __init__(self, retry_after: float | None = None) -> None:
        """Initialize rate limit error."""
        super().__init__(
            "Rate limited by DeyeCloud",
            translation_domain=DOMAIN,
            translation_key="rate_limited",
        )
        self.retry_after = retry_after


class DeyeCloudApiError(DeyeCloudError):
    """Raised when the API returns an error response."""

    def __init__(self, message: str) -> None:
        """Initialize API error."""
        super().__init__(
            message,
            translation_domain=DOMAIN,
            translation_key="api_error",
            translation_placeholders={"error": message},
        )


class DeyeCloudNoStationsError(DeyeCloudError):
    """Raised when credentials are valid but no stations are accessible."""

    def __init__(self) -> None:
        """Initialize no-stations error."""
        super().__init__(
            "No stations found for this account",
            translation_domain=DOMAIN,
            translation_key="no_stations_found",
        )

"""Custom error classes for the HiPay payment SDK."""

from typing import Any, List, Optional


class HiPayError(Exception):
    """Custom error class for HiPay API errors.

    Thrown when the API returns a response with code != 1 or when
    an HTTP-level error occurs. Includes the response code and any
    validation details returned by the API.

    Attributes:
        message: Human-readable error description.
        code: Response code from the API, if available.
        details: List of validation error details, if available.
        response: Raw response body, if available.
    """

    def __init__(
        self,
        message: str,
        code: Optional[int] = None,
        details: Optional[List[Any]] = None,
        response: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details = details
        self.response = response

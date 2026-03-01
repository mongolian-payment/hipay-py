"""Environment-based configuration loader for HiPay SDK."""

import os

from .types import HiPayConfig


def load_config_from_env() -> HiPayConfig:
    """Load HiPay configuration from environment variables.

    Required environment variables:
        HIPAY_ENDPOINT - HiPay API base URL.
        HIPAY_TOKEN - Bearer token for authentication.
        HIPAY_ENTITY_ID - Entity ID assigned by HiPay.

    Returns:
        A populated HiPayConfig instance.

    Raises:
        ValueError: If any required variable is missing.
    """
    required = [
        ("endpoint", "HIPAY_ENDPOINT"),
        ("token", "HIPAY_TOKEN"),
        ("entity_id", "HIPAY_ENTITY_ID"),
    ]

    values = {}
    missing = []

    for key, env_var in required:
        value = os.environ.get(env_var)
        if not value:
            missing.append(env_var)
        else:
            values[key] = value

    if missing:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}"
        )

    return HiPayConfig(**values)

"""Typed environment settings for equations-history."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Environment-backed configuration for the equations-history HTTP server."""

    fleet_api_key: str = ""
    service_api_key: str = ""
    fleet_api_keys: str = ""
    fleet_api_keys_file: str = ""
    require_auth: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        """Load settings from process environment variables."""
        return cls(
            fleet_api_key=os.environ.get("FLEET_API_KEY", ""),
            service_api_key=os.environ.get("EQUATIONS_HISTORY_API_KEY", ""),
            fleet_api_keys=os.environ.get("FLEET_API_KEYS", ""),
            fleet_api_keys_file=os.environ.get("FLEET_API_KEYS_FILE", ""),
            require_auth=os.environ.get("FLEET_REQUIRE_AUTH") == "1",
        )

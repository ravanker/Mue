
"""Centralized application settings."""

import math


class AppSettings:
    def __init__(self, db):
        self.db = db
        self.reload()

    def reload(self):
        self.theme = self.get("theme", "dark")
        self.lang = self.get("lang", "ru")

        self.text_scale = self.get_float(
            "text_scale", 1.0, 1.0, 1.3
        )

        self.neon = self.get_float(
            "neon", 0.7, 0.0, 1.0
        )

        self.reduced_motion = self.get_bool(
            "reduced_motion", False
        )

    def get(self, key: str, default: str = "") -> str:
        value = self.db.get_setting(key, default)

        return (
            str(value)
            if value is not None
            else default
        )

    def set(self, key: str, value):
        self.db.set_setting(key, str(value))
        self.reload()

    def get_bool(
        self,
        key: str,
        default: bool = False,
    ) -> bool:

        value = self.get(
            key,
            "1" if default else "0",
        )

        return value == "1"

    def get_float(
        self,
        key: str,
        default: float,
        minimum: float,
        maximum: float,
    ) -> float:

        try:
            value = float(
                self.get(key, str(default))
            )
        except (ValueError, TypeError):
            return default

        if not math.isfinite(value):
            return default

        return max(
            minimum,
            min(maximum, value),
        )

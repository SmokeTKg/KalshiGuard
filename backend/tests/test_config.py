from __future__ import annotations

import pytest

from app.config import Settings


def test_default_settings_are_valid() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.min_seconds_to_close < settings.max_seconds_to_close


def test_invalid_app_env_is_rejected() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, app_env="not-a-real-env")


def test_cors_origins_list_parses_csv() -> None:
    settings = Settings(_env_file=None, cors_allowed_origins="http://a.test, http://b.test")
    assert settings.cors_origins_list == ["http://a.test", "http://b.test"]

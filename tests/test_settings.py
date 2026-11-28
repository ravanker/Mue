
import pytest

from day_planner.core.settings import AppSettings
from day_planner.database import Database


@pytest.fixture
def settings():
    db = Database(":memory:")

    try:
        yield AppSettings(db)
    finally:
        db.close()


def test_defaults(settings):
    assert settings.theme == "dark"
    assert settings.lang == "ru"
    assert settings.text_scale == 1.0
    assert settings.neon == 0.7


def test_theme(settings):
    settings.set("theme", "light")

    assert settings.theme == "light"

    assert (
        settings.db.get_setting("theme")
        == "light"
    )


def test_language(settings):
    settings.set("lang", "en")

    assert settings.lang == "en"


def test_invalid_text_scale(settings):
    settings.set("text_scale", "invalid")

    assert settings.text_scale == 1.0


def test_text_scale_limit(settings):
    settings.set("text_scale", "10")

    assert settings.text_scale == 1.3


def test_neon_limit(settings):
    settings.set("neon", "-1")

    assert settings.neon == 0.0


def test_invalid_neon(settings):
    settings.set("neon", "nan")

    assert settings.neon == 0.7


def test_reduced_motion(settings):
    settings.set("reduced_motion", "1")

    assert settings.reduced_motion is True

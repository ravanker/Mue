__version__ = "4.0.0"


def __getattr__(name):
    if name in ("DayApp", "main", "run"):
        from . import app

        return getattr(app, name)
    raise AttributeError(name)

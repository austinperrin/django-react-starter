"""Register identity signal receivers when Django initializes the app."""

from . import account, authentication, grants  # noqa: F401

"""ASGI server module exposing app and runtime singletons."""

from app.api import create_api
from app.main import Runtime

runtime = Runtime()
app = create_api(runtime)

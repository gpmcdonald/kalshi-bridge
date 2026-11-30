"""Uvicorn app factory for the local fixture-only Docker demo."""

import os

from bridge.providers import Reader
from bridge.server import create_app


def create_demo_app():
    # Deliberately ignore live provider options, even if present in the environment.
    return create_app(Reader({"DEMO_FIXTURES": "1"}), os.environ.get("BRIDGE_TOKEN"))

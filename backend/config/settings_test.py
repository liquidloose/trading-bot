"""Test settings: Postgres when available, otherwise skip vector-dependent paths.

CI provides pgvector. Local unit tests for pure functions do not need the DB.
"""

from __future__ import annotations

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret")
os.environ.setdefault("DJANGO_DEBUG", "true")
os.environ.setdefault("MCP_ACCESS_TOKEN", "test-mcp-token")
os.environ.setdefault("POSTGRES_HOST", os.environ.get("POSTGRES_HOST", "localhost"))
os.environ.setdefault("POSTGRES_DB", os.environ.get("POSTGRES_DB", "trading_test"))
os.environ.setdefault("POSTGRES_USER", os.environ.get("POSTGRES_USER", "trading"))
os.environ.setdefault("POSTGRES_PASSWORD", os.environ.get("POSTGRES_PASSWORD", "trading"))

from config.settings import *  # noqa: E402,F403

DATABASES["default"]["TEST"] = {"NAME": os.environ.get("POSTGRES_TEST_DB", "trading_test")}
# Avoid readonly connection failures in tests that only use default
DATABASES["readonly"] = DATABASES["default"]

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES["staticfiles"] = {
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
}

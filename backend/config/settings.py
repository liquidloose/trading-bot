"""Django settings for the BTC pattern-study trading bot (Phase 1A)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() in {"1", "true", "yes"}
ALLOWED_HOSTS = [
    h.strip() for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "http://localhost:8000").split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "trading",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "trading"),
        "USER": os.environ.get("POSTGRES_USER", "trading"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "trading"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    },
    "readonly": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "trading"),
        "USER": os.environ.get("POSTGRES_READONLY_USER", "trading_readonly"),
        "PASSWORD": os.environ.get("POSTGRES_READONLY_PASSWORD", "changeme-readonly"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    },
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = []
_static = BASE_DIR / "static"
if _static.exists():
    # Includes favicon.svg and the Vite build at static/dashboard/
    STATICFILES_DIRS.append(_static)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Research / risk defaults (Phase 1A — order placement is Phase 1B)
DEFAULT_FORWARD_BARS = int(os.environ.get("DEFAULT_FORWARD_BARS", "12"))
DEFAULT_NOTIONAL_USD = float(os.environ.get("DEFAULT_NOTIONAL_USD", "100"))
MAX_SIMULTANEOUS_POSITIONS = int(os.environ.get("MAX_SIMULTANEOUS_POSITIONS", "3"))
TAKER_FEE_BPS = float(os.environ.get("TAKER_FEE_BPS", "25"))  # 0.25% per side
SLIPPAGE_BPS = float(os.environ.get("SLIPPAGE_BPS", "5"))
HELD_OUT_FRACTION = float(os.environ.get("HELD_OUT_FRACTION", "0.2"))
MIN_SLICE_SAMPLES = int(os.environ.get("MIN_SLICE_SAMPLES", "20"))
PRIMARY_BAR_SOURCE = os.environ.get("PRIMARY_BAR_SOURCE", "bitstamp")
MCP_ACCESS_TOKEN = os.environ.get("MCP_ACCESS_TOKEN", "")
MTGOX_TRADES_CSV = os.environ.get("MTGOX_TRADES_CSV", "")
# Detzel-style price-above-MA: each length is a separate labeled test
_price_above_ma = os.environ.get("PRICE_ABOVE_MA_LENGTHS", "20,50,100,200")
PRICE_ABOVE_MA_LENGTHS = [
    int(x.strip()) for x in _price_above_ma.split(",") if x.strip()
]

# Phase 1B seams — intentionally unused here
TRADING_ENABLED = os.environ.get("TRADING_ENABLED", "false").lower() in {"1", "true", "yes"}
LIVE_TRADING_ENABLED = os.environ.get("LIVE_TRADING_ENABLED", "false").lower() in {
    "1",
    "true",
    "yes",
}
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")

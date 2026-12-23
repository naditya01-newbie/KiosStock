
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv


load_dotenv()


def _prepare_database_url(raw_url):
    if not raw_url:
        return None

    value = raw_url.strip().strip('"').strip("'")

    if value.startswith("postgres://"):
        value = "postgresql+psycopg://" + value[len("postgres://"):]
    elif value.startswith("postgresql://"):
        value = "postgresql+psycopg://" + value[len("postgresql://"):]
    elif value.startswith("postgresql+psycopg://"):
        pass
    else:
        raise RuntimeError(
            "DATABASE_URL must be a PostgreSQL URL copied from the Supabase Connect dialog."
        )

    parts = urlsplit(value)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))

    if "sslmode" not in query:
        query["sslmode"] = "require"

    return urlunsplit((
        parts.scheme,
        parts.netloc,
        parts.path,
        urlencode(query),
        parts.fragment
    ))


class Config:
    # Secret key wajib tersedia di environment variable
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY")

    if not SECRET_KEY:
        raise RuntimeError(
            "FLASK_SECRET_KEY belum dikonfigurasi. "
            "Tambahkan secret key ke file .env."
        )

    # Database configuration
    SQLALCHEMY_DATABASE_URI = _prepare_database_url(
        os.getenv("DATABASE_URL")
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
        "pool_size": 3,
        "max_overflow": 2,
        "connect_args": {"connect_timeout": 10},
    }

    APP_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Makassar")

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("COOKIE_SECURE", "false").lower() == "true"
    )

    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # Trust X-Forwarded-* headers from one reverse proxy (set TRUST_PROXY=false for direct access)
    TRUST_PROXY = os.getenv("TRUST_PROXY", "true").lower() == "true"

    # CSRF protection
    WTF_CSRF_TIME_LIMIT = 3600

    # Upload size limit
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    # Debug configuration
    DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

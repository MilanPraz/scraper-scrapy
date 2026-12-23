"""Test setup.

Tests run against a disposable PostgreSQL database (pg_trgm is needed for
search) and a fake in-memory Redis. Point them at a database with:

    TEST_DATABASE_URL=postgresql+asyncpg://postgres@localhost:55432/katiho_test
    TEST_DATABASE_URL_SYNC=postgresql+psycopg://postgres@localhost:55432/katiho_test

The schema is built with `alembic upgrade head` at the start of the session.
Never point these at a real database: every test truncates `products`.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://postgres@localhost:55432/katiho_test"
)
TEST_DATABASE_URL_SYNC = os.getenv(
    "TEST_DATABASE_URL_SYNC", "postgresql+psycopg://postgres@localhost:55432/katiho_test"
)

# Set before any app import, so the real .env is never used for these.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DATABASE_URL_SYNC"] = TEST_DATABASE_URL_SYNC
os.environ["CACHE_REDIS_URL"] = "redis://localhost:1/0"
os.environ["REDIS_URL"] = "redis://localhost:1/0"
os.environ["CELERY_BROKER_URL"] = "memory://"
os.environ["CELERY_RESULT_BACKEND"] = "cache+memory://"
os.environ["ADMIN_API_KEY"] = "test-admin-key"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADMIN_HEADERS = {"X-API-Key": "test-admin-key"}

import fakeredis  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=PROJECT_ROOT,
        env={**os.environ, "DATABASE_URL": TEST_DATABASE_URL},
        check=True,
        capture_output=True,
    )


@pytest.fixture(scope="session")
def sync_engine(migrated_database):
    engine = create_engine(TEST_DATABASE_URL_SYNC, poolclass=NullPool)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_products(sync_engine):
    with sync_engine.begin() as conn:
        conn.execute(text("TRUNCATE products"))
    yield


@pytest.fixture
def fake_redis(monkeypatch):
    """Fake Redis for both the async API cache and the sync cache helper."""
    server = fakeredis.FakeServer()
    async_client = fakeredis.FakeAsyncRedis(server=server, decode_responses=True)
    sync_client = fakeredis.FakeRedis(server=server, decode_responses=True)

    import app.redis.cache as cache
    import app.redis.sync_cache as sync_cache

    monkeypatch.setattr(cache, "redis_cache", async_client)
    monkeypatch.setattr(sync_cache.Redis, "from_url", lambda *a, **k: sync_client)
    return sync_client


@pytest.fixture
def client(fake_redis):
    from app.database.db import get_async_session
    from app.limiter.rate_limiter import limiter
    from app.main import app

    # NullPool: each request gets its own connection on the test client's loop.
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    session_maker = async_sessionmaker(engine, expire_on_commit=False)

    async def override_session():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_async_session] = override_session
    limiter.enabled = False
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    limiter.enabled = True


def product_payload(**overrides):
    payload = {
        "store": "GadgetByte Nepal",
        "category": "Mobiles",
        "brand": "Samsung",
        "model_name": "Samsung Galaxy A55",
        "variant": "8GB/128GB",
        "ram": "8GB",
        "storage": "128GB",
        "price": 50000.0,
        "price_text": "Rs. 50,000",
        "price_type": "exact",
        "currency": "NPR",
        "product_url": "https://example.com/samsung-a55",
        "source_url": "https://example.com/samsung-mobiles",
        "image_url": "https://example.com/a55.jpg",
        "discounted_price": 48000.0,
        "in_stock": True,
    }
    payload.update(overrides)
    return payload

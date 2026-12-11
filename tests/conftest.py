"""Pytest fixtures and PostgreSQL test-database bootstrap."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# The test database must be selected before any application module creates the
# SQLAlchemy engine. Settings are safe to import here: they do not connect.
from app.core.config import Settings

ROOT = Path(__file__).resolve().parents[1]
_settings = Settings()
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or _settings.test_database_url

if not TEST_DATABASE_URL:
    raise RuntimeError("TEST_DATABASE_URL is not configured. Copy .env.example to .env and set it.")
if TEST_DATABASE_URL == _settings.database_url:
    raise RuntimeError("Tests must not run against the development database.")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from alembic import command
from app.db.session import SessionLocal, engine
from app.main import app

_TABLES = "order_items, orders, visits, products, outlets, beats, sales_reps, distributors"


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Apply the real Alembic migrations once per test session."""
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL.replace("%", "%%"))
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def clean_database(migrated_database: None) -> None:
    """Start every test from empty tables while keeping the schema."""
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE TABLE {_TABLES} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client

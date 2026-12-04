"""Pytest fixtures providing isolated SQLite database and FastAPI TestClient."""

import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database.connection import Base, get_db
from app.main import app


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_tracelab.db"
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    monkeypatch.setenv("GEMINI_API_KEY", "test-mock-key-for-unit-tests")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-4-hydrogen")
    get_settings.cache_clear()
    settings = get_settings()
    settings.reports_dir = reports_dir

    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield {"engine": test_engine, "SessionLocal": TestingSessionLocal, "reports_dir": reports_dir}
    app.dependency_overrides.clear()
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env) -> TestClient:
    with TestClient(app) as c:
        yield c

"""Shared pytest fixtures using isolated SQLite DB and in-process Mock ERPNext ASGI transport."""

import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db import Base, get_db  # noqa: E402
from app.erp.erpnext import ERPNextConnector  # noqa: E402
from app.erp.mock_erpnext import create_mock_erpnext_app  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def test_env(tmp_path, monkeypatch):
    db_path = tmp_path / "test_mini_dodge.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("LLM_MODE", "mock")
    get_settings.cache_clear()

    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    mock_erp_app = create_mock_erpnext_app()
    transport = httpx.ASGITransport(app=mock_erp_app)

    read_conn = ERPNextConnector(
        base_url="http://mock-erpnext.local",
        api_key="read_key_demo",
        api_secret="read_secret_demo",
        transport=transport,
    )
    write_conn = ERPNextConnector(
        base_url="http://mock-erpnext.local",
        api_key="write_key_demo",
        api_secret="write_secret_demo",
        transport=transport,
    )

    app = create_app(read_connector_override=read_conn, write_connector_override=write_conn)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield {
            "client": client,
            "read_conn": read_conn,
            "write_conn": write_conn,
            "mock_erp_app": mock_erp_app,
        }

    get_settings.cache_clear()

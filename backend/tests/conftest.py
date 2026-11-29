from __future__ import annotations

import asyncio
import inspect
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import Settings  # noqa: E402


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem: pytest.Function) -> bool | None:
    """Execute `async def test_*` functions via `asyncio.run` without pytest-asyncio."""
    if inspect.iscoroutinefunction(pyfuncitem.obj):
        argnames = pyfuncitem._fixtureinfo.argnames
        kwargs = {name: pyfuncitem.funcargs[name] for name in argnames}
        asyncio.run(pyfuncitem.obj(**kwargs))
        return True
    return None


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """Isolated Settings using temporary SQLite DB and temporary JSONL telemetry dir."""
    db_file = tmp_path / "test_lifeline.db"
    telemetry_dir = tmp_path / "telemetry_fallback"
    return Settings(
        app_env="test",
        use_fake_providers=True,
        dev_auth_enabled=True,
        database_url=f"sqlite+aiosqlite:///{db_file}",
        clickhouse_host="",
        clickhouse_fallback_dir=str(telemetry_dir),
        jwt_secret="test-jwt-secret-key-at-least-32-bytes-long",
        hash_salt="test-hash-salt-16b",
        vonage_from_number="+493012345678",
        audio_sample_rate=16000,
    )

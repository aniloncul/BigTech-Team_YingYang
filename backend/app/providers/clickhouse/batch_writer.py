from __future__ import annotations

import asyncio
import contextlib
import json
import re
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from app.domain.ports import TelemetrySink

TELEMETRY_TABLES: tuple[str, ...] = (
    "spans",
    "turn_summary",
    "llm_requests",
    "tts_requests",
    "stt_sessions",
    "transcript_turns",
    "call_summary",
    "call_events",
)

_SAFE_IDENT_RE = re.compile(r"^[a-zA-Z0-9_]+$")


def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, datetime):
            dt = v.astimezone(UTC) if v.tzinfo else v.replace(tzinfo=UTC)
            out[k] = dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        else:
            out[k] = v
    return out


class TelemetryBatcher(TelemetrySink):
    """Non-blocking telemetry batcher: flushes every 500 ms or 1000 rows via ClickHouse HTTP JSONEachRow.

    Falls back cleanly to per-table local JSONL files when `CLICKHOUSE_HOST` is empty or unreachable.
    """

    def __init__(
        self,
        *,
        host: str = "",
        port: int = 8123,
        user: str = "default",
        password: str = "",
        database: str = "lifeline_telemetry",
        use_https: bool = False,
        fallback_dir: str = "./telemetry_fallback",
        flush_interval_seconds: float = 0.5,
        max_batch_rows: int = 1000,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.host = host.strip()
        self.port = port
        self.user = user
        self.password = password
        self.database = database if _SAFE_IDENT_RE.match(database) else "lifeline_telemetry"
        self.use_https = use_https
        self.fallback_dir = Path(fallback_dir)
        self.flush_interval_seconds = flush_interval_seconds
        self.max_batch_rows = max_batch_rows

        self._client = http_client or httpx.AsyncClient(http2=False, timeout=5.0)
        self._owns_client = http_client is None
        self._buffers: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._flush_event = asyncio.Event()
        self._closed = False
        self._task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()

    @property
    def is_live_clickhouse(self) -> bool:
        return bool(self.host)

    @property
    def base_url(self) -> str:
        scheme = "https" if self.use_https else "http"
        return f"{scheme}://{self.host}:{self.port}/"

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._closed = False
            self._task = asyncio.create_task(self._background_loop())

    def emit(self, table: str, row: dict[str, Any]) -> None:
        if table not in TELEMETRY_TABLES:
            raise ValueError(f"Unsupported telemetry table: {table}")
        serialized = _serialize_row(row)
        buf = self._buffers[table]
        buf.append(serialized)
        if len(buf) >= self.max_batch_rows:
            self._flush_event.set()

    async def flush(self) -> None:
        async with self._lock:
            snapshot: dict[str, list[dict[str, Any]]] = {}
            for table, rows in self._buffers.items():
                if rows:
                    snapshot[table] = list(rows)
                    rows.clear()

        for table, rows in snapshot.items():
            await self._write_batch(table, rows)

    async def close(self) -> None:
        self._closed = True
        self._flush_event.set()
        if self._task is not None and not self._task.done():
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None
        await self.flush()
        if self._owns_client:
            await self._client.aclose()

    async def delete_user_telemetry(self, user_hash: str) -> None:
        """GDPR erasure: purge user_hash from pending buffers, JSONL fallback, and ClickHouse."""
        if not _SAFE_IDENT_RE.match(user_hash):
            raise ValueError("Invalid user_hash format")

        async with self._lock:
            for table, rows in self._buffers.items():
                self._buffers[table] = [r for r in rows if r.get("user_hash") != user_hash]

        if self.fallback_dir.exists():
            for table in TELEMETRY_TABLES:
                path = self.fallback_dir / f"{table}.jsonl"
                if path.exists():
                    lines = path.read_text(encoding="utf-8").splitlines()
                    kept: list[str] = []
                    for line in lines:
                        if not line.strip():
                            continue
                        try:
                            obj = json.loads(line)
                            if obj.get("user_hash") != user_hash:
                                kept.append(line)
                        except json.JSONDecodeError:
                            kept.append(line)
                    path.write_text(("\n".join(kept) + "\n") if kept else "", encoding="utf-8")

        if self.is_live_clickhouse:
            for table in TELEMETRY_TABLES:
                query = (
                    f"ALTER TABLE {self.database}.{table} "
                    f"DELETE WHERE user_hash = '{user_hash}' SETTINGS mutations_sync = 1"
                )
                with contextlib.suppress(Exception):
                    await self._post_clickhouse(query=query)

    async def query_recent_metrics(
        self, user_hash: str | None = None, limit: int = 200
    ) -> dict[str, list[dict[str, Any]]]:
        """Return recent turn_summary and call_summary rows for latency diagnostics."""
        await self.flush()
        if self.is_live_clickhouse:
            try:
                return await self._query_clickhouse_metrics(user_hash=user_hash, limit=limit)
            except Exception:
                pass
        return self._read_jsonl_metrics(user_hash=user_hash, limit=limit)

    async def _background_loop(self) -> None:
        while not self._closed:
            try:
                await asyncio.wait_for(
                    self._flush_event.wait(), timeout=self.flush_interval_seconds
                )
            except TimeoutError:
                pass
            self._flush_event.clear()
            with contextlib.suppress(Exception):
                await self.flush()

    async def _write_batch(self, table: str, rows: list[dict[str, Any]]) -> None:
        ndjson = "\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n"
        if self.is_live_clickhouse:
            try:
                params = {
                    "query": f"INSERT INTO {self.database}.{table} FORMAT JSONEachRow",
                    "async_insert": "1",
                    "wait_for_async_insert": "0",
                }
                headers = {"Content-Type": "application/x-ndjson"}
                auth = (self.user, self.password) if self.user else None
                resp = await self._client.post(
                    self.base_url,
                    params=params,
                    content=ndjson.encode("utf-8"),
                    headers=headers,
                    auth=auth,
                )
                resp.raise_for_status()
                return
            except Exception:
                pass

        self._append_jsonl(table, ndjson)

    def _append_jsonl(self, table: str, ndjson: str) -> None:
        self.fallback_dir.mkdir(parents=True, exist_ok=True)
        path = self.fallback_dir / f"{table}.jsonl"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(ndjson)

    def _read_jsonl_metrics(
        self, user_hash: str | None = None, limit: int = 200
    ) -> dict[str, list[dict[str, Any]]]:
        result: dict[str, list[dict[str, Any]]] = {"turn_summary": [], "call_summary": []}
        if not self.fallback_dir.exists():
            return result
        for table in ("turn_summary", "call_summary"):
            path = self.fallback_dir / f"{table}.jsonl"
            if not path.exists():
                continue
            rows: list[dict[str, Any]] = []
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if user_hash and obj.get("user_hash") != user_hash:
                    continue
                rows.append(obj)
            result[table] = rows[-limit:]
        return result

    async def _post_clickhouse(self, query: str) -> httpx.Response:
        auth = (self.user, self.password) if self.user else None
        resp = await self._client.post(
            self.base_url,
            params={"query": query},
            auth=auth,
        )
        resp.raise_for_status()
        return resp

    async def _query_clickhouse_metrics(
        self, user_hash: str | None = None, limit: int = 200
    ) -> dict[str, list[dict[str, Any]]]:
        where = ""
        if user_hash:
            if not _SAFE_IDENT_RE.match(user_hash):
                raise ValueError("Invalid user_hash")
            where = f" WHERE user_hash = '{user_hash}'"

        out: dict[str, list[dict[str, Any]]] = {}
        for table in ("turn_summary", "call_summary"):
            sql = (
                f"SELECT * FROM {self.database}.{table}{where} "
                f"ORDER BY created_at DESC LIMIT {int(limit)} FORMAT JSONEachRow"
            )
            resp = await self._post_clickhouse(sql)
            rows = [
                json.loads(line)
                for line in resp.text.splitlines()
                if line.strip()
            ]
            out[table] = rows
        return out

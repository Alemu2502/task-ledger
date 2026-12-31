"""Database connection management and hardened DDL schema initialization."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

import aiosqlite


class DatabaseManager:
    """Manages hardened SQLite connections and enforces schema-level invariants."""

    def __init__(self, db_path: str = "ledger.db") -> None:
        self._db_path = db_path

    @asynccontextmanager
    async def connection(self) -> AsyncGenerator[aiosqlite.Connection, None]:
        conn = await aiosqlite.connect(self._db_path, timeout=10.0)
        conn.row_factory = aiosqlite.Row
        try:
            await conn.execute("PRAGMA journal_mode=WAL;")
            await conn.execute("PRAGMA synchronous=NORMAL;")
            await conn.execute("PRAGMA foreign_keys=ON;")
            await conn.execute("PRAGMA busy_timeout=5000;")
            yield conn
        finally:
            await conn.close()

    async def init_schema(self) -> None:
        async with self.connection() as conn:
            await conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS wallets (
                    wallet_id TEXT PRIMARY KEY CHECK (length(trim(wallet_id)) >= 2),
                    owner TEXT NOT NULL CHECK (length(trim(owner)) >= 2),
                    balance_cents INTEGER NOT NULL CHECK (balance_cents >= 0),
                    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'FROZEN'))
                );

                CREATE TABLE IF NOT EXISTS ledger_entries (
                    entry_id TEXT PRIMARY KEY,
                    batch_id TEXT NOT NULL,
                    from_wallet_id TEXT NOT NULL REFERENCES wallets(wallet_id) ON DELETE RESTRICT,
                    to_wallet_id TEXT NOT NULL REFERENCES wallets(wallet_id) ON DELETE RESTRICT,
                    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                    trace_id TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_ledger_created_at ON ledger_entries(created_at DESC);

                CREATE TABLE IF NOT EXISTS idempotency_records (
                    idempotency_key TEXT PRIMARY KEY CHECK (length(trim(idempotency_key)) >= 8),
                    payload_hash TEXT NOT NULL CHECK (length(payload_hash) = 64),
                    response_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            await conn.commit()

"""Parameterized read/create queries for wallets, ledger entries, and idempotency lookups."""

import aiosqlite

from backend.domain import (
    DuplicateEntityError,
    EntityNotFoundError,
    IdempotencyConflictError,
    LedgerEntry,
    PaginatedLedger,
    Wallet,
    WalletStatus,
)
from backend.repository.database import DatabaseManager

def row_to_wallet(row: aiosqlite.Row) -> Wallet:
    """Map a database row into an encapsulated Wallet domain entity."""
    return Wallet(
        wallet_id=str(row["wallet_id"]),
        owner=str(row["owner"]),
        balance_cents=int(row["balance_cents"]),
        status=WalletStatus(str(row["status"])),
    )

class WalletStore:
    """Handles non-transactional reads and single-entity wallet creation."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def create_wallet(self, wallet: Wallet) -> Wallet:
        async with self._db.connection() as conn:
            try:
                await conn.execute(
                    """
                    INSERT INTO wallets (wallet_id, owner, balance_cents, status)
                    VALUES (?, ?, ?, ?)
                    """,
                    (wallet.wallet_id, wallet.owner, wallet.balance_cents, wallet.status.value),
                )
                await conn.commit()
            except aiosqlite.IntegrityError as exc:
                raise DuplicateEntityError(f"Wallet '{wallet.wallet_id}' already exists") from exc
        return wallet

    async def get_wallet(self, wallet_id: str) -> Wallet:
        async with self._db.connection() as conn:
            cursor = await conn.execute(
                "SELECT wallet_id, owner, balance_cents, status FROM wallets WHERE wallet_id = ?",
                (wallet_id,),
            )
            row = await cursor.fetchone()
            if row is None:
                raise EntityNotFoundError(f"Wallet '{wallet_id}' not found")
            return row_to_wallet(row)

    async def list_wallets(self) -> list[Wallet]:
        async with self._db.connection() as conn:
            cursor = await conn.execute(
                "SELECT wallet_id, owner, balance_cents, status FROM wallets ORDER BY wallet_id ASC"
            )
            rows = await cursor.fetchall()
            return [row_to_wallet(row) for row in rows]

    async def list_entries(self, limit: int = 10, offset: int = 0) -> PaginatedLedger:
        safe_limit = min(max(limit, 1), 100)
        safe_offset = max(offset, 0)
        async with self._db.connection() as conn:
            stats_cursor = await conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(SUM(amount_cents), 0) AS vol FROM ledger_entries"
            )
            stats_row = await stats_cursor.fetchone()
            total_count = int(stats_row["cnt"]) if stats_row else 0
            total_volume_cents = int(stats_row["vol"]) if stats_row else 0

            cursor = await conn.execute(
                """
                SELECT entry_id, batch_id, from_wallet_id, to_wallet_id,
                       amount_cents, trace_id, created_at
                FROM ledger_entries
                ORDER BY created_at DESC, rowid DESC
                LIMIT ? OFFSET ?
                """,
                (safe_limit, safe_offset),
            )
            rows = await cursor.fetchall()
            entries = [
                LedgerEntry(
                    entry_id=str(r["entry_id"]),
                    batch_id=str(r["batch_id"]),
                    from_wallet_id=str(r["from_wallet_id"]),
                    to_wallet_id=str(r["to_wallet_id"]),
                    amount_cents=int(r["amount_cents"]),
                    trace_id=str(r["trace_id"]),
                    created_at=str(r["created_at"]),
                )
                for r in rows
            ]
            return PaginatedLedger(
                entries=entries,
                total_count=total_count,
                total_volume_cents=total_volume_cents,
                limit=safe_limit,
                offset=safe_offset,
            )

    async def get_idempotent_response(self, key: str, payload_hash: str) -> str | None:
        async with self._db.connection() as conn:
            cursor = await conn.execute(
                "SELECT payload_hash, response_json FROM idempotency_records WHERE idempotency_key = ?",
                (key,),
            )
            row = await cursor.fetchone()
            if row is None:
                return None
            if str(row["payload_hash"]) != payload_hash:
                raise IdempotencyConflictError(
                    f"Idempotency-Key '{key}' already used with a different request payload"
                )
            return str(row["response_json"])

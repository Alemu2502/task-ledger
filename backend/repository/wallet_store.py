"""Parameterized read/create queries for wallets, ledger entries, and idempotency lookups."""

import aiosqlite

from backend.domain import (
    DuplicateEntityError,
    EntityNotFoundError,
    IdempotencyConflictError,
    LedgerEntry,
    PaginatedLedger,
    PaginatedWallets,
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

    async def list_wallets(
        self, search: str = "", limit: int = 5, offset: int = 0
    ) -> PaginatedWallets:
        safe_limit = min(max(limit, 1), 100)
        safe_offset = max(offset, 0)
        clean_search = search.strip()

        async with self._db.connection() as conn:
            kpi_cursor = await conn.execute(
                "SELECT COUNT(*) AS cnt, COALESCE(SUM(balance_cents), 0) AS liq FROM wallets"
            )
            kpi_row = await kpi_cursor.fetchone()
            total_count = int(kpi_row["cnt"]) if kpi_row else 0
            total_liquidity_cents = int(kpi_row["liq"]) if kpi_row else 0

            if clean_search:
                pattern = f"%{clean_search}%"
                cursor = await conn.execute(
                    """
                    SELECT wallet_id, owner, balance_cents, status
                    FROM wallets
                    WHERE wallet_id LIKE ? OR owner LIKE ?
                    ORDER BY wallet_id ASC
                    LIMIT ? OFFSET ?
                    """,
                    (pattern, pattern, safe_limit, safe_offset),
                )
            else:
                cursor = await conn.execute(
                    """
                    SELECT wallet_id, owner, balance_cents, status
                    FROM wallets
                    ORDER BY wallet_id ASC
                    LIMIT ? OFFSET ?
                    """,
                    (safe_limit, safe_offset),
                )

            rows = await cursor.fetchall()
            return PaginatedWallets(
                wallets=[row_to_wallet(row) for row in rows],
                total_count=total_count,
                total_liquidity_cents=total_liquidity_cents,
                limit=safe_limit,
                offset=safe_offset,
            )

    async def list_entries(
        self, search: str = "", limit: int = 10, offset: int = 0
    ) -> PaginatedLedger:
        safe_limit = min(max(limit, 1), 100)
        safe_offset = max(offset, 0)
        clean_search = search.strip()

        async with self._db.connection() as conn:
            vol_cursor = await conn.execute(
                "SELECT COALESCE(SUM(amount_cents), 0) AS vol FROM ledger_entries"
            )
            vol_row = await vol_cursor.fetchone()
            total_volume_cents = int(vol_row["vol"]) if vol_row else 0

            if clean_search:
                pattern = f"%{clean_search}%"
                cnt_cursor = await conn.execute(
                    """
                    SELECT COUNT(*) AS cnt FROM ledger_entries
                    WHERE trace_id LIKE ? OR batch_id LIKE ?
                       OR from_wallet_id LIKE ? OR to_wallet_id LIKE ?
                    """,
                    (pattern, pattern, pattern, pattern),
                )
                cnt_row = await cnt_cursor.fetchone()
                total_count = int(cnt_row["cnt"]) if cnt_row else 0

                cursor = await conn.execute(
                    """
                    SELECT entry_id, batch_id, from_wallet_id, to_wallet_id,
                           amount_cents, trace_id, created_at
                    FROM ledger_entries
                    WHERE trace_id LIKE ? OR batch_id LIKE ?
                       OR from_wallet_id LIKE ? OR to_wallet_id LIKE ?
                    ORDER BY created_at DESC, rowid DESC
                    LIMIT ? OFFSET ?
                    """,
                    (pattern, pattern, pattern, pattern, safe_limit, safe_offset),
                )
            else:
                cnt_cursor = await conn.execute("SELECT COUNT(*) AS cnt FROM ledger_entries")
                cnt_row = await cnt_cursor.fetchone()
                total_count = int(cnt_row["cnt"]) if cnt_row else 0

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

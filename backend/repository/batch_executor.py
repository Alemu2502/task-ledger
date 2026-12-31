"""Serialized ACID batch transfer executor with inside-lock idempotency verification."""

from datetime import UTC, datetime
import uuid

import aiosqlite

from backend.domain import (
    EntityNotFoundError,
    IdempotencyConflictError,
    LedgerEntry,
    ResponseSerializer,
    TransferInstruction,
    Wallet,
)
from backend.repository.database import DatabaseManager
from backend.repository.wallet_store import row_to_wallet


class AtomicBatchExecutor:
    """Executes multi-transfer batches inside a single serialized ACID transaction."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    async def execute(
        self,
        batch_id: str,
        instructions: list[TransferInstruction],
        trace_id: str,
        idempotency_key: str,
        payload_hash: str,
        response_builder: ResponseSerializer,
    ) -> str:
        async with self._db.connection() as conn:
            # Acquire a RESERVED write lock immediately so concurrent writers serialize cleanly
            await conn.execute("BEGIN IMMEDIATE;")
            try:
                cached = await self._check_idempotency_locked(conn, idempotency_key, payload_hash)
                if cached is not None:
                    await conn.execute("ROLLBACK;")
                    return cached

                wallets = await self._load_wallets_sorted(conn, instructions)
                entries = self._apply_domain_transfers(batch_id, instructions, wallets, trace_id)
                response_json = response_builder.serialize(entries)

                await self._persist_atomic_state(
                    conn=conn,
                    wallets=wallets,
                    entries=entries,
                    idempotency_key=idempotency_key,
                    payload_hash=payload_hash,
                    response_json=response_json,
                )
                await conn.execute("COMMIT;")
                return response_json
            except Exception:
                if conn.in_transaction:
                    await conn.execute("ROLLBACK;")
                raise

    @staticmethod
    async def _check_idempotency_locked(
        conn: aiosqlite.Connection,
        key: str,
        payload_hash: str,
    ) -> str | None:
        cursor = await conn.execute(
            "SELECT payload_hash, response_json FROM idempotency_records WHERE idempotency_key = ?",
            (key,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        if str(row["payload_hash"]) != payload_hash:
            raise IdempotencyConflictError(
                f"Idempotency-Key '{key}' already used with a different payload"
            )
        return str(row["response_json"])

    @staticmethod
    async def _load_wallets_sorted(
        conn: aiosqlite.Connection,
        instructions: list[TransferInstruction],
    ) -> dict[str, Wallet]:
        # Sorting wallet IDs establishes a strict lock ordering (prevents deadlocks in row-locking DBs)
        wallet_ids = sorted(
            {wid for inst in instructions for wid in (inst.from_wallet_id, inst.to_wallet_id)}
        )
        wallets: dict[str, Wallet] = {}
        for wid in wallet_ids:
            cursor = await conn.execute(
                "SELECT wallet_id, owner, balance_cents, status FROM wallets WHERE wallet_id = ?",
                (wid,),
            )
            row = await cursor.fetchone()
            if row is None:
                raise EntityNotFoundError(f"Wallet '{wid}' not found")
            wallets[wid] = row_to_wallet(row)
        return wallets

    @staticmethod
    def _apply_domain_transfers(
        batch_id: str,
        instructions: list[TransferInstruction],
        wallets: dict[str, Wallet],
        trace_id: str,
    ) -> list[LedgerEntry]:
        now_iso = datetime.now(UTC).isoformat()
        entries: list[LedgerEntry] = []
        for inst in instructions:
            sender = wallets[inst.from_wallet_id]
            receiver = wallets[inst.to_wallet_id]
            sender.debit(inst.amount)
            receiver.credit(inst.amount)
            entries.append(
                LedgerEntry(
                    entry_id=str(uuid.uuid4()),
                    batch_id=batch_id,
                    from_wallet_id=sender.wallet_id,
                    to_wallet_id=receiver.wallet_id,
                    amount_cents=inst.amount.cents,
                    trace_id=trace_id,
                    created_at=now_iso,
                )
            )
        return entries

    @staticmethod
    async def _persist_atomic_state(
        conn: aiosqlite.Connection,
        wallets: dict[str, Wallet],
        entries: list[LedgerEntry],
        idempotency_key: str,
        payload_hash: str,
        response_json: str,
    ) -> None:
        for wallet in wallets.values():
            await conn.execute(
                "UPDATE wallets SET balance_cents = ?, status = ? WHERE wallet_id = ?",
                (wallet.balance_cents, wallet.status.value, wallet.wallet_id),
            )
        await conn.executemany(
            """
            INSERT INTO ledger_entries
                (entry_id, batch_id, from_wallet_id, to_wallet_id, amount_cents, trace_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    e.entry_id,
                    e.batch_id,
                    e.from_wallet_id,
                    e.to_wallet_id,
                    e.amount_cents,
                    e.trace_id,
                    e.created_at,
                )
                for e in entries
            ],
        )
        await conn.execute(
            """
            INSERT INTO idempotency_records
                (idempotency_key, payload_hash, response_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (idempotency_key, payload_hash, response_json, entries[0].created_at),
        )

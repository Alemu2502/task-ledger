"""Application service orchestrating idempotency, ACID batch execution, and bounded async fan-out."""

import asyncio
from collections.abc import Iterable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass
import hashlib
import json
import uuid

from backend.domain import (
    DomainError,
    LedgerEntry,
    LedgerRepository,
    Money,
    NotificationSink,
    PaginatedLedger,
    PaginatedWallets,
    ResponseSerializer,
    TransferInstruction,
    Wallet,
)

trace_id_ctx: ContextVar[str] = ContextVar("trace_id", default="system")

class ConsoleNotificationSink(NotificationSink):
    """Concrete async notification sink logging committed transfers with trace context."""

    def __init__(self) -> None:
        self.sent_events: list[str] = []

    async def notify(self, entry: LedgerEntry) -> None:
        await asyncio.sleep(0.005)
        self.sent_events.append(
            f"[{trace_id_ctx.get()}] {entry.from_wallet_id} -> {entry.to_wallet_id}: {entry.amount_cents}c"
        )

@dataclass(frozen=True, slots=True)
class RawTransferItem:
    from_wallet_id: str
    to_wallet_id: str
    amount_cents: int

@dataclass(frozen=True, slots=True)
class BatchExecutionResult:
    batch_id: str
    trace_id: str
    replayed: bool
    entries: list[LedgerEntry]

class _JsonBatchSerializer(ResponseSerializer):
    """Serializes committed entries into canonical JSON inside the ACID transaction."""

    def __init__(self, batch_id: str, trace_id: str) -> None:
        self._batch_id = batch_id
        self._trace_id = trace_id

    def serialize(self, entries: list[LedgerEntry]) -> str:
        payload = {
            "batch_id": self._batch_id,
            "trace_id": self._trace_id,
            "entries": [
                {
                    "entry_id": e.entry_id,
                    "batch_id": e.batch_id,
                    "from_wallet_id": e.from_wallet_id,
                    "to_wallet_id": e.to_wallet_id,
                    "amount_cents": e.amount_cents,
                    "trace_id": e.trace_id,
                    "created_at": e.created_at,
                }
                for e in entries
            ],
        }
        return json.dumps(payload, separators=(",", ":"), sort_keys=True)

class TransferService:
    """Use-case coordinator decoupling HTTP transport from domain and persistence."""

    def __init__(
        self,
        repository: LedgerRepository,
        sink: NotificationSink,
        max_notification_concurrency: int = 5,
    ) -> None:
        self._repo = repository
        self._sink = sink
        self._max_concurrency = max_notification_concurrency

    async def create_wallet(self, wallet_id: str, owner: str, initial_balance_cents: int) -> Wallet:
        wallet = Wallet(wallet_id=wallet_id, owner=owner, balance_cents=initial_balance_cents)
        return await self._repo.create_wallet(wallet)

    async def list_wallets(
        self, search: str = "", limit: int = 5, offset: int = 0
    ) -> PaginatedWallets:
        return await self._repo.list_wallets(search=search, limit=limit, offset=offset)

    async def list_entries(
        self, search: str = "", limit: int = 10, offset: int = 0
    ) -> PaginatedLedger:
        return await self._repo.list_entries(search=search, limit=limit, offset=offset)

    async def process_batch(
        self,
        raw_items: Iterable[RawTransferItem],
        idempotency_key: str,
    ) -> BatchExecutionResult:
        if not idempotency_key.strip():
            raise DomainError("Idempotency-Key header cannot be blank")

        instructions = list(self._stream_validate(raw_items))
        if not instructions:
            raise DomainError("Batch must contain at least one transfer instruction")

        payload_hash = self._compute_payload_hash(instructions)
        trace_id = trace_id_ctx.get()

        cached_json = await self._repo.get_idempotent_response(idempotency_key, payload_hash)
        if cached_json is not None:
            return self._deserialize_result(cached_json, replayed=True)

        batch_id = str(uuid.uuid4())
        serializer = _JsonBatchSerializer(batch_id=batch_id, trace_id=trace_id)

        committed_json = await self._repo.execute_atomic_batch(
            batch_id=batch_id,
            instructions=instructions,
            trace_id=trace_id,
            idempotency_key=idempotency_key,
            payload_hash=payload_hash,
            response_builder=serializer,
        )

        parsed = json.loads(committed_json)
        replayed = str(parsed["batch_id"]) != batch_id
        result = self._deserialize_result(committed_json, replayed=replayed)

        if not replayed:
            await self._dispatch_notifications(result.entries)

        return result

    @staticmethod
    def _stream_validate(raw_items: Iterable[RawTransferItem]) -> Iterator[TransferInstruction]:
        for item in raw_items:
            yield TransferInstruction(
                from_wallet_id=item.from_wallet_id.strip(),
                to_wallet_id=item.to_wallet_id.strip(),
                amount=Money(cents=item.amount_cents),
            )

    @staticmethod
    def _compute_payload_hash(instructions: list[TransferInstruction]) -> str:
        canonical = json.dumps(
            [{"from": i.from_wallet_id, "to": i.to_wallet_id, "cents": i.amount.cents} for i in instructions],
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _deserialize_result(raw_json: str, replayed: bool) -> BatchExecutionResult:
        data = json.loads(raw_json)
        entries = [
            LedgerEntry(
                entry_id=str(e["entry_id"]),
                batch_id=str(e["batch_id"]),
                from_wallet_id=str(e["from_wallet_id"]),
                to_wallet_id=str(e["to_wallet_id"]),
                amount_cents=int(e["amount_cents"]),
                trace_id=str(e["trace_id"]),
                created_at=str(e["created_at"]),
            )
            for e in data["entries"]
        ]
        return BatchExecutionResult(
            batch_id=str(data["batch_id"]),
            trace_id=str(data["trace_id"]),
            replayed=replayed,
            entries=entries,
        )

    async def _dispatch_notifications(self, entries: list[LedgerEntry]) -> None:
        semaphore = asyncio.Semaphore(self._max_concurrency)

        async def _send(entry: LedgerEntry) -> None:
            async with semaphore:
                await self._sink.notify(entry)

        async with asyncio.TaskGroup() as tg:
            for entry in entries:
                tg.create_task(_send(entry))

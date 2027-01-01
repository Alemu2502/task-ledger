"""Facade uniting DatabaseManager, WalletStore, and AtomicBatchExecutor under LedgerRepository."""

from backend.domain import (
    LedgerRepository,
    PaginatedLedger,
    PaginatedWallets,
    ResponseSerializer,
    TransferInstruction,
    Wallet,
)
from backend.repository.batch_executor import AtomicBatchExecutor
from backend.repository.database import DatabaseManager
from backend.repository.wallet_store import WalletStore

class SqliteLedgerRepository(LedgerRepository):
    """Composite repository implementing the abstract LedgerRepository contract."""

    def __init__(self, db_path: str = "ledger.db") -> None:
        self._db = DatabaseManager(db_path=db_path)
        self._store = WalletStore(db=self._db)
        self._executor = AtomicBatchExecutor(db=self._db)

    async def init_schema(self) -> None:
        await self._db.init_schema()

    async def create_wallet(self, wallet: Wallet) -> Wallet:
        return await self._store.create_wallet(wallet)

    async def get_wallet(self, wallet_id: str) -> Wallet:
        return await self._store.get_wallet(wallet_id)

    async def list_wallets(
        self, search: str = "", limit: int = 5, offset: int = 0
    ) -> PaginatedWallets:
        return await self._store.list_wallets(search=search, limit=limit, offset=offset)

    async def list_entries(
        self, search: str = "", limit: int = 10, offset: int = 0
    ) -> PaginatedLedger:
        return await self._store.list_entries(search=search, limit=limit, offset=offset)

    async def get_idempotent_response(self, key: str, payload_hash: str) -> str | None:
        return await self._store.get_idempotent_response(key=key, payload_hash=payload_hash)

    async def execute_atomic_batch(
        self,
        batch_id: str,
        instructions: list[TransferInstruction],
        trace_id: str,
        idempotency_key: str,
        payload_hash: str,
        response_builder: ResponseSerializer,
    ) -> str:
        return await self._executor.execute(
            batch_id=batch_id,
            instructions=instructions,
            trace_id=trace_id,
            idempotency_key=idempotency_key,
            payload_hash=payload_hash,
            response_builder=response_builder,
        )

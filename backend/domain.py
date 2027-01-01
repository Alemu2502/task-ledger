"""Pure OOP domain models, invariants, exceptions, and repository interfaces."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

class DomainError(Exception):
    """Base exception for all domain invariant violations."""

class InsufficientFundsError(DomainError):
    """Raised when a wallet cannot cover a debit amount."""

class WalletFrozenError(DomainError):
    """Raised when attempting mutations on a frozen wallet."""

class EntityNotFoundError(DomainError):
    """Raised when a requested wallet or record does not exist."""

class DuplicateEntityError(DomainError):
    """Raised when creating an entity that already exists."""

class IdempotencyConflictError(DomainError):
    """Raised when an Idempotency-Key is reused with a different payload."""

class WalletStatus(StrEnum):
    ACTIVE = "ACTIVE"
    FROZEN = "FROZEN"

@dataclass(frozen=True, slots=True)
class Money:
    """Immutable value object representing currency strictly in integer cents."""

    cents: int

    def __post_init__(self) -> None:
        if isinstance(self.cents, bool) or not isinstance(self.cents, int):
            raise DomainError("Money cents must be a strict integer")
        if self.cents <= 0:
            raise DomainError(f"Transfer amount must be positive, got {self.cents}")

class Wallet:
    """Encapsulated domain entity enforcing balance and status invariants."""

    def __init__(
        self,
        wallet_id: str,
        owner: str,
        balance_cents: int,
        status: WalletStatus = WalletStatus.ACTIVE,
    ) -> None:
        if not wallet_id.strip() or not owner.strip():
            raise DomainError("wallet_id and owner cannot be blank")
        if balance_cents < 0:
            raise DomainError("Initial wallet balance cannot be negative")
        self._wallet_id = wallet_id.strip()
        self._owner = owner.strip()
        self._balance_cents = balance_cents
        self._status = status

    @property
    def wallet_id(self) -> str:
        return self._wallet_id

    @property
    def owner(self) -> str:
        return self._owner

    @property
    def balance_cents(self) -> int:
        return self._balance_cents

    @property
    def status(self) -> WalletStatus:
        return self._status

    def debit(self, amount: Money) -> None:
        self._ensure_active()
        if self._balance_cents < amount.cents:
            raise InsufficientFundsError(
                f"Wallet '{self._wallet_id}' has {self._balance_cents}c, needs {amount.cents}c"
            )
        self._balance_cents -= amount.cents

    def credit(self, amount: Money) -> None:
        self._ensure_active()
        self._balance_cents += amount.cents

    def freeze(self) -> None:
        self._status = WalletStatus.FROZEN

    def _ensure_active(self) -> None:
        if self._status != WalletStatus.ACTIVE:
            raise WalletFrozenError(f"Wallet '{self._wallet_id}' is frozen")

@dataclass(frozen=True, slots=True)
class TransferInstruction:
    """Validated transfer command between two wallets."""

    from_wallet_id: str
    to_wallet_id: str
    amount: Money

    def __post_init__(self) -> None:
        if self.from_wallet_id == self.to_wallet_id:
            raise DomainError("Cannot transfer funds to the same wallet")

@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """Immutable audit record of a committed transfer."""

    entry_id: str
    batch_id: str
    from_wallet_id: str
    to_wallet_id: str
    amount_cents: int
    trace_id: str
    created_at: str

@dataclass(frozen=True, slots=True)
class PaginatedWallets:
    """Paginated wallet slice paired with exact SQL-computed liquidity totals."""

    wallets: list[Wallet]
    total_count: int
    total_liquidity_cents: int
    limit: int
    offset: int

@dataclass(frozen=True, slots=True)
class PaginatedLedger:
    """Paginated ledger slice paired with exact SQL-computed totals."""

    entries: list[LedgerEntry]
    total_count: int
    total_volume_cents: int
    limit: int
    offset: int

class LedgerRepository(ABC):
    """Abstract persistence contract for ACID wallet & ledger operations."""

    @abstractmethod
    async def init_schema(self) -> None: ...

    @abstractmethod
    async def create_wallet(self, wallet: Wallet) -> Wallet: ...

    @abstractmethod
    async def get_wallet(self, wallet_id: str) -> Wallet: ...

    @abstractmethod
    async def list_wallets(
        self, search: str = "", limit: int = 5, offset: int = 0
    ) -> PaginatedWallets: ...

    @abstractmethod
    async def list_entries(
        self, search: str = "", limit: int = 10, offset: int = 0
    ) -> PaginatedLedger: ...

    @abstractmethod
    async def get_idempotent_response(self, key: str, payload_hash: str) -> str | None: ...

    @abstractmethod
    async def execute_atomic_batch(
        self,
        batch_id: str,
        instructions: list[TransferInstruction],
        trace_id: str,
        idempotency_key: str,
        payload_hash: str,
        response_builder: "ResponseSerializer",
    ) -> str: ...

class ResponseSerializer(ABC):
    """Callback interface to serialize committed entries inside the same ACID transaction."""

    @abstractmethod
    def serialize(self, entries: list[LedgerEntry]) -> str: ...

class NotificationSink(ABC):
    """Abstract async sink for post-commit transfer events."""

    @abstractmethod
    async def notify(self, entry: LedgerEntry) -> None: ...

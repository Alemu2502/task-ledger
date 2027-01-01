"""Thin FastAPI HTTP controllers and strict Pydantic v2 DTO schemas."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, Field

from backend.domain import (
    DomainError,
    DuplicateEntityError,
    EntityNotFoundError,
    IdempotencyConflictError,
    InsufficientFundsError,
    LedgerEntry,
    Wallet,
    WalletFrozenError,
)
from backend.service import BatchExecutionResult, RawTransferItem, TransferService

router = APIRouter(prefix="/api/v1", tags=["ledger"])

class CreateWalletRequest(BaseModel):
    wallet_id: str = Field(min_length=2, max_length=40, pattern=r"^[a-zA-Z0-9_-]+$")
    owner: str = Field(min_length=2, max_length=80)
    initial_balance_cents: int = Field(ge=0, le=100_000_000_00)

class WalletResponse(BaseModel):
    wallet_id: str
    owner: str
    balance_cents: int
    status: str

    @classmethod
    def from_domain(cls, wallet: Wallet) -> "WalletResponse":
        return cls(
            wallet_id=wallet.wallet_id,
            owner=wallet.owner,
            balance_cents=wallet.balance_cents,
            status=wallet.status.value,
        )

class PaginatedWalletsResponse(BaseModel):
    wallets: list[WalletResponse]
    total_count: int
    total_liquidity_cents: int
    limit: int
    offset: int

class TransferItemDTO(BaseModel):
    from_wallet_id: str = Field(min_length=2, max_length=40)
    to_wallet_id: str = Field(min_length=2, max_length=40)
    amount_cents: int = Field(gt=0, le=10_000_000_00)

class BatchTransferRequest(BaseModel):
    transfers: list[TransferItemDTO] = Field(min_length=1, max_length=100)

class LedgerEntryResponse(BaseModel):
    entry_id: str
    batch_id: str
    from_wallet_id: str
    to_wallet_id: str
    amount_cents: int
    trace_id: str
    created_at: str

    @classmethod
    def from_domain(cls, entry: LedgerEntry) -> "LedgerEntryResponse":
        return cls(
            entry_id=entry.entry_id,
            batch_id=entry.batch_id,
            from_wallet_id=entry.from_wallet_id,
            to_wallet_id=entry.to_wallet_id,
            amount_cents=entry.amount_cents,
            trace_id=entry.trace_id,
            created_at=entry.created_at,
        )

class PaginatedLedgerResponse(BaseModel):
    entries: list[LedgerEntryResponse]
    total_count: int
    total_volume_cents: int
    limit: int
    offset: int

class BatchTransferResponse(BaseModel):
    batch_id: str
    trace_id: str
    replayed: bool
    entries: list[LedgerEntryResponse]

    @classmethod
    def from_result(cls, result: BatchExecutionResult) -> "BatchTransferResponse":
        return cls(
            batch_id=result.batch_id,
            trace_id=result.trace_id,
            replayed=result.replayed,
            entries=[LedgerEntryResponse.from_domain(e) for e in result.entries],
        )

def get_transfer_service() -> TransferService:
    raise NotImplementedError("TransferService dependency not wired")

ServiceDep = Annotated[TransferService, Depends(get_transfer_service)]

@router.post("/wallets", response_model=WalletResponse, status_code=status.HTTP_201_CREATED)
async def create_wallet(body: CreateWalletRequest, service: ServiceDep) -> WalletResponse:
    try:
        wallet = await service.create_wallet(
            wallet_id=body.wallet_id,
            owner=body.owner,
            initial_balance_cents=body.initial_balance_cents,
        )
        return WalletResponse.from_domain(wallet)
    except DuplicateEntityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except DomainError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

@router.get("/wallets", response_model=PaginatedWalletsResponse)
async def list_wallets(
    service: ServiceDep,
    search: str = "",
    limit: int = 5,
    offset: int = 0,
) -> PaginatedWalletsResponse:
    page = await service.list_wallets(search=search, limit=limit, offset=offset)
    return PaginatedWalletsResponse(
        wallets=[WalletResponse.from_domain(w) for w in page.wallets],
        total_count=page.total_count,
        total_liquidity_cents=page.total_liquidity_cents,
        limit=page.limit,
        offset=page.offset,
    )

@router.get("/ledger", response_model=PaginatedLedgerResponse)
async def list_ledger_entries(
    service: ServiceDep,
    search: str = "",
    limit: int = 10,
    offset: int = 0,
) -> PaginatedLedgerResponse:
    page = await service.list_entries(search=search, limit=limit, offset=offset)
    return PaginatedLedgerResponse(
        entries=[LedgerEntryResponse.from_domain(e) for e in page.entries],
        total_count=page.total_count,
        total_volume_cents=page.total_volume_cents,
        limit=page.limit,
        offset=page.offset,
    )

@router.post("/transfers/batch", response_model=BatchTransferResponse)
async def execute_batch_transfer(
    body: BatchTransferRequest,
    response: Response,
    service: ServiceDep,
    idempotency_key: Annotated[str, Header(min_length=8, max_length=128)],
) -> BatchTransferResponse:
    raw_items = [
        RawTransferItem(
            from_wallet_id=t.from_wallet_id,
            to_wallet_id=t.to_wallet_id,
            amount_cents=t.amount_cents,
        )
        for t in body.transfers
    ]
    try:
        result = await service.process_batch(raw_items=raw_items, idempotency_key=idempotency_key)
        response.status_code = status.HTTP_200_OK if result.replayed else status.HTTP_201_CREATED
        return BatchTransferResponse.from_result(result)
    except IdempotencyConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (InsufficientFundsError, WalletFrozenError, DomainError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

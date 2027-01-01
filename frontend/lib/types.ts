export interface Wallet {
  wallet_id: string;
  owner: string;
  balance_cents: number;
  status: "ACTIVE" | "FROZEN";
}

export interface PaginatedWallets {
  wallets: Wallet[];
  total_count: number;
  total_liquidity_cents: number;
  limit: number;
  offset: number;
}

export interface TransferItem {
  from_wallet_id: string;
  to_wallet_id: string;
  amount_cents: number;
}

export interface LedgerEntry {
  entry_id: string;
  batch_id: string;
  from_wallet_id: string;
  to_wallet_id: string;
  amount_cents: number;
  trace_id: string;
  created_at: string;
}

export interface PaginatedLedger {
  entries: LedgerEntry[];
  total_count: number;
  total_volume_cents: number;
  limit: number;
  offset: number;
}

export interface BatchTransferResponse {
  batch_id: string;
  trace_id: string;
  replayed: boolean;
  entries: LedgerEntry[];
}

export interface ApiResult<T> {
  ok: boolean;
  status: number;
  data?: T;
  error?: string;
  traceId: string;
  processTimeMs: string;
}

import {
  ApiResult,
  BatchTransferResponse,
  PaginatedLedger,
  PaginatedWallets,
  TransferItem,
  Wallet,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api/v1";

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<ApiResult<T>> {
  const clientTraceId = `ui-${crypto.randomUUID().slice(0, 8)}`;

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        "X-Trace-ID": clientTraceId,
        ...(options.headers ?? {}),
      },
    });

    const traceId = res.headers.get("X-Trace-ID") ?? clientTraceId;
    const processTimeMs = res.headers.get("X-Process-Time-Ms") ?? "0";

    if (!res.ok) {
      const errBody = (await res.json().catch(() => ({}))) as {
        detail?: string | Array<{ msg: string }>;
      };
      const message = Array.isArray(errBody.detail)
        ? errBody.detail.map((d) => d.msg).join(", ")
        : errBody.detail ?? `HTTP ${res.status}`;

      return { ok: false, status: res.status, error: message, traceId, processTimeMs };
    }

    const data = (await res.json()) as T;
    return { ok: true, status: res.status, data, traceId, processTimeMs };
  } catch {
    return {
      ok: false,
      status: 0,
      error: "Backend unreachable. Ensure Uvicorn is running on port 8000.",
      traceId: clientTraceId,
      processTimeMs: "0",
    };
  }
}

export const ledgerApi = {
  listWallets: (search = "", limit = 5, offset = 0) =>
    request<PaginatedWallets>(
      `/wallets?search=${encodeURIComponent(search)}&limit=${limit}&offset=${offset}`
    ),

  createWallet: (payload: {
    wallet_id: string;
    owner: string;
    initial_balance_cents: number;
  }) =>
    request<Wallet>("/wallets", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listEntries: (search = "", limit = 10, offset = 0) =>
    request<PaginatedLedger>(
      `/ledger?search=${encodeURIComponent(search)}&limit=${limit}&offset=${offset}`
    ),

  executeBatch: (transfers: TransferItem[], idempotencyKey: string) =>
    request<BatchTransferResponse>("/transfers/batch", {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ transfers }),
    }),
};

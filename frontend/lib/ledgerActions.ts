import { ledgerApi } from "@/lib/api";
import { TransferItem, Wallet } from "@/lib/types";

export interface EventBanner {
  type: "success" | "replay" | "error";
  statusCode: number;
  title: string;
  detail: string;
  traceId: string;
  ms: string;
}

export async function seedSampleAccounts(): Promise<{
  ok: boolean;
  banner: EventBanner;
}> {
  const accounts = [
    { wallet_id: "treasury-main", owner: "Acme Corp Treasury", initial_balance_cents: 100000 },
    { wallet_id: "vendor-aws", owner: "Cloud Infrastructure Vendor", initial_balance_cents: 0 },
    { wallet_id: "contractor-sara", owner: "Sara M. (Design Contractor)", initial_balance_cents: 0 },
  ];

  let lastTrace = "seed-init";
  let lastMs = "0";

  for (const acc of accounts) {
    const res = await ledgerApi.createWallet(acc);
    lastTrace = res.traceId;
    lastMs = res.processTimeMs;
    if (!res.ok && res.status !== 409) {
      return {
        ok: false,
        banner: {
          type: "error",
          statusCode: res.status,
          title: "Seed Failed — Check Backend Server",
          detail: res.error ?? "Backend unreachable",
          traceId: res.traceId,
          ms: res.processTimeMs,
        },
      };
    }
  }

  return {
    ok: true,
    banner: {
      type: "success",
      statusCode: 201,
      title: "Sample Treasury & Payee Accounts Provisioned",
      detail: "treasury-main ($1,000.00), vendor-aws ($0.00), contractor-sara ($0.00)",
      traceId: lastTrace,
      ms: lastMs,
    },
  };
}

export async function runConcurrentRaceTest(
  items: TransferItem[],
  currentWallets: Wallet[]
): Promise<{ updatedWallets: Wallet[]; banner: EventBanner }> {
  const srcId = items[0].from_wallet_id;
  const dstId = items[0].to_wallet_id;
  const beforeSrc = currentWallets.find((w) => w.wallet_id === srcId)?.balance_cents ?? 0;
  const beforeDst = currentWallets.find((w) => w.wallet_id === dstId)?.balance_cents ?? 0;

  const results = await Promise.all(
    Array.from({ length: 5 }, (_, i) =>
      ledgerApi.executeBatch(items, `storm-${crypto.randomUUID().slice(0, 8)}-${i}`)
    )
  );

  const wRes = await ledgerApi.listWallets();
  const updatedWallets = wRes.ok && wRes.data ? wRes.data : currentWallets;

  const afterSrc = updatedWallets.find((w) => w.wallet_id === srcId)?.balance_cents ?? beforeSrc;
  const afterDst = updatedWallets.find((w) => w.wallet_id === dstId)?.balance_cents ?? beforeDst;

  const committed = results.filter((r) => r.status === 201).length;
  const rejected = results.filter((r) => r.status === 422).length;

  return {
    updatedWallets,
    banner: {
      type: "success",
      statusCode: 207,
      title: `5x Race Test: ${committed} Committed, ${rejected} Blocked by Write Lock`,
      detail: `${srcId}: $${(beforeSrc / 100).toFixed(2)} → $${(afterSrc / 100).toFixed(2)} | ${dstId}: $${(beforeDst / 100).toFixed(2)} → $${(afterDst / 100).toFixed(2)}`,
      traceId: results[0]?.traceId ?? "n/a",
      ms: results[0]?.processTimeMs ?? "0",
    },
  };
}

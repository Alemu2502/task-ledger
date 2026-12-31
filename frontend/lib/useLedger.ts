"use client";

import { useCallback, useEffect, useState } from "react";
import { ledgerApi } from "@/lib/api";
import {
  EventBanner,
  runConcurrentRaceTest,
  seedSampleAccounts,
} from "@/lib/ledgerActions";
import { PaginatedLedger, TransferItem, Wallet } from "@/lib/types";

export type { EventBanner };

const PAGE_SIZE = 10;

export function useLedger() {
  const [wallets, setWallets] = useState<Wallet[]>([]);
  const [ledger, setLedger] = useState<PaginatedLedger>({
    entries: [],
    total_count: 0,
    total_volume_cents: 0,
    limit: PAGE_SIZE,
    offset: 0,
  });
  const [banner, setBanner] = useState<EventBanner | null>(null);
  const [busy, setBusy] = useState(false);
  const [lastBatch, setLastBatch] = useState<{
    items: TransferItem[];
    key: string;
  } | null>(null);

  const refreshState = useCallback(
    async (targetOffset: number = ledger.offset) => {
      const [wRes, eRes] = await Promise.all([
        ledgerApi.listWallets(),
        ledgerApi.listEntries(PAGE_SIZE, targetOffset),
      ]);
      if (wRes.ok && wRes.data) setWallets(wRes.data);
      if (eRes.ok && eRes.data) setLedger(eRes.data);
    },
    [ledger.offset]
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      ledgerApi.listWallets(),
      ledgerApi.listEntries(PAGE_SIZE, 0),
    ]).then(([wRes, eRes]) => {
      if (!active) return;
      if (wRes.ok && wRes.data) setWallets(wRes.data);
      if (eRes.ok && eRes.data) setLedger(eRes.data);
    });
    return () => {
      active = false;
    };
  }, []);

  async function createWallet(
    walletId: string,
    owner: string,
    cents: number
  ): Promise<boolean> {
    setBusy(true);
    const res = await ledgerApi.createWallet({
      wallet_id: walletId,
      owner,
      initial_balance_cents: cents,
    });
    setBusy(false);

    if (!res.ok || !res.data) {
      setBanner({
        type: "error",
        statusCode: res.status,
        title: "Account Provisioning Rejected",
        detail: res.error ?? "Failed to create wallet",
        traceId: res.traceId,
        ms: res.processTimeMs,
      });
      return false;
    }

    setBanner({
      type: "success",
      statusCode: res.status,
      title: `Account '${res.data.wallet_id}' Provisioned`,
      detail: `Opening balance: $${(res.data.balance_cents / 100).toFixed(2)}`,
      traceId: res.traceId,
      ms: res.processTimeMs,
    });
    await refreshState(ledger.offset);
    return true;
  }

  async function seedDemoAccounts(): Promise<void> {
    setBusy(true);
    const outcome = await seedSampleAccounts();
    setBusy(false);
    setBanner(outcome.banner);
    if (outcome.ok) await refreshState(0);
  }

  async function executeBatch(
    items: TransferItem[],
    key: string,
    onCommitted?: () => void
  ): Promise<void> {
    setBusy(true);
    const res = await ledgerApi.executeBatch(items, key);
    setBusy(false);

    if (!res.ok || !res.data) {
      setBanner({
        type: "error",
        statusCode: res.status,
        title: "Transaction Aborted — Full ACID Rollback",
        detail: res.error ?? "Invariant violation",
        traceId: res.traceId,
        ms: res.processTimeMs,
      });
      await refreshState(ledger.offset);
      return;
    }

    if (!res.data.replayed) {
      setLastBatch({ items, key });
      onCommitted?.();
    }

    setBanner({
      type: res.data.replayed ? "replay" : "success",
      statusCode: res.status,
      title: res.data.replayed
        ? "Idempotent Replay Served — Zero Double Spend"
        : "Atomic Batch Settled",
      detail: `Batch ${res.data.batch_id} • Key ${key}`,
      traceId: res.traceId,
      ms: res.processTimeMs,
    });
    await refreshState(0);
  }

  async function replayLastBatch(): Promise<void> {
    if (!lastBatch) return;
    await executeBatch(lastBatch.items, lastBatch.key);
  }

  async function runRaceStorm(items: TransferItem[]): Promise<void> {
    if (items.length === 0) return;
    setBusy(true);
    const outcome = await runConcurrentRaceTest(items, wallets);
    setWallets(outcome.updatedWallets);
    setBanner(outcome.banner);
    const eRes = await ledgerApi.listEntries(PAGE_SIZE, 0);
    if (eRes.ok && eRes.data) setLedger(eRes.data);
    setBusy(false);
  }

  return {
    wallets,
    ledger,
    banner,
    busy,
    canReplay: lastBatch !== null,
    clearBanner: () => setBanner(null),
    refreshState: () => refreshState(ledger.offset),
    goToPage: (nextOffset: number) => refreshState(nextOffset),
    createWallet,
    seedDemoAccounts,
    executeBatch,
    replayLastBatch,
    runRaceStorm,
  };
}

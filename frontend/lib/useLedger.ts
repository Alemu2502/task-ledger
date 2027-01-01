"use client";

import { useCallback, useEffect, useState } from "react";
import { ledgerApi } from "@/lib/api";
import {
  EventBanner,
  runConcurrentRaceTest,
  seedSampleAccounts,
} from "@/lib/ledgerActions";
import { PaginatedLedger, PaginatedWallets, TransferItem } from "@/lib/types";

export type { EventBanner };

const WALLET_PAGE_SIZE = 5;
const LEDGER_PAGE_SIZE = 10;

export function useLedger() {
  const [walletPage, setWalletPage] = useState<PaginatedWallets>({
    wallets: [],
    total_count: 0,
    total_liquidity_cents: 0,
    limit: WALLET_PAGE_SIZE,
    offset: 0,
  });
  const [walletSearch, setWalletSearch] = useState("");
  const [ledger, setLedger] = useState<PaginatedLedger>({
    entries: [],
    total_count: 0,
    total_volume_cents: 0,
    limit: LEDGER_PAGE_SIZE,
    offset: 0,
  });
  const [ledgerSearch, setLedgerSearch] = useState("");
  const [banner, setBanner] = useState<EventBanner | null>(null);
  const [busy, setBusy] = useState(false);
  const [lastBatch, setLastBatch] = useState<{
    items: TransferItem[];
    key: string;
  } | null>(null);

  const refreshState = useCallback(
    async (
      wSearch: string = walletSearch,
      wOffset: number = walletPage.offset,
      lSearch: string = ledgerSearch,
      lOffset: number = ledger.offset
    ) => {
      const [wRes, eRes] = await Promise.all([
        ledgerApi.listWallets(wSearch, WALLET_PAGE_SIZE, wOffset),
        ledgerApi.listEntries(lSearch, LEDGER_PAGE_SIZE, lOffset),
      ]);
      if (wRes.ok && wRes.data) setWalletPage(wRes.data);
      if (eRes.ok && eRes.data) setLedger(eRes.data);
    },
    [walletSearch, walletPage.offset, ledgerSearch, ledger.offset]
  );

  useEffect(() => {
    let active = true;
    Promise.all([
      ledgerApi.listWallets("", WALLET_PAGE_SIZE, 0),
      ledgerApi.listEntries("", LEDGER_PAGE_SIZE, 0),
    ]).then(([wRes, eRes]) => {
      if (!active) return;
      if (wRes.ok && wRes.data) setWalletPage(wRes.data);
      if (eRes.ok && eRes.data) setLedger(eRes.data);
    });
    return () => {
      active = false;
    };
  }, []);

  async function searchWallets(query: string): Promise<void> {
    setWalletSearch(query);
    await refreshState(query, 0, ledgerSearch, ledger.offset);
  }

  async function searchLedger(query: string): Promise<void> {
    setLedgerSearch(query);
    await refreshState(walletSearch, walletPage.offset, query, 0);
  }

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
    await refreshState(walletSearch, walletPage.offset, ledgerSearch, ledger.offset);
    return true;
  }

  async function seedDemoAccounts(): Promise<void> {
    setBusy(true);
    const outcome = await seedSampleAccounts();
    setBusy(false);
    setBanner(outcome.banner);
    if (outcome.ok) await refreshState("", 0, "", 0);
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
      await refreshState();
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
    await refreshState(walletSearch, walletPage.offset, ledgerSearch, 0);
  }

  async function replayLastBatch(): Promise<void> {
    if (!lastBatch) return;
    await executeBatch(lastBatch.items, lastBatch.key);
  }

  async function runRaceStorm(items: TransferItem[]): Promise<void> {
    if (items.length === 0) return;
    setBusy(true);
    const outcome = await runConcurrentRaceTest(items, walletPage.wallets);
    setBanner(outcome.banner);
    await refreshState(walletSearch, walletPage.offset, ledgerSearch, 0);
    setBusy(false);
  }

  return {
    walletPage,
    walletSearch,
    ledger,
    ledgerSearch,
    banner,
    busy,
    canReplay: lastBatch !== null,
    clearBanner: () => setBanner(null),
    refreshState: () => refreshState(),
    searchWallets,
    searchLedger,
    goToWalletPage: (nextOffset: number) =>
      refreshState(walletSearch, nextOffset, ledgerSearch, ledger.offset),
    goToLedgerPage: (nextOffset: number) =>
      refreshState(walletSearch, walletPage.offset, ledgerSearch, nextOffset),
    createWallet,
    seedDemoAccounts,
    executeBatch,
    replayLastBatch,
    runRaceStorm,
  };
}

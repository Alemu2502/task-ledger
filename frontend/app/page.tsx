"use client";

import { AuditLedgerTable } from "@/components/AuditLedgerTable";
import { BatchTransferPanel } from "@/components/BatchTransferPanel";
import { WalletPanel } from "@/components/WalletPanel";
import { useLedger } from "@/lib/useLedger";

export default function LedgerConsolePage() {
  const {
    walletPage,
    walletSearch,
    ledger,
    ledgerSearch,
    banner,
    busy,
    canReplay,
    clearBanner,
    refreshState,
    searchWallets,
    searchLedger,
    goToWalletPage,
    goToLedgerPage,
    createWallet,
    seedDemoAccounts,
    executeBatch,
    replayLastBatch,
    runRaceStorm,
  } = useLedger();

  return (
    <main className="min-h-screen bg-neutral-50 text-neutral-900 p-6 md:p-10 font-sans antialiased">
      <div className="max-w-6xl mx-auto space-y-6">
        <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-5 border-b border-neutral-200">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-md bg-neutral-900 flex items-center justify-center font-mono text-xs font-bold text-white">
              TL
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-neutral-900">
                TaskLedger
              </h1>
              <p className="text-xs text-neutral-500">
                ACID Settlement • Idempotency Enforcement • Serialized Write Locks
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-white text-neutral-700 border border-neutral-200">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
              API Connected
            </span>
            <button
              onClick={() => void refreshState()}
              className="px-3 py-1 text-xs font-medium bg-white hover:bg-neutral-100 text-neutral-800 rounded-md border border-neutral-200 cursor-pointer"
            >
              Sync
            </button>
          </div>
        </header>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white border border-neutral-200 rounded-lg p-4">
            <div className="text-xs text-neutral-500">Total Escrow Liquidity</div>
            <div className="mt-1 text-2xl font-semibold font-mono tabular-nums text-neutral-900">
              ${(walletPage.total_liquidity_cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="bg-white border border-neutral-200 rounded-lg p-4">
            <div className="text-xs text-neutral-500">Settled Volume</div>
            <div className="mt-1 text-2xl font-semibold font-mono tabular-nums text-neutral-900">
              ${(ledger.total_volume_cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}
            </div>
          </div>
          <div className="bg-white border border-neutral-200 rounded-lg p-4">
            <div className="text-xs text-neutral-500">Accounts / Audit Entries</div>
            <div className="mt-1 text-2xl font-semibold font-mono tabular-nums text-neutral-900">
              {walletPage.total_count} <span className="text-sm font-normal text-neutral-400">/ {ledger.total_count}</span>
            </div>
          </div>
        </div>

        {banner && (
          <div className="p-3.5 rounded-lg bg-white border border-neutral-300 text-sm flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <div className="flex items-center gap-2 font-medium text-neutral-900">
                <span
                  className={`w-2 h-2 rounded-full ${
                    banner.type === "error"
                      ? "bg-red-600"
                      : banner.type === "replay"
                      ? "bg-amber-500"
                      : "bg-emerald-600"
                  }`}
                />
                <span className="px-1.5 py-0.5 text-[11px] font-mono rounded bg-neutral-100 text-neutral-700 border border-neutral-200">
                  HTTP {banner.statusCode}
                </span>
                <span>{banner.title}</span>
              </div>
              <div className="mt-1 text-xs text-neutral-600">{banner.detail}</div>
            </div>

            <div className="flex items-center gap-4 text-xs font-mono text-neutral-500 sm:text-right shrink-0">
              <div>
                <div>Trace: {banner.traceId}</div>
                <div>Latency: {banner.ms} ms</div>
              </div>
              <button
                type="button"
                onClick={clearBanner}
                className="p-1 rounded hover:bg-neutral-100 text-neutral-500 hover:text-neutral-900 cursor-pointer"
                title="Dismiss"
              >
                ✕
              </button>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <WalletPanel
            walletPage={walletPage}
            search={walletSearch}
            busy={busy}
            onSearch={searchWallets}
            onPageChange={goToWalletPage}
            onCreate={createWallet}
            onSeedDemo={seedDemoAccounts}
          />
          <BatchTransferPanel
            wallets={walletPage.wallets}
            busy={busy}
            canReplay={canReplay}
            onExecute={executeBatch}
            onReplayLast={replayLastBatch}
            onRaceStorm={runRaceStorm}
          />
        </div>

        <AuditLedgerTable
          ledger={ledger}
          search={ledgerSearch}
          busy={busy}
          onSearch={searchLedger}
          onPageChange={goToLedgerPage}
        />
      </div>
    </main>
  );
}

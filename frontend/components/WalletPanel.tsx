"use client";

import { useState } from "react";
import { PaginatedWallets } from "@/lib/types";

interface WalletPanelProps {
  walletPage: PaginatedWallets;
  search: string;
  busy: boolean;
  onSearch: (query: string) => Promise<void>;
  onPageChange: (nextOffset: number) => Promise<void>;
  onCreate: (walletId: string, owner: string, cents: number) => Promise<boolean>;
  onSeedDemo: () => Promise<void>;
}

export function WalletPanel({
  walletPage,
  search,
  busy,
  onSearch,
  onPageChange,
  onCreate,
  onSeedDemo,
}: WalletPanelProps) {
  const [walletId, setWalletId] = useState("");
  const [owner, setOwner] = useState("");
  const [dollars, setDollars] = useState("500.00");

  const { wallets, total_count, limit, offset } = walletPage;
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total_count / limit));
  const hasPrev = offset > 0;
  const hasNext = offset + limit < total_count;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const cents = Math.round(parseFloat(dollars || "0") * 100);
    const created = await onCreate(walletId.trim(), owner.trim(), cents);
    if (created) {
      setWalletId("");
      setOwner("");
    }
  }

  return (
    <section className="bg-white border border-neutral-200 rounded-lg p-5 flex flex-col justify-between space-y-5">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-neutral-900">Accounts</h2>
            <p className="text-xs text-neutral-500">Integer-cent protected balances</p>
          </div>
          {total_count === 0 && (
            <button
              type="button"
              disabled={busy}
              onClick={() => void onSeedDemo()}
              className="px-2.5 py-1 text-xs font-medium bg-neutral-100 hover:bg-neutral-200 text-neutral-800 border border-neutral-300 rounded-md cursor-pointer"
            >
              Seed Sample Accounts
            </button>
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="block text-[11px] font-medium text-neutral-600 mb-1">
                Account ID
              </label>
              <input
                required
                pattern="^[a-zA-Z0-9_-]+$"
                placeholder="treasury-main"
                value={walletId}
                onChange={(e) => setWalletId(e.target.value)}
                className="w-full px-3 py-1.5 bg-white border border-neutral-300 focus:border-neutral-900 focus:outline-none rounded-md text-sm text-neutral-900"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-neutral-600 mb-1">
                Deposit (USD)
              </label>
              <input
                required
                type="number"
                step="0.01"
                min="0"
                value={dollars}
                onChange={(e) => setDollars(e.target.value)}
                className="w-full px-3 py-1.5 bg-white border border-neutral-300 focus:border-neutral-900 focus:outline-none rounded-md text-sm font-mono tabular-nums text-neutral-900"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-medium text-neutral-600 mb-1">
              Legal Entity
            </label>
            <input
              required
              placeholder="Acme Corp Treasury"
              value={owner}
              onChange={(e) => setOwner(e.target.value)}
              className="w-full px-3 py-1.5 bg-white border border-neutral-300 focus:border-neutral-900 focus:outline-none rounded-md text-sm text-neutral-900"
            />
          </div>

          <button
            disabled={busy}
            type="submit"
            className="w-full py-2 bg-neutral-900 hover:bg-neutral-800 disabled:opacity-50 text-white rounded-md text-xs font-medium transition-colors cursor-pointer"
          >
            Provision Account
          </button>
        </form>
      </div>

      <div className="space-y-2.5 pt-4 border-t border-neutral-200">
        <div className="flex items-center justify-between gap-2">
          <input
            type="search"
            placeholder="Filter accounts..."
            value={search}
            onChange={(e) => void onSearch(e.target.value)}
            className="w-full px-2.5 py-1 bg-neutral-50 border border-neutral-200 focus:border-neutral-900 focus:outline-none rounded text-xs"
          />
          <div className="flex items-center gap-1 text-[11px] font-mono text-neutral-500 shrink-0">
            <span>
              {currentPage}/{totalPages}
            </span>
            <button
              type="button"
              disabled={busy || !hasPrev}
              onClick={() => void onPageChange(Math.max(0, offset - limit))}
              className="px-1.5 py-0.5 border border-neutral-300 rounded disabled:opacity-40 cursor-pointer"
            >
              ‹
            </button>
            <button
              type="button"
              disabled={busy || !hasNext}
              onClick={() => void onPageChange(offset + limit)}
              className="px-1.5 py-0.5 border border-neutral-300 rounded disabled:opacity-40 cursor-pointer"
            >
              ›
            </button>
          </div>
        </div>

        <div className="space-y-2">
          {wallets.length === 0 ? (
            <p className="text-xs text-neutral-400 text-center py-6">
              No matching accounts.
            </p>
          ) : (
            wallets.map((w) => (
              <div
                key={w.wallet_id}
                className="flex items-center justify-between p-2.5 bg-neutral-50 rounded-md border border-neutral-200"
              >
                <div>
                  <div className="font-mono text-xs font-semibold text-neutral-900">
                    {w.wallet_id}
                  </div>
                  <div className="text-[11px] text-neutral-500">{w.owner}</div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-sm font-semibold tabular-nums text-neutral-900">
                    ${(w.balance_cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2 })}
                  </div>
                  <div className="inline-flex items-center gap-1 text-[10px] font-mono text-neutral-500">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-600" />
                    {w.status}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}

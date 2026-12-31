"use client";

import { useState, useSyncExternalStore } from "react";
import { DraftRow, TransferRowItem } from "@/components/TransferRowItem";
import { TransferItem, Wallet } from "@/lib/types";

interface BatchTransferPanelProps {
  wallets: Wallet[];
  busy: boolean;
  canReplay: boolean;
  onExecute: (items: TransferItem[], key: string, onCommitted?: () => void) => Promise<void>;
  onReplayLast: () => Promise<void>;
  onRaceStorm: (items: TransferItem[]) => Promise<void>;
}

const emptySubscribe = () => () => {};
let initialClientUuid = "";
function getClientUuidSnapshot() {
  if (!initialClientUuid && typeof crypto !== "undefined") {
    initialClientUuid = crypto.randomUUID();
  }
  return initialClientUuid;
}

export function BatchTransferPanel({
  wallets,
  busy,
  canReplay,
  onExecute,
  onReplayLast,
  onRaceStorm,
}: BatchTransferPanelProps) {
  const defaultUuid = useSyncExternalStore(emptySubscribe, getClientUuidSnapshot, () => "");
  const [customKey, setCustomKey] = useState<string | null>(null);
  const idempotencyKey = customKey ?? defaultUuid;
  const [rows, setRows] = useState<DraftRow[]>([{ from: "", to: "", dollars: "150.00" }]);

  function toTransferItems(): TransferItem[] {
    return rows.map((r) => ({
      from_wallet_id: r.from.trim(),
      to_wallet_id: r.to.trim(),
      amount_cents: Math.round(parseFloat(r.dollars || "0") * 100),
    }));
  }

  function updateRow(idx: number, field: keyof DraftRow, val: string) {
    setRows((prev) => prev.map((row, i) => (i === idx ? { ...row, [field]: val } : row)));
  }

  const totalBatchDollars = rows.reduce((sum, r) => sum + (parseFloat(r.dollars) || 0), 0);

  return (
    <section className="lg:col-span-2 bg-white border border-neutral-200 rounded-lg p-5 flex flex-col justify-between space-y-5">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-3.5 border-b border-neutral-200">
          <div>
            <h2 className="text-sm font-semibold text-neutral-900">
              Atomic Settlement Batch
            </h2>
            <p className="text-xs text-neutral-500">
              Auto-rotates Idempotency-Key after commit; multi-leg batches roll back together on failure
            </p>
          </div>

          <div className="flex items-center gap-2 bg-neutral-50 px-2.5 py-1 rounded-md border border-neutral-200">
            <span className="text-[11px] font-medium text-neutral-500">Key</span>
            <input
              value={idempotencyKey}
              onChange={(e) => setCustomKey(e.target.value)}
              className="bg-transparent text-xs font-mono text-neutral-800 focus:outline-none w-52"
            />
            <button
              type="button"
              onClick={() => setCustomKey(crypto.randomUUID())}
              className="px-2 py-0.5 text-[11px] font-medium bg-white hover:bg-neutral-100 text-neutral-700 border border-neutral-300 rounded cursor-pointer"
            >
              New
            </button>
          </div>
        </div>

        <div className="space-y-2.5">
          {rows.map((row, idx) => (
            <TransferRowItem
              key={idx}
              row={row}
              index={idx}
              wallets={wallets}
              canRemove={rows.length > 1}
              onChange={updateRow}
              onRemove={(i) => setRows(rows.filter((_, rIdx) => rIdx !== i))}
            />
          ))}

          <div className="flex items-center justify-between pt-1">
            <button
              type="button"
              onClick={() => setRows([...rows, { from: "", to: "", dollars: "150.00" }])}
              className="text-xs font-medium text-neutral-700 hover:text-neutral-950 underline underline-offset-2 cursor-pointer"
            >
              + Add Transfer Leg
            </button>
            <div className="text-xs text-neutral-500">
              Batch Total:{" "}
              <span className="font-mono font-semibold text-neutral-900">
                ${totalBatchDollars.toFixed(2)}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="pt-4 border-t border-neutral-200 flex flex-wrap items-center justify-between gap-2.5">
        <button
          disabled={busy || !idempotencyKey}
          type="button"
          onClick={() =>
            void onExecute(toTransferItems(), idempotencyKey, () =>
              setCustomKey(crypto.randomUUID())
            )
          }
          className="px-4 py-2 bg-neutral-900 hover:bg-neutral-800 disabled:opacity-50 text-white rounded-md text-xs font-medium transition-colors cursor-pointer"
        >
          Commit Batch
        </button>

        <div className="flex flex-wrap items-center gap-2">
          <button
            disabled={busy || !canReplay}
            type="button"
            onClick={() => void onReplayLast()}
            className="px-3 py-2 bg-white hover:bg-neutral-100 border border-neutral-300 disabled:opacity-40 text-neutral-800 rounded-md text-xs font-medium transition-colors cursor-pointer"
          >
            Replay Previous Key
          </button>
          <button
            disabled={busy}
            type="button"
            onClick={() => void onRaceStorm(toTransferItems())}
            className="px-3 py-2 bg-white hover:bg-neutral-100 border border-neutral-300 disabled:opacity-50 text-neutral-800 rounded-md text-xs font-medium transition-colors cursor-pointer"
          >
            Run 5x Concurrent Race Test
          </button>
        </div>
      </div>
    </section>
  );
}

import { Wallet } from "@/lib/types";

export interface DraftRow {
  from: string;
  to: string;
  dollars: string;
}

interface TransferRowItemProps {
  row: DraftRow;
  index: number;
  wallets: Wallet[];
  canRemove: boolean;
  onChange: (index: number, field: keyof DraftRow, value: string) => void;
  onRemove: (index: number) => void;
}

export function TransferRowItem({
  row,
  index,
  wallets,
  canRemove,
  onChange,
  onRemove,
}: TransferRowItemProps) {
  return (
    <div className="grid grid-cols-12 gap-3 items-center bg-slate-50/80 p-3 rounded-xl border border-slate-200/80">
      <div className="col-span-4">
        <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
          Source Treasury
        </label>
        <select
          value={row.from}
          onChange={(e) => onChange(index, "from", e.target.value)}
          className="w-full px-2.5 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-800 focus:border-indigo-600 focus:outline-none"
        >
          <option value="">Select source...</option>
          {wallets.map((w) => (
            <option key={w.wallet_id} value={w.wallet_id}>
              {w.wallet_id} (${(w.balance_cents / 100).toFixed(2)})
            </option>
          ))}
        </select>
      </div>

      <div className="col-span-4">
        <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
          Payee Account
        </label>
        <select
          value={row.to}
          onChange={(e) => onChange(index, "to", e.target.value)}
          className="w-full px-2.5 py-2 bg-white border border-slate-300 rounded-lg text-sm text-slate-800 focus:border-indigo-600 focus:outline-none"
        >
          <option value="">Select payee...</option>
          {wallets.map((w) => (
            <option key={w.wallet_id} value={w.wallet_id}>
              {w.wallet_id} (${(w.balance_cents / 100).toFixed(2)})
            </option>
          ))}
        </select>
      </div>

      <div className="col-span-3">
        <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
          Amount (USD)
        </label>
        <input
          type="number"
          step="0.01"
          min="0.01"
          value={row.dollars}
          onChange={(e) => onChange(index, "dollars", e.target.value)}
          className="w-full px-3 py-2 bg-white border border-slate-300 rounded-lg text-sm font-mono tabular-nums text-slate-900 focus:border-indigo-600 focus:outline-none"
        />
      </div>

      <div className="col-span-1 pt-4 text-center">
        {canRemove && (
          <button
            type="button"
            onClick={() => onRemove(index)}
            className="p-1.5 text-xs text-slate-400 hover:text-red-600 rounded-lg hover:bg-red-50 transition-colors cursor-pointer"
            title="Remove leg"
          >
            ✕
          </button>
        )}
      </div>
    </div>
  );
}

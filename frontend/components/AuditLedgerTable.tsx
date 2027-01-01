import { PaginatedLedger } from "@/lib/types";

interface AuditLedgerTableProps {
  ledger: PaginatedLedger;
  search: string;
  busy: boolean;
  onSearch: (query: string) => Promise<void>;
  onPageChange: (nextOffset: number) => Promise<void>;
}

export function AuditLedgerTable({
  ledger,
  search,
  busy,
  onSearch,
  onPageChange,
}: AuditLedgerTableProps) {
  const { entries, total_count, limit, offset } = ledger;
  const currentPage = Math.floor(offset / limit) + 1;
  const totalPages = Math.max(1, Math.ceil(total_count / limit));
  const hasPrev = offset > 0;
  const hasNext = offset + limit < total_count;

  return (
    <section className="bg-white border border-neutral-200 rounded-lg p-5">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 className="text-sm font-semibold text-neutral-900">
            Immutable Settlement Audit Log
          </h2>
          <p className="text-xs text-neutral-500">
            Append-only committed entries traced end-to-end via X-Trace-ID
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-mono text-neutral-600">
          <input
            type="search"
            placeholder="Search trace, batch, or wallet..."
            value={search}
            onChange={(e) => void onSearch(e.target.value)}
            className="px-2.5 py-1 bg-neutral-50 border border-neutral-200 focus:border-neutral-900 focus:outline-none rounded font-sans text-xs w-56"
          />
          <span>
            Page {currentPage} of {totalPages} ({total_count} total)
          </span>
          <button
            type="button"
            disabled={busy || !hasPrev}
            onClick={() => void onPageChange(Math.max(0, offset - limit))}
            className="px-2.5 py-1 bg-white hover:bg-neutral-100 disabled:opacity-40 border border-neutral-300 rounded cursor-pointer"
          >
            Prev
          </button>
          <button
            type="button"
            disabled={busy || !hasNext}
            onClick={() => void onPageChange(offset + limit)}
            className="px-2.5 py-1 bg-white hover:bg-neutral-100 disabled:opacity-40 border border-neutral-300 rounded cursor-pointer"
          >
            Next
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-neutral-500 uppercase tracking-wider border-b border-neutral-200 bg-neutral-50">
            <tr>
              <th className="py-2.5 px-3 font-medium">Trace ID</th>
              <th className="py-2.5 px-3 font-medium">Source</th>
              <th className="py-2.5 px-3 font-medium">Payee</th>
              <th className="py-2.5 px-3 font-medium text-right">Amount</th>
              <th className="py-2.5 px-3 font-medium">Batch ID</th>
              <th className="py-2.5 px-3 font-medium">Settled At</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-200 font-mono">
            {entries.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-10 text-center font-sans text-neutral-400">
                  No matching ledger entries found.
                </td>
              </tr>
            ) : (
              entries.map((entry) => (
                <tr key={entry.entry_id} className="hover:bg-neutral-50">
                  <td className="py-2.5 px-3 text-neutral-900 font-medium">{entry.trace_id}</td>
                  <td className="py-2.5 px-3 text-neutral-700">{entry.from_wallet_id}</td>
                  <td className="py-2.5 px-3 text-neutral-700">{entry.to_wallet_id}</td>
                  <td className="py-2.5 px-3 text-right tabular-nums text-neutral-900 font-semibold">
                    ${(entry.amount_cents / 100).toFixed(2)}
                  </td>
                  <td className="py-2.5 px-3 text-neutral-500">{entry.batch_id.slice(0, 12)}…</td>
                  <td className="py-2.5 px-3 text-neutral-500">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

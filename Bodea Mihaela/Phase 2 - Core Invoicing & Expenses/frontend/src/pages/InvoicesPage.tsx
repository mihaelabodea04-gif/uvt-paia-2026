import { useCallback, useEffect, useState } from "react";
import { InvoiceBuilderDrawer } from "../components/molecules/InvoiceBuilderDrawer";
import { InvoiceDetailDrawer } from "../components/molecules/InvoiceDetailDrawer";
import { useAuth } from "../hooks/useAuth";
import { formatDate } from "../hooks/useFormErrors";
import { api, ApiError } from "../services/api";
import type { Client, Invoice, InvoiceStatus, InvoiceSummary } from "../services/types";

type DrawerState =
  | { mode: "closed" }
  | { mode: "create" }
  | { mode: "edit"; invoice: Invoice }
  | { mode: "detail"; invoice: Invoice };

const STATUS_TABS: Array<{ value: InvoiceStatus | ""; label: string }> = [
  { value: "", label: "All" },
  { value: "draft", label: "Draft" },
  { value: "sent", label: "Sent" },
  { value: "paid", label: "Paid" },
  { value: "overdue", label: "Overdue" },
  { value: "cancelled", label: "Cancelled" },
];

export function InvoicesPage() {
  const { session, isOwner } = useAuth();
  const [statusFilter, setStatusFilter] = useState<InvoiceStatus | "">("");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Invoice[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [summary, setSummary] = useState<InvoiceSummary | null>(null);
  const [clients, setClients] = useState<Client[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<DrawerState>({ mode: "closed" });
  const [pendingDelete, setPendingDelete] = useState<Invoice | null>(null);

  const loadData = useCallback(
    async (cursor: string | null = null, append = false) => {
      setLoading(true);
      setError(null);
      try {
        const [page, sum] = await Promise.all([
          api.listInvoices({
            status: statusFilter,
            q: query.trim() || undefined,
            cursor,
            limit: 25,
          }),
          api.getInvoiceSummary(),
        ]);
        setItems((curr) => (append ? [...curr, ...page.items] : page.items));
        setNextCursor(page.next_cursor);
        setSummary(sum);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not load invoices.");
      } finally {
        setLoading(false);
      }
    },
    [statusFilter, query],
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadData(null, false);
    }, 200);
    return () => clearTimeout(timer);
  }, [loadData]);

  useEffect(() => {
    void (async () => {
      try {
        const res = await api.listClients({ limit: 100 });
        setClients(res.items);
      } catch {
        // Handled when opening builder if empty
      }
    })();
  }, []);

  async function refreshSummary() {
    try {
      setSummary(await api.getInvoiceSummary());
    } catch {
      // Non-blocking
    }
  }

  function handleSaved(saved: Invoice, created: boolean) {
    setDrawer({ mode: "detail", invoice: saved });
    if (created) {
      void loadData(null, false);
    } else {
      setItems((curr) => curr.map((inv) => (inv.id === saved.id ? saved : inv)));
      void refreshSummary();
    }
  }

  function handleUpdated(updated: Invoice) {
    setDrawer({ mode: "detail", invoice: updated });
    setItems((curr) => curr.map((inv) => (inv.id === updated.id ? updated : inv)));
    void refreshSummary();
  }

  async function confirmDelete() {
    if (!pendingDelete) return;
    const target = pendingDelete;
    setPendingDelete(null);
    setRowError(null);
    try {
      await api.deleteInvoice(target.id);
      setItems((curr) => curr.filter((inv) => inv.id !== target.id));
      void refreshSummary();
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Could not delete this invoice.");
    }
  }

  async function quickPdf(inv: Invoice) {
    setRowError(null);
    try {
      await api.downloadInvoicePdf(inv.id, `${inv.invoice_number}.pdf`);
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Could not download PDF.");
    }
  }

  return (
    <section>
      <header className="page-header">
        <div>
          <h1>Invoices</h1>
          <p className="muted">
            Create, send, track payments, and export PDFs for {session?.workspace.business_name}.
          </p>
        </div>
        <button
          type="button"
          className="button button--primary"
          onClick={() => setDrawer({ mode: "create" })}
          disabled={!isOwner}
          title={isOwner ? undefined : "You have read-only access to this workspace."}
          data-testid="new-invoice"
        >
          + New invoice
        </button>
      </header>

      {summary && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="kpi-card__label">Paid ({summary.base_currency})</span>
            <strong className="kpi-card__value">
              {summary.paid_base_total} {summary.base_currency}
            </strong>
            <span className="kpi-card__sub">{summary.paid_count} paid invoices</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-card__label">Outstanding ({summary.base_currency})</span>
            <strong className="kpi-card__value">
              {summary.outstanding_base_total} {summary.base_currency}
            </strong>
            <span className="kpi-card__sub">{summary.sent_count + summary.overdue_count} awaiting payment</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-card__label">Overdue ({summary.base_currency})</span>
            <strong className="kpi-card__value" style={{ color: summary.overdue_count > 0 ? "var(--danger)" : undefined }}>
              {summary.overdue_base_total} {summary.base_currency}
            </strong>
            <span className="kpi-card__sub">{summary.overdue_count} overdue</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-card__label">Drafts</span>
            <strong className="kpi-card__value">{summary.draft_count}</strong>
            <span className="kpi-card__sub">{summary.total_count} total invoices</span>
          </div>
        </div>
      )}

      <div className="tabs" role="tablist" aria-label="Invoice status filter">
        {STATUS_TABS.map((tab) => (
          <button
            key={tab.value || "all"}
            type="button"
            role="tab"
            aria-selected={statusFilter === tab.value}
            className={statusFilter === tab.value ? "tab is-active" : "tab"}
            onClick={() => setStatusFilter(tab.value)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="toolbar">
        <label className="search">
          <span className="visually-hidden">Search invoices</span>
          <input
            type="search"
            placeholder="Search invoice # or client name…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            data-testid="invoice-search"
          />
        </label>
        <span className="muted toolbar__count">{loading && items.length === 0 ? "Loading…" : `${items.length} shown`}</span>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}{" "}
          <button type="button" className="link" onClick={() => void loadData(null, false)}>
            Retry
          </button>
        </p>
      )}
      {rowError && (
        <p className="alert" role="alert">
          {rowError}
        </p>
      )}

      <div className="table-card">
        <table>
          <thead>
            <tr>
              <th scope="col">Invoice</th>
              <th scope="col">Client</th>
              <th scope="col">Status</th>
              <th scope="col">Issue / Due</th>
              <th scope="col" className="num">Total</th>
              <th scope="col">
                <span className="visually-hidden">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((inv) => {
              const displayStatus = inv.is_overdue && inv.status === "sent" ? "overdue" : inv.status;
              return (
                <tr key={inv.id} data-testid="invoice-row">
                  <td>
                    <button
                      type="button"
                      className="link link--strong"
                      onClick={() => setDrawer({ mode: "detail", invoice: inv })}
                    >
                      {inv.invoice_number}
                    </button>
                    <div className="cell-sub">{inv.items.length} line item{inv.items.length === 1 ? "" : "s"}</div>
                  </td>
                  <td>{inv.client_name}</td>
                  <td>
                    <span className={`badge badge--${displayStatus}`}>{displayStatus.toUpperCase()}</span>
                  </td>
                  <td>
                    <div>{formatDate(inv.issue_date)}</div>
                    <div className="cell-sub">Due {formatDate(inv.due_date)}</div>
                  </td>
                  <td className="num">
                    <strong>
                      {inv.total} {inv.currency}
                    </strong>
                    {inv.discount_total !== "0.00" && (
                      <div className="cell-sub" style={{ justifyContent: "flex-end" }}>
                        Disc −{inv.discount_total}
                      </div>
                    )}
                  </td>
                  <td className="cell-actions">
                    <button type="button" className="button button--small" onClick={() => void quickPdf(inv)}>
                      PDF
                    </button>
                    <button
                      type="button"
                      className="button button--small"
                      onClick={() => setDrawer({ mode: "detail", invoice: inv })}
                    >
                      View
                    </button>
                    {isOwner && inv.status === "draft" && (
                      <button
                        type="button"
                        className="button button--small button--danger"
                        onClick={() => setPendingDelete(inv)}
                      >
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
            {!loading && items.length === 0 && !error && (
              <tr>
                <td colSpan={6} className="empty">
                  {query || statusFilter ? "No invoices match the current filter." : "No invoices yet. Create your first draft invoice."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
        {nextCursor && (
          <div className="table-card__footer">
            <button type="button" className="button" onClick={() => void loadData(nextCursor, true)} disabled={loading}>
              {loading ? "Loading…" : "Load more"}
            </button>
          </div>
        )}
      </div>

      {(drawer.mode === "create" || drawer.mode === "edit") && (
        <InvoiceBuilderDrawer
          invoice={drawer.mode === "edit" ? drawer.invoice : null}
          clients={clients}
          workspaceCurrency={session?.workspace.base_currency ?? "EUR"}
          onClose={() => setDrawer({ mode: "closed" })}
          onSaved={handleSaved}
        />
      )}

      {drawer.mode === "detail" && (
        <InvoiceDetailDrawer
          invoice={drawer.invoice}
          isOwner={isOwner}
          onClose={() => setDrawer({ mode: "closed" })}
          onUpdated={handleUpdated}
          onEditDraft={(inv) => setDrawer({ mode: "edit", invoice: inv })}
        />
      )}

      {pendingDelete && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="delete-inv-title">
          <div className="modal">
            <h2 id="delete-inv-title">Delete {pendingDelete.invoice_number}?</h2>
            <p className="muted">This permanently removes the draft invoice.</p>
            <div className="modal__actions">
              <button type="button" className="button" onClick={() => setPendingDelete(null)}>
                Cancel
              </button>
              <button type="button" className="button button--danger" onClick={() => void confirmDelete()}>
                Delete draft
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

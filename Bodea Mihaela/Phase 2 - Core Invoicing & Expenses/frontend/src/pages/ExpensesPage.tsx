import { useCallback, useEffect, useState } from "react";
import { ExpenseDrawer } from "../components/molecules/ExpenseDrawer";
import { useAuth } from "../hooks/useAuth";
import { formatDate } from "../hooks/useFormErrors";
import { api, ApiError } from "../services/api";
import { EXPENSE_CATEGORIES, type Expense, type ExpenseSummary } from "../services/types";

type DrawerState = { mode: "closed" } | { mode: "create" } | { mode: "edit"; expense: Expense };

export function ExpensesPage() {
  const { session, isOwner } = useAuth();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [deductibleFilter, setDeductibleFilter] = useState<"" | "true" | "false">("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [items, setItems] = useState<Expense[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [summary, setSummary] = useState<ExpenseSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);
  const [drawer, setDrawer] = useState<DrawerState>({ mode: "closed" });
  const [pendingDelete, setPendingDelete] = useState<Expense | null>(null);

  const readOnlyReason = isOwner ? null : "You have read-only access to this workspace.";

  const loadData = useCallback(
    async (cursor: string | null = null, append = false) => {
      setLoading(true);
      setError(null);
      try {
        const [page, sum] = await Promise.all([
          api.listExpenses({
            q: query.trim() || undefined,
            category: category || undefined,
            isDeductible: deductibleFilter,
            from: dateFrom || undefined,
            to: dateTo || undefined,
            cursor,
            limit: 25,
          }),
          api.getExpenseSummary(),
        ]);
        setItems((curr) => (append ? [...curr, ...page.items] : page.items));
        setNextCursor(page.next_cursor);
        setSummary(sum);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : "Could not load expenses.");
      } finally {
        setLoading(false);
      }
    },
    [query, category, deductibleFilter, dateFrom, dateTo],
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadData(null, false);
    }, 200);
    return () => clearTimeout(timer);
  }, [loadData]);

  async function refreshSummary() {
    try {
      setSummary(await api.getExpenseSummary());
    } catch {
      // Non-blocking
    }
  }

  async function confirmDelete() {
    if (!pendingDelete) return;
    const target = pendingDelete;
    setPendingDelete(null);
    setRowError(null);
    try {
      await api.deleteExpense(target.id);
      setItems((curr) => curr.filter((exp) => exp.id !== target.id));
      void refreshSummary();
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Could not delete expense.");
    }
  }

  return (
    <section>
      <header className="page-header">
        <div>
          <h1>Expenses</h1>
          <p className="muted">
            Log business expenses, track VAT paid, and flag deductible items for {session?.workspace.business_name}.
          </p>
        </div>
        <button
          type="button"
          className="button button--primary"
          onClick={() => setDrawer({ mode: "create" })}
          disabled={!isOwner}
          title={readOnlyReason ?? undefined}
          data-testid="new-expense"
        >
          + Log expense
        </button>
      </header>

      {summary && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <span className="kpi-card__label">Total expenses ({summary.base_currency})</span>
            <strong className="kpi-card__value">
              {summary.total_base_amount} {summary.base_currency}
            </strong>
            <span className="kpi-card__sub">{summary.total_count} recorded entries</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-card__label">Tax-deductible ({summary.base_currency})</span>
            <strong className="kpi-card__value" style={{ color: "var(--success)" }}>
              {summary.deductible_base_amount} {summary.base_currency}
            </strong>
            <span className="kpi-card__sub">{summary.deductible_count} deductible entries</span>
          </div>
          <div className="kpi-card">
            <span className="kpi-card__label">Input VAT / Tax ({summary.base_currency})</span>
            <strong className="kpi-card__value">
              {summary.total_base_tax} {summary.base_currency}
            </strong>
            <span className="kpi-card__sub">Included in expense totals</span>
          </div>
        </div>
      )}

      <div className="toolbar">
        <label className="search">
          <span className="visually-hidden">Search expenses</span>
          <input
            type="search"
            placeholder="Search vendor or notes…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            data-testid="expense-search"
          />
        </label>
        <select
          className="filter-select"
          aria-label="Filter by category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
        >
          <option value="">All categories</option>
          {EXPENSE_CATEGORIES.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>
        <select
          className="filter-select"
          aria-label="Filter by deductibility"
          value={deductibleFilter}
          onChange={(e) => setDeductibleFilter(e.target.value as "" | "true" | "false")}
        >
          <option value="">All expenses</option>
          <option value="true">Deductible only</option>
          <option value="false">Non-deductible</option>
        </select>
        <input
          type="date"
          className="filter-date"
          aria-label="From date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
        />
        <input
          type="date"
          className="filter-date"
          aria-label="To date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
        />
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
              <th scope="col">Vendor</th>
              <th scope="col">Category</th>
              <th scope="col">Date</th>
              <th scope="col">Deductible</th>
              <th scope="col" className="num">Amount</th>
              <th scope="col">
                <span className="visually-hidden">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((exp) => (
              <tr key={exp.id} data-testid="expense-row">
                <td>
                  <button
                    type="button"
                    className="link link--strong"
                    onClick={() => setDrawer({ mode: "edit", expense: exp })}
                  >
                    {exp.vendor}
                  </button>
                  {exp.notes && <div className="cell-sub">{exp.notes}</div>}
                </td>
                <td>
                  <span className="badge">{exp.category}</span>
                </td>
                <td>{formatDate(exp.expense_date)}</td>
                <td>
                  <span className={exp.is_deductible ? "badge badge--owner" : "badge badge--muted"}>
                    {exp.is_deductible ? "Deductible" : "Non-deductible"}
                  </span>
                </td>
                <td className="num">
                  <strong>
                    {exp.amount} {exp.currency}
                  </strong>
                  {exp.tax_amount !== "0.00" && (
                    <div className="cell-sub" style={{ justifyContent: "flex-end" }}>
                      Tax {exp.tax_amount} {exp.currency}
                    </div>
                  )}
                </td>
                <td className="cell-actions">
                  <button
                    type="button"
                    className="button button--small"
                    onClick={() => setDrawer({ mode: "edit", expense: exp })}
                    disabled={!isOwner}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="button button--small button--danger"
                    onClick={() => setPendingDelete(exp)}
                    disabled={!isOwner}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {!loading && items.length === 0 && !error && (
              <tr>
                <td colSpan={6} className="empty">
                  {query || category || deductibleFilter || dateFrom || dateTo
                    ? "No expenses match the current filters."
                    : "No expenses logged yet."}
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

      {drawer.mode !== "closed" && (
        <ExpenseDrawer
          expense={drawer.mode === "edit" ? drawer.expense : null}
          workspaceCurrency={session?.workspace.base_currency ?? "EUR"}
          readOnlyReason={readOnlyReason}
          onClose={() => setDrawer({ mode: "closed" })}
          onSaved={(saved, created) => {
            setDrawer({ mode: "closed" });
            if (created) {
              void loadData(null, false);
            } else {
              setItems((curr) => curr.map((item) => (item.id === saved.id ? saved : item)));
              void refreshSummary();
            }
          }}
        />
      )}

      {pendingDelete && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="delete-exp-title">
          <div className="modal">
            <h2 id="delete-exp-title">Delete expense from {pendingDelete.vendor}?</h2>
            <p className="muted">
              This removes the {pendingDelete.amount} {pendingDelete.currency} expense permanently.
            </p>
            <div className="modal__actions">
              <button type="button" className="button" onClick={() => setPendingDelete(null)}>
                Cancel
              </button>
              <button type="button" className="button button--danger" onClick={() => void confirmDelete()}>
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

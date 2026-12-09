import { useState } from "react";
import { useAuth } from "../hooks/useAuth";
import { useClients } from "../hooks/useClients";
import { blankToNull, formatDate } from "../hooks/useFormErrors";
import { api, ApiError } from "../services/api";
import type { Client } from "../services/types";
import { ClientDrawer } from "../components/molecules/ClientDrawer";

type DrawerState = { mode: "closed" } | { mode: "create" } | { mode: "edit"; client: Client };

export function ClientsPage() {
  const { session, isOwner } = useAuth();
  const [query, setQuery] = useState("");
  const [showDeleted, setShowDeleted] = useState(false);
  const [drawer, setDrawer] = useState<DrawerState>({ mode: "closed" });
  const [rowError, setRowError] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<Client | null>(null);

  const { items, nextCursor, loading, error, loadMore, patchLocal, reload } = useClients(query, showDeleted);
  const readOnlyReason = isOwner ? null : "You have read-only access to this workspace.";

  async function confirmDelete() {
    if (!pendingDelete) return;
    const target = pendingDelete;
    setPendingDelete(null);
    setRowError(null);
    try {
      await api.deleteClient(target.id);
      // Remove the row unless the owner is explicitly browsing archived clients: the API hides
      // soft-deleted rows by default, so showing it here would contradict the server.
      if (showDeleted) {
        patchLocal(target.id, (client) => ({ ...client, is_deleted: true, status: "archived" }));
      } else {
        patchLocal(target.id, () => null);
      }
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Could not delete this client.");
    }
  }

  return (
    <section>
      <header className="page-header">
        <div>
          <h1>Clients</h1>
          <p className="muted">
            Billing contacts for {session?.workspace.business_name}. Reporting currency:{" "}
            <strong>{session?.workspace.base_currency}</strong>.
          </p>
        </div>
        <button
          type="button"
          className="button button--primary"
          onClick={() => setDrawer({ mode: "create" })}
          disabled={!isOwner}
          title={readOnlyReason ?? undefined}
          data-testid="new-client"
        >
          + New client
        </button>
      </header>

      <div className="toolbar">
        <label className="search">
          <span className="visually-hidden">Search clients</span>
          <input
            type="search"
            placeholder="Search name, email or tax ID…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            data-testid="client-search"
          />
        </label>
        {isOwner && (
          <label className="checkbox">
            <input
              type="checkbox"
              checked={showDeleted}
              onChange={(event) => setShowDeleted(event.target.checked)}
            />
            Include deleted
          </label>
        )}
        <span className="muted toolbar__count" data-testid="client-count">
          {loading && items.length === 0 ? "Loading…" : `${items.length} shown`}
        </span>
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}{" "}
          <button type="button" className="link" onClick={() => void reload()}>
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
              <th scope="col">Client</th>
              <th scope="col">Billing contact</th>
              <th scope="col">Currency</th>
              <th scope="col">Terms</th>
              <th scope="col">Added</th>
              <th scope="col">
                <span className="visually-hidden">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((client) => (
              <tr key={client.id} data-testid="client-row" className={client.is_deleted ? "is-deleted" : ""}>
                <td>
                  <button
                    type="button"
                    className="link link--strong"
                    onClick={() => setDrawer({ mode: "edit", client })}
                    data-testid="client-edit"
                  >
                    {client.name}
                  </button>
                  <div className="cell-sub">
                    {client.tax_id ?? "No tax ID"}
                    {client.is_deleted && <span className="badge badge--muted">Deleted</span>}
                  </div>
                </td>
                <td>
                  <div>{client.email ?? "—"}</div>
                  <div className="cell-sub">{[client.city, client.country_code].filter(Boolean).join(", ") || "—"}</div>
                </td>
                <td>
                  <span className="badge">{client.effective_currency}</span>
                  {client.default_currency === null && <div className="cell-sub">inherited</div>}
                </td>
                <td>Net {client.payment_terms_days} days</td>
                <td>{formatDate(client.created_at)}</td>
                <td className="cell-actions">
                  <button
                    type="button"
                    className="button button--small"
                    onClick={() => setDrawer({ mode: "edit", client })}
                    disabled={!isOwner || client.is_deleted}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="button button--small button--danger"
                    onClick={() => setPendingDelete(client)}
                    disabled={!isOwner || client.is_deleted}
                    data-testid="client-delete"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {!loading && items.length === 0 && !error && (
              <tr>
                <td colSpan={6} className="empty">
                  {query ? (
                    <>No clients match “{query}”.</>
                  ) : (
                    <>
                      No clients yet.{" "}
                      {isOwner ? "Add your first one to start invoicing." : "The owner has not added any."}
                    </>
                  )}
                </td>
              </tr>
            )}
          </tbody>
        </table>
        {nextCursor && (
          <div className="table-card__footer">
            <button type="button" className="button" onClick={loadMore} disabled={loading}>
              {loading ? "Loading…" : "Load more"}
            </button>
          </div>
        )}
      </div>

      {drawer.mode !== "closed" && (
        <ClientDrawer
          client={drawer.mode === "edit" ? drawer.client : null}
          workspaceCurrency={session?.workspace.base_currency ?? "EUR"}
          readOnlyReason={
            readOnlyReason ??
            (drawer.mode === "edit" && drawer.client.is_deleted ? "Deleted clients are read-only." : null)
          }
          onClose={() => setDrawer({ mode: "closed" })}
          onSaved={(saved, created) => {
            setDrawer({ mode: "closed" });
            if (created) {
              void reload();
            } else {
              patchLocal(saved.id, () => saved);
            }
          }}
        />
      )}

      {pendingDelete && (
        <div className="modal-backdrop" role="presentation">
          <div className="modal" role="dialog" aria-modal="true" aria-labelledby="delete-title">
            <h2 id="delete-title">Delete {pendingDelete.name}?</h2>
            <p className="muted">
              The client is archived, not erased: history stays intact and it disappears from this list.
            </p>
            <div className="modal__actions">
              <button type="button" className="button" onClick={() => setPendingDelete(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="button button--danger"
                onClick={() => void confirmDelete()}
                data-testid="confirm-delete"
              >
                Delete client
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}

// Re-exported for tests that want the same blank handling as the drawer.
export const _internals = { blankToNull };

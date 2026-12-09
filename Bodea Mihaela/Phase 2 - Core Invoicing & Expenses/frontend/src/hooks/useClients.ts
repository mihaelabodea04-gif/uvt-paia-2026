import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../services/api";
import type { Client } from "../services/types";

interface State {
  items: Client[];
  nextCursor: string | null;
  loading: boolean;
  error: string | null;
}

/**
 * Replaces one row. Returning `null` from the updater removes it — that is how a soft-deleted client
 * disappears from the list (the API hides archived rows by default).
 */
export function applyClientPatch(
  items: Client[],
  id: string,
  updater: (client: Client) => Client | null,
): Client[] {
  return items.flatMap((client) => {
    if (client.id !== id) return [client];
    const next = updater(client);
    return next ? [next] : [];
  });
}

/**
 * Search is debounced and every new search restarts pagination. Cursors are opaque; we keep the stack
 * of cursors rather than page numbers because the API is keyset-paginated.
 */
export function useClients(query: string, includeDeleted: boolean) {
  const [state, setState] = useState<State>({
    items: [],
    nextCursor: null,
    loading: true,
    error: null,
  });

  const load = useCallback(
    async (search: string, cursor: string | null, append: boolean) => {
      setState((current) => ({ ...current, loading: true, error: null }));
      try {
        const page = await api.listClients({
          q: search.trim() || undefined,
          cursor,
          limit: 25,
          includeDeleted,
        });
        setState((current) => ({
          items: append ? [...current.items, ...page.items] : page.items,
          nextCursor: page.next_cursor,
          loading: false,
          error: null,
        }));
      } catch (error) {
        setState((current) => ({
          ...current,
          loading: false,
          error: error instanceof ApiError ? error.message : "Could not load clients.",
        }));
      }
    },
    [includeDeleted],
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      void load(query, null, false);
    }, 250);
    return () => clearTimeout(timer);
  }, [query, load]);

  const loadMore = useCallback(() => {
    if (!state.nextCursor || state.loading) return;
    void load(query, state.nextCursor, true);
  }, [load, query, state.nextCursor, state.loading]);

  /** Replaces a row in place after an edit/delete without refetching the whole page. */
  const patchLocal = useCallback((id: string, updater: (client: Client) => Client | null) => {
    setState((current) => ({ ...current, items: applyClientPatch(current.items, id, updater) }));
  }, []);

  return { ...state, loadMore, patchLocal, reload: () => load(query, null, false) };
}

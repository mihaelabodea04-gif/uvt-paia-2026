import { describe, expect, it } from "vitest";
import { applyClientPatch } from "./useClients";
import type { Client } from "../services/types";

/** Delete must remove the row when archived clients are hidden; keep it flagged when they are shown. */

function makeClient(overrides: Partial<Client> = {}): Client {
  return {
    id: "c1",
    name: "Acme",
    email: null,
    tax_id: null,
    contact_name: null,
    phone: null,
    address_line1: null,
    address_line2: null,
    city: null,
    postal_code: null,
    country_code: null,
    default_currency: null,
    effective_currency: "EUR",
    payment_terms_days: 15,
    notes: null,
    status: "active",
    is_deleted: false,
    created_at: "2026-12-02T00:00:00+00:00",
    updated_at: "2026-12-02T00:00:00+00:00",
    ...overrides,
  };
}

describe("applyClientPatch", () => {
  it("drops the row when the updater returns null (delete with archived rows hidden)", () => {
    const items = [makeClient({ id: "a" }), makeClient({ id: "b" })];
    expect(applyClientPatch(items, "a", () => null).map((client) => client.id)).toEqual(["b"]);
  });

  it("keeps and flags the row when include_deleted is on", () => {
    const items = [makeClient({ id: "a" })];
    const next = applyClientPatch(items, "a", (client) => ({
      ...client,
      is_deleted: true,
      status: "archived",
    }));
    expect(next).toHaveLength(1);
    expect(next[0]!.is_deleted).toBe(true);
    expect(next[0]!.status).toBe("archived");
  });

  it("replaces an edited row in place and leaves the others alone", () => {
    const items = [makeClient({ id: "a" }), makeClient({ id: "b", name: "Other" })];
    const next = applyClientPatch(items, "a", (client) => ({ ...client, name: "Renamed" }));
    expect(next.map((client) => client.name)).toEqual(["Renamed", "Other"]);
  });
});

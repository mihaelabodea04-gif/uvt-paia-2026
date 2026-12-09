import { describe, expect, it } from "vitest";
import { _buildPatch } from "../pages/WorkspaceSettingsPage";
import type { Workspace } from "../services/types";

const workspace: Workspace = {
  id: "ws-1",
  business_name: "Bodea Studio",
  legal_name: "Bodea Studio SRL",
  tax_id: "RO1234",
  address_line1: null,
  address_line2: null,
  city: "Cluj-Napoca",
  postal_code: null,
  country_code: "RO",
  base_currency: "EUR",
  fiscal_year_start_month: 1,
  fiscal_year_start_day: 1,
  iban: null,
  bank_name: null,
  logo_url: null,
  role: "owner",
};

function formFrom(overrides: Partial<Record<string, string>> = {}) {
  return {
    business_name: workspace.business_name,
    legal_name: workspace.legal_name ?? "",
    tax_id: workspace.tax_id ?? "",
    address_line1: "",
    address_line2: "",
    city: workspace.city ?? "",
    postal_code: "",
    country_code: workspace.country_code ?? "",
    base_currency: workspace.base_currency,
    fiscal_year_start_month: String(workspace.fiscal_year_start_month),
    fiscal_year_start_day: String(workspace.fiscal_year_start_day),
    iban: "",
    bank_name: "",
    logo_url: "",
    ...overrides,
  };
}

describe("buildPatch", () => {
  it("sends nothing when the form was not touched", () => {
    expect(_buildPatch(formFrom(), workspace)).toEqual({});
  });

  it("sends only the fields that changed", () => {
    const patch = _buildPatch(formFrom({ city: "Iași" }), workspace);
    expect(patch).toEqual({ city: "Iași" });
  });

  it("sends null to clear a field that used to have a value", () => {
    const patch = _buildPatch(formFrom({ legal_name: "" }), workspace);
    expect(patch).toEqual({ legal_name: null });
  });

  it("does not send null for a field that is already empty", () => {
    const patch = _buildPatch(formFrom(), workspace);
    expect("iban" in patch).toBe(false);
  });

  it("coerces the fiscal year selects to numbers", () => {
    const patch = _buildPatch(
      formFrom({ fiscal_year_start_month: "7", fiscal_year_start_day: "15" }),
      workspace,
    );
    expect(patch).toEqual({ fiscal_year_start_month: 7, fiscal_year_start_day: 15 });
  });

  it("trims the business name before comparing", () => {
    expect(_buildPatch(formFrom({ business_name: "  Bodea Studio  " }), workspace)).toEqual({});
  });
});

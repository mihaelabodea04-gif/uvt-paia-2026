import { describe, expect, it } from "vitest";
import { addDaysIso, computeInvoicePreview } from "./invoiceCalc";

describe("computeInvoicePreview", () => {
  it("computes subtotal, tax and total without discount", () => {
    const result = computeInvoicePreview(
      [
        { description: "API work", quantity: "10", unit_price: "80", tax_rate: "19" },
        { description: "Support", quantity: "2", unit_price: "50", tax_rate: "0" },
      ],
      "none",
      "0",
    );
    expect(result).toEqual({
      subtotal: 900,
      discountTotal: 0,
      taxTotal: 152,
      total: 1052,
    });
  });

  it("applies percentage discount and scales tax proportionally", () => {
    const result = computeInvoicePreview(
      [{ description: "Design", quantity: "10", unit_price: "100", tax_rate: "19" }],
      "percent",
      "10",
    );
    expect(result).toEqual({
      subtotal: 1000,
      discountTotal: 100,
      taxTotal: 171,
      total: 1071,
    });
  });

  it("caps fixed discount at subtotal", () => {
    const result = computeInvoicePreview(
      [{ description: "Audit", quantity: "1", unit_price: "100", tax_rate: "20" }],
      "fixed",
      "250",
    );
    expect(result).toEqual({
      subtotal: 100,
      discountTotal: 100,
      taxTotal: 0,
      total: 0,
    });
  });
});

describe("addDaysIso", () => {
  it("adds payment terms days across month boundary", () => {
    expect(addDaysIso("2026-12-20", 15)).toBe("2027-01-04");
  });
});

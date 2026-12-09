import type { DiscountType, InvoiceItemInput } from "../services/types";

export interface InvoicePreviewTotals {
  subtotal: number;
  discountTotal: number;
  taxTotal: number;
  total: number;
}

function round2(n: number): number {
  return Math.round((n + Number.EPSILON) * 100) / 100;
}

export function computeInvoicePreview(
  items: InvoiceItemInput[],
  discountType: DiscountType,
  discountValueStr: string,
): InvoicePreviewTotals {
  let subtotal = 0;
  const lineTaxes: number[] = [];

  for (const item of items) {
    const qty = Number(item.quantity) || 0;
    const price = Number(item.unit_price) || 0;
    const rate = Number(item.tax_rate) || 0;
    const lineSub = round2(Math.max(0, qty) * Math.max(0, price));
    const lineTax = round2((lineSub * Math.max(0, Math.min(100, rate))) / 100);
    subtotal = round2(subtotal + lineSub);
    lineTaxes.push(lineTax);
  }

  const rawDiscount = Math.max(0, Number(discountValueStr) || 0);
  let discountTotal = 0;
  if (discountType === "percent") {
    discountTotal = round2((subtotal * Math.min(100, rawDiscount)) / 100);
  } else if (discountType === "fixed") {
    discountTotal = round2(Math.min(rawDiscount, subtotal));
  }

  let taxTotal = 0;
  if (discountTotal > 0 && subtotal > 0) {
    const ratio = (subtotal - discountTotal) / subtotal;
    taxTotal = round2(lineTaxes.reduce((acc, t) => acc + round2(t * ratio), 0));
  } else {
    taxTotal = round2(lineTaxes.reduce((acc, t) => acc + t, 0));
  }

  const total = round2(subtotal - discountTotal + taxTotal);
  return { subtotal, discountTotal, taxTotal, total };
}

export function addDaysIso(isoDate: string, days: number): string {
  const base = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(base.getTime())) return isoDate;
  base.setUTCDate(base.getUTCDate() + days);
  return base.toISOString().slice(0, 10);
}

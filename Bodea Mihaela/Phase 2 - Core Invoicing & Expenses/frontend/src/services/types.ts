/** Mirrors backend/app/schemas — keep in sync with docs/api-spec.md. */

export type Role = "owner" | "accountant";

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface AuthWorkspace {
  id: string;
  business_name: string;
  base_currency: string;
  fiscal_year_start_month: number;
  fiscal_year_start_day: number;
}

export interface Workspace extends AuthWorkspace {
  legal_name: string | null;
  tax_id: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  postal_code: string | null;
  country_code: string | null;
  iban: string | null;
  bank_name: string | null;
  logo_url: string | null;
  role: Role;
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
  workspace: AuthWorkspace;
  role: Role;
}

export interface MeResponse {
  user: User;
  workspace: AuthWorkspace;
  role: Role;
}

export type ClientStatus = "active" | "archived";

export interface Client {
  id: string;
  name: string;
  email: string | null;
  tax_id: string | null;
  contact_name: string | null;
  phone: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  postal_code: string | null;
  country_code: string | null;
  default_currency: string | null;
  effective_currency: string;
  payment_terms_days: number;
  notes: string | null;
  status: ClientStatus;
  is_deleted: boolean;
  created_at: string;
  updated_at: string;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

export interface ClientInput {
  name: string;
  email?: string | null;
  tax_id?: string | null;
  contact_name?: string | null;
  phone?: string | null;
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  postal_code?: string | null;
  country_code?: string | null;
  default_currency?: string | null;
  payment_terms_days?: number;
  notes?: string | null;
}

export interface WorkspacePatch {
  business_name?: string;
  legal_name?: string | null;
  tax_id?: string | null;
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  postal_code?: string | null;
  country_code?: string | null;
  base_currency?: string;
  fiscal_year_start_month?: number;
  fiscal_year_start_day?: number;
  iban?: string | null;
  bank_name?: string | null;
  logo_url?: string | null;
}

export interface ApiErrorDetail {
  field: string;
  message: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: ApiErrorDetail[];
    request_id?: string;
  };
}

// ------------------------------------------------------------------ invoices

export type InvoiceStatus = "draft" | "sent" | "paid" | "overdue" | "cancelled";
export type DiscountType = "none" | "percent" | "fixed";

export interface InvoiceItemInput {
  description: string;
  quantity: string;
  unit_price: string;
  tax_rate: string;
}

export interface InvoiceItem {
  id: string;
  position: number;
  description: string;
  quantity: string;
  unit_price: string;
  tax_rate: string;
  line_subtotal: string;
  line_tax: string;
  line_total: string;
}

export interface Invoice {
  id: string;
  client_id: string;
  client_name: string;
  invoice_number: string;
  status: InvoiceStatus;
  is_overdue: boolean;
  issue_date: string;
  due_date: string;
  currency: string;
  exchange_rate: string | null;
  subtotal: string;
  discount_type: DiscountType;
  discount_value: string;
  discount_total: string;
  tax_total: string;
  total: string;
  base_currency_total: string | null;
  notes: string | null;
  sent_at: string | null;
  paid_at: string | null;
  cancelled_at: string | null;
  pdf_url: string;
  created_at: string;
  updated_at: string;
  items: InvoiceItem[];
}

export interface InvoiceCreateInput {
  client_id: string;
  issue_date?: string;
  due_date?: string;
  currency?: string;
  discount_type: DiscountType;
  discount_value: string;
  notes?: string | null;
  items: InvoiceItemInput[];
}

export interface InvoicePatchInput {
  client_id?: string;
  issue_date?: string;
  due_date?: string;
  currency?: string;
  discount_type?: DiscountType;
  discount_value?: string;
  notes?: string | null;
  items?: InvoiceItemInput[];
}

export interface InvoiceSummary {
  total_count: number;
  draft_count: number;
  sent_count: number;
  paid_count: number;
  overdue_count: number;
  cancelled_count: number;
  base_currency: string;
  paid_base_total: string;
  outstanding_base_total: string;
  overdue_base_total: string;
}

// ------------------------------------------------------------------ expenses

export const EXPENSE_CATEGORIES = [
  "Software",
  "Hardware & Equipment",
  "Travel",
  "Office & Supplies",
  "Marketing",
  "Professional Services",
  "Utilities & Telecom",
  "Meals & Entertainment",
  "Other",
] as const;

export interface Expense {
  id: string;
  vendor: string;
  category: string;
  expense_date: string;
  currency: string;
  exchange_rate: string | null;
  amount: string;
  tax_amount: string;
  base_currency_amount: string | null;
  is_deductible: boolean;
  notes: string | null;
  receipt_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExpenseInput {
  vendor: string;
  category: string;
  expense_date: string;
  currency?: string;
  amount: string;
  tax_amount: string;
  is_deductible: boolean;
  notes?: string | null;
}

export interface ExpenseSummary {
  total_count: number;
  deductible_count: number;
  base_currency: string;
  total_base_amount: string;
  deductible_base_amount: string;
  total_base_tax: string;
}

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

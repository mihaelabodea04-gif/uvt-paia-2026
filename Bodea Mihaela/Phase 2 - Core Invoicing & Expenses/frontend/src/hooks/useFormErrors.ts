import { useCallback, useState } from "react";
import { ApiError } from "../services/api";

type FieldErrors = Record<string, string>;

/**
 * Turns an ApiError into per-field messages the forms can render inline, and keeps one general
 * message for errors that are not tied to a field (409 email_taken, 429 too_many_attempts, network).
 */
export function useFormErrors() {
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [message, setMessage] = useState<string | null>(null);

  const clear = useCallback(() => {
    setFieldErrors({});
    setMessage(null);
  }, []);

  const handle = useCallback((error: unknown) => {
    if (error instanceof ApiError) {
      const fields = error.fieldErrors();
      setFieldErrors(fields);
      setMessage(Object.keys(fields).length > 0 ? "Please fix the highlighted fields." : error.message);
      return;
    }
    setFieldErrors({});
    setMessage(error instanceof Error ? error.message : "Something went wrong.");
  }, []);

  return { fieldErrors, message, handle, clear };
}

export const EU_COUNTRIES: ReadonlyArray<{ code: string; name: string }> = [
  { code: "RO", name: "Romania" },
  { code: "DE", name: "Germany" },
  { code: "FR", name: "France" },
  { code: "ES", name: "Spain" },
  { code: "IT", name: "Italy" },
  { code: "NL", name: "Netherlands" },
  { code: "PL", name: "Poland" },
  { code: "HU", name: "Hungary" },
  { code: "GB", name: "United Kingdom" },
  { code: "US", name: "United States" },
  { code: "CA", name: "Canada" },
];

export const COMMON_CURRENCIES = ["EUR", "USD", "GBP", "RON", "CHF", "SEK", "NOK", "PLN", "HUF"] as const;

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/** Empty strings from inputs mean "not provided" to the API; send null instead of "". */
export function blankToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

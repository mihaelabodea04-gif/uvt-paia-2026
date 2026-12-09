import type {
  ApiErrorBody,
  ApiErrorDetail,
  AuthResponse,
  Client,
  ClientInput,
  MeResponse,
  Page,
  Workspace,
  WorkspacePatch,
} from "./types";

/** Reads a non-HttpOnly marker cookie set by the API alongside the refresh cookie. */
function hasSessionHint(): boolean {
  if (typeof document === "undefined") return false;
  return document.cookie
    .split(";")
    .some((part) => part.trim().startsWith("has_session="));
}

/**
 * The single point of contact with the backend.
 *
 * Token strategy: the access token lives in memory only (never localStorage), the refresh token is an
 * HttpOnly cookie owned by the server. On a 401 we try exactly one silent refresh and replay the
 * request — concurrent 401s share that single refresh so a token rotation is never replayed.
 */

const BASE = "/api";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ApiErrorDetail[];
  readonly requestId: string | undefined;

  constructor(status: number, code: string, message: string, details: ApiErrorDetail[] = [], requestId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }

  /** Field-level messages keyed by the trailing part of the path ("default_currency" ← "body.default_currency"). */
  fieldErrors(): Record<string, string> {
    const map: Record<string, string> = {};
    for (const detail of this.details) {
      const field = detail.field.split(".").pop() ?? detail.field;
      if (!(field in map)) map[field] = detail.message;
    }
    return map;
  }
}

type Listener = () => void;

class ApiClient {
  private accessToken: string | null = null;
  private refreshInFlight: Promise<boolean> | null = null;
  private readonly unauthorizedListeners = new Set<Listener>();

  setAccessToken(token: string | null) {
    this.accessToken = token;
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

  onUnauthorized(listener: Listener): () => void {
    this.unauthorizedListeners.add(listener);
    return () => this.unauthorizedListeners.delete(listener);
  }

  private notifyUnauthorized() {
    for (const listener of this.unauthorizedListeners) listener();
  }

  /** True when the browser holds a session marker cookie (see hasSessionHint). */
  mayHaveSession(): boolean {
    return hasSessionHint();
  }

  /** Exchanges the HttpOnly refresh cookie for a new access token. Single-flight. */
  async refresh(): Promise<boolean> {
    if (this.refreshInFlight) return this.refreshInFlight;
    this.refreshInFlight = (async () => {
      try {
        const response = await fetch(`${BASE}/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        });
        if (!response.ok) return false;
        const body = (await response.json()) as { access_token: string };
        this.accessToken = body.access_token;
        return true;
      } catch {
        return false;
      } finally {
        // Released on the next tick so simultaneous callers await the same promise.
        queueMicrotask(() => {
          this.refreshInFlight = null;
        });
      }
    })();
    return this.refreshInFlight;
  }

  private async raw(
    method: string,
    path: string,
    body?: unknown,
    retryOnUnauthorized = true,
  ): Promise<Response> {
    const headers: Record<string, string> = {};
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (this.accessToken) headers.Authorization = `Bearer ${this.accessToken}`;

    const response = await fetch(`${BASE}${path}`, {
      method,
      credentials: "include",
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });

    if (response.status === 401 && retryOnUnauthorized && !path.startsWith("/auth/")) {
      const refreshed = await this.refresh();
      if (refreshed) return this.raw(method, path, body, false);
      this.notifyUnauthorized();
    }
    return response;
  }

  private async parse<T>(response: Response): Promise<T> {
    if (response.status === 204) return undefined as T;
    const text = await response.text();
    const payload = text ? JSON.parse(text) : null;
    if (!response.ok) {
      const body = payload as ApiErrorBody | null;
      const error = body?.error;
      throw new ApiError(
        response.status,
        error?.code ?? "unknown_error",
        error?.message ?? `Request failed with status ${response.status}`,
        error?.details ?? [],
        error?.request_id,
      );
    }
    return payload as T;
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    return this.parse<T>(await this.raw(method, path, body));
  }

  // ---------------------------------------------------------------- auth

  async register(payload: {
    email: string;
    password: string;
    full_name: string;
    business_name: string;
    base_currency: string;
  }): Promise<AuthResponse> {
    const result = await this.request<AuthResponse>("POST", "/auth/register", payload);
    this.accessToken = result.access_token;
    return result;
  }

  async login(email: string, password: string): Promise<AuthResponse> {
    const result = await this.request<AuthResponse>("POST", "/auth/login", { email, password });
    this.accessToken = result.access_token;
    return result;
  }

  async logout(): Promise<void> {
    try {
      await this.request<void>("POST", "/auth/logout", {});
    } finally {
      this.accessToken = null;
    }
  }

  async me(): Promise<MeResponse> {
    return this.request<MeResponse>("GET", "/auth/me");
  }

  async requestPasswordReset(email: string): Promise<{ status: string; reset_token?: string | null }> {
    return this.request("POST", "/auth/password/forgot", { email });
  }

  // ----------------------------------------------------------- workspace

  async getWorkspace(): Promise<Workspace> {
    return this.request<Workspace>("GET", "/workspace");
  }

  async updateWorkspace(patch: WorkspacePatch): Promise<Workspace> {
    return this.request<Workspace>("PATCH", "/workspace", patch);
  }

  // ------------------------------------------------------------- clients

  async listClients(params: {
    q?: string;
    cursor?: string | null;
    limit?: number;
    includeDeleted?: boolean;
  } = {}): Promise<Page<Client>> {
    const search = new URLSearchParams();
    if (params.q) search.set("q", params.q);
    if (params.cursor) search.set("cursor", params.cursor);
    if (params.limit) search.set("limit", String(params.limit));
    if (params.includeDeleted) search.set("include_deleted", "true");
    const suffix = search.toString() ? `?${search.toString()}` : "";
    return this.request<Page<Client>>("GET", `/clients${suffix}`);
  }

  async getClient(id: string): Promise<Client> {
    return this.request<Client>("GET", `/clients/${id}`);
  }

  async createClient(input: ClientInput): Promise<Client> {
    return this.request<Client>("POST", "/clients", input);
  }

  async updateClient(id: string, patch: Partial<ClientInput>): Promise<Client> {
    return this.request<Client>("PATCH", `/clients/${id}`, patch);
  }

  async deleteClient(id: string): Promise<void> {
    await this.request<void>("DELETE", `/clients/${id}`);
  }
}

export const api = new ApiClient();

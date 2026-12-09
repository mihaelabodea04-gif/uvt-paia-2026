import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";

/**
 * The refresh/retry logic is the riskiest frontend code: a bug here either logs users out at random
 * or replays a rotated refresh token (which the API treats as theft and revokes the whole family).
 */

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  api.setAccessToken(null);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client auth handling", () => {
  it("sends the access token as a bearer header", async () => {
    api.setAccessToken("token-1");
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { items: [], next_cursor: null }));

    await api.listClients();

    const [, init] = fetchMock.mock.calls[0]!;
    expect((init?.headers as Record<string, string>).Authorization).toBe("Bearer token-1");
  });

  it("refreshes once and replays the request on 401", async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(401, { error: { code: "invalid_token", message: "expired" } }))
      .mockResolvedValueOnce(jsonResponse(200, { access_token: "token-2" }))
      .mockResolvedValueOnce(jsonResponse(200, { items: [], next_cursor: null }));

    const result = await api.listClients();

    expect(result.items).toEqual([]);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1]![0]).toBe("/api/auth/refresh");
  });

  it("shares one refresh between concurrent 401s", async () => {
    fetchMock.mockImplementation(async (input) => {
      const url = String(input);
      if (url === "/api/auth/refresh") {
        return jsonResponse(200, { access_token: "token-2" });
      }
      const call = fetchMock.mock.calls.filter(([u]) => String(u) !== "/api/auth/refresh").length;
      // Both original calls 401; the replays succeed.
      return call <= 2 && api.getAccessToken() !== "token-2"
        ? jsonResponse(401, { error: { code: "invalid_token", message: "expired" } })
        : jsonResponse(200, { items: [], next_cursor: null });
    });

    await Promise.all([api.listClients(), api.listClients()]);

    const refreshCalls = fetchMock.mock.calls.filter(([u]) => String(u) === "/api/auth/refresh");
    expect(refreshCalls).toHaveLength(1);
  });

  it("notifies listeners and surfaces the error when refresh fails", async () => {
    const onUnauthorized = vi.fn();
    const unsubscribe = api.onUnauthorized(onUnauthorized);

    fetchMock
      .mockResolvedValueOnce(jsonResponse(401, { error: { code: "invalid_token", message: "expired" } }))
      .mockResolvedValueOnce(jsonResponse(401, { error: { code: "invalid_refresh", message: "revoked" } }))
      .mockResolvedValueOnce(
        jsonResponse(422, {
          error: {
            code: "validation_error",
            message: "Invalid request.",
            details: [{ field: "body.default_currency", message: "must be a 3-letter ISO 4217 code" }],
          },
        }),
      );

    // The first request fails, refresh fails, then the caller retries by hand — which 422s.
    const first = await api.listClients().catch((caught: unknown) => caught);
    expect(first).toBeInstanceOf(ApiError);
    expect(onUnauthorized).toHaveBeenCalled();

    unsubscribe();
  });

  it("exposes field errors keyed by the trailing field name", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(422, {
        error: {
          code: "validation_error",
          message: "Invalid request.",
          details: [
            { field: "body.default_currency", message: "must be a 3-letter ISO 4217 code" },
            { field: "body.email", message: "value is not a valid email address" },
          ],
        },
      }),
    );

    const error = (await api.createClient({ name: "Acme" }).catch((caught: unknown) => caught)) as ApiError;
    expect(error).toBeInstanceOf(ApiError);
    expect(error.fieldErrors()).toEqual({
      default_currency: "must be a 3-letter ISO 4217 code",
      email: "value is not a valid email address",
    });
  });

  it("treats 204 as an empty response (delete)", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(api.deleteClient("c1")).resolves.toBeUndefined();
  });
});

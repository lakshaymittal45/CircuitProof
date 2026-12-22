import { beforeEach, describe, expect, it, vi } from "vitest";

const { mockAuth } = vi.hoisted(() => ({
  mockAuth: {
    currentUser: null as null | { getIdToken: (forceRefresh?: boolean) => Promise<string> },
  },
}));

vi.mock("../lib/firebase", () => ({ auth: mockAuth }));

import { api } from "./api";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Firebase-authenticated API requests", () => {
  beforeEach(() => {
    mockAuth.currentUser = null;
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("sends a fresh Firebase ID token as a bearer token", async () => {
    const getIdToken = vi.fn().mockResolvedValue("firebase-id-token");
    mockAuth.currentUser = { getIdToken };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse([]));
    vi.stubGlobal("fetch", fetchMock);

    await api.listProjects();

    const headers = new Headers(fetchMock.mock.calls[0][1].headers);
    expect(headers.get("Authorization")).toBe("Bearer firebase-id-token");
    expect(getIdToken).toHaveBeenCalledOnce();
  });

  it("refreshes the ID token once after an unauthorized response", async () => {
    const getIdToken = vi.fn()
      .mockResolvedValueOnce("expired-id-token")
      .mockResolvedValueOnce("refreshed-id-token");
    mockAuth.currentUser = { getIdToken };
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "expired" }, 401))
      .mockResolvedValueOnce(jsonResponse([]));
    vi.stubGlobal("fetch", fetchMock);

    await api.listProjects();

    expect(getIdToken).toHaveBeenNthCalledWith(1);
    expect(getIdToken).toHaveBeenNthCalledWith(2, true);
    expect(new Headers(fetchMock.mock.calls[1][1].headers).get("Authorization"))
      .toBe("Bearer refreshed-id-token");
  });

  it("does not reuse a stale local-storage token when Firebase has no user", async () => {
    localStorage.setItem("circuitproof.access_token", "stale-token");
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse([]));
    vi.stubGlobal("fetch", fetchMock);

    await api.listProjects();

    const headers = new Headers(fetchMock.mock.calls[0][1].headers);
    expect(headers.has("Authorization")).toBe(false);
  });

  it("surfaces plain-text API errors without reading the response body twice", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response("Backend authentication failed", {
        status: 503,
        headers: { "Content-Type": "text/plain" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.listProjects()).rejects.toThrow("Backend authentication failed");
  });

  it("downloads reports with the Firebase bearer token", async () => {
    mockAuth.currentUser = { getIdToken: vi.fn().mockResolvedValue("firebase-id-token") };
    const fetchMock = vi.fn().mockResolvedValue(new Response("report bytes"));
    vi.stubGlobal("fetch", fetchMock);

    const report = await api.downloadReport("/api/reports/report-1/download");

    expect(await report.text()).toBe("report bytes");
    expect(new URL(fetchMock.mock.calls[0][0]).pathname)
      .toBe("/api/reports/report-1/download");
    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("Authorization"))
      .toBe("Bearer firebase-id-token");
  });

  it("rejects report download URLs on a different host", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.downloadReport("https://example.com/report.pdf"))
      .rejects.toThrow("not on the configured API host");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

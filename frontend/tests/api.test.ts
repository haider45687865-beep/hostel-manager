import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createRoom, getCurrentUser, getRooms, signIn, signOut } from "../src/services/api";

const fetchMock = vi.fn<typeof fetch>();

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("authentication API", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockReset();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("sends login with credentials so the browser can store the auth cookie", async () => {
    const user = {
      id: 8,
      username: "manager",
      email: null,
      nickname: null,
      avatar: null,
      is_active: true,
      roles: ["manager"],
    };
    fetchMock.mockResolvedValue(jsonResponse(user));

    await expect(signIn("manager", "secret")).resolves.toEqual(user);

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/auth\/login$/),
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        cache: "no-store",
        body: JSON.stringify({ username: "manager", password: "secret" }),
      }),
    );
  });

  it("surfaces API error details and status", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: "Not authenticated" }, 401));

    await expect(getCurrentUser()).rejects.toMatchObject({
        name: "ApiError",
        message: "Not authenticated",
        status: 401,
    });
  });

  describe("domain API", () => {
    beforeEach(() => {
      vi.stubGlobal("fetch", fetchMock);
      fetchMock.mockReset();
    });

    afterEach(() => {
      vi.unstubAllGlobals();
    });

    it("requests rooms filtered by occupancy status with credentials", async () => {
      fetchMock.mockResolvedValue(jsonResponse([]));

      await expect(getRooms("partially_occupied")).resolves.toEqual([]);

      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringMatching(/\/api\/v1\/rooms\?occupancy_status=partially_occupied$/),
        expect.objectContaining({ credentials: "include" }),
      );
    });

    it("creates a room with its bed labels using the credentialed API client", async () => {
      fetchMock.mockResolvedValue(jsonResponse({ id: 4 }));

      await createRoom(3, {
        room_number: "101",
        floor: "1",
        bed_labels: ["A", "B"],
      });

      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringMatching(/\/api\/v1\/branches\/3\/rooms$/),
        expect.objectContaining({
          method: "POST",
          credentials: "include",
          body: JSON.stringify({
            room_number: "101",
            floor: "1",
            bed_labels: ["A", "B"],
          }),
        }),
      );
    });
  });

  it("accepts the empty response from logout", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

    await expect(signOut()).resolves.toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/auth\/logout$/),
      expect.objectContaining({ method: "POST", credentials: "include" }),
    );
  });
});

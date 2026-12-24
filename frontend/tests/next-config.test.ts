import { afterEach, describe, expect, it, vi } from "vitest";

import nextConfig from "../next.config";

describe("API proxy rewrites", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("proxies /api/v1 to the local backend by default", async () => {
    const previousOrigin = process.env.BACKEND_ORIGIN;
    delete process.env.BACKEND_ORIGIN;
    try {
      const rewrites = await nextConfig.rewrites?.();

      expect(rewrites).toEqual([
        {
          source: "/api/v1/:path*",
          destination: "http://localhost:8000/api/v1/:path*",
        },
      ]);
    } finally {
      if (previousOrigin === undefined) {
        delete process.env.BACKEND_ORIGIN;
      } else {
        process.env.BACKEND_ORIGIN = previousOrigin;
      }
    }
  });

  it("proxies /api/v1 to BACKEND_ORIGIN without a trailing slash", async () => {
    vi.stubEnv("BACKEND_ORIGIN", "https://hostel-api.onrender.com/");
    const rewrites = await nextConfig.rewrites?.();

    expect(rewrites).toEqual([
      {
        source: "/api/v1/:path*",
        destination: "https://hostel-api.onrender.com/api/v1/:path*",
      },
    ]);
  });
});

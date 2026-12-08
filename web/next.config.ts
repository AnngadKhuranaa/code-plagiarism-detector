import type { NextConfig } from "next";

// The browser only ever talks to this origin; /api/* is proxied to FastAPI, so the
// HttpOnly session cookie stays same-origin (no CORS, no third-party cookie rules)
// and the SSE stream needs no extra headers.
const apiOrigin = process.env.API_ORIGIN ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiOrigin}/api/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

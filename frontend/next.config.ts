import type { NextConfig } from "next";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // The browser only talks to Next.js, which passes /api/* on to the backend.
  rewrites: async () => [
    { source: "/api/:path*", destination: `${BACKEND_URL}/:path*` },
  ],
  experimental: {
    // ZIPs of photos are large. Matches MAX_ZIP_BYTES in the backend.
    proxyClientMaxBodySize: "500mb",
    proxyTimeout: 300_000,
  },
  cacheComponents: true,
  partialPrefetching: true,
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

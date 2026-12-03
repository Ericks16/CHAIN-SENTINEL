import type { NextConfig } from "next";

// Server-side only: the browser calls /api/backend/*, Next forwards it to FastAPI.
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

// Without this, a Vercel build with a forgotten variable would silently proxy to localhost and every
// API call would fail in production. Fail the build loudly instead.
if (process.env.VERCEL && !process.env.BACKEND_URL) {
  throw new Error("BACKEND_URL is not set. Add your Render backend URL as a Vercel environment variable (see docs/DEPLOYMENT.md).");
}

const nextConfig: NextConfig = {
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
  async rewrites() {
    return [{ source: "/api/backend/:path*", destination: `${backendUrl}/:path*` }];
  },
  async headers() {
    // A strict Content-Security-Policy is deliberately not set yet: wallet extensions inject scripts and Next
    // uses inline ones, so it needs nonce-based tuning and testing with a real wallet.
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default nextConfig;

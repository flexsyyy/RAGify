import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: process.env.RAGIFY_STANDALONE === "1" ? "standalone" : undefined,
  devIndicators: false,
  experimental: {
    // A cold local embedding model and a chat model can exceed the default 30 seconds.
    proxyTimeout: 150_000,
  },
  async rewrites() {
    const backend = process.env.RAGIFY_BACKEND_URL ?? "http://127.0.0.1:8001";
    return [{ source: "/api/ragify/:path*", destination: backend + "/v2/:path*" }];
  },
};

export default nextConfig;

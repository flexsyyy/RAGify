import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false,
  async rewrites() {
    const backend = process.env.RAGIFY_BACKEND_URL ?? "http://127.0.0.1:8001";
    return [{ source: "/api/ragify/:path*", destination: backend + "/v2/:path*" }];
  },
};

export default nextConfig;

import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";

const nextConfig: NextConfig = {
  // In local dev the Python API runs on :8787 (uvicorn). On Vercel, /api/* is the Python function (vercel.json).
  async rewrites() {
    return isDev ? [{ source: "/api/:path*", destination: "http://127.0.0.1:8799/api/:path*" }] : [];
  },
};

export default nextConfig;

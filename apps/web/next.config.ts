import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep Next's development badge out of the sidebar account/avatar area.
  devIndicators: { position: "bottom-right" },
  // Keep development output separate so a production build cannot corrupt a live dev session.
  distDir: process.env.NODE_ENV === "development" ? ".next-dev" : ".next",
};

export default nextConfig;

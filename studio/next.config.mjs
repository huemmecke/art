import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const studioRoot = path.resolve(__dirname);
const repoRoot = path.resolve(studioRoot, "..");

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Avoid picking ~/package-lock.json or sibling lockfiles as workspace root.
  outputFileTracingRoot: studioRoot,
  // Local media/catalog live outside the web root; API routes read them.
  experimental: {
    // Keep server actions payload small; we use Route Handlers.
  },
  // Serve Space Grotesk from the website fonts folder.
  async rewrites() {
    return [
      {
        source: "/site-fonts/:path*",
        destination: "/api/site-fonts/:path*",
      },
    ];
  },
  // Help Next resolve repo-relative paths in server code.
  webpack: (config) => {
    config.resolve.alias = {
      ...config.resolve.alias,
      "@repo": repoRoot,
    };
    return config;
  },
};

export default nextConfig;

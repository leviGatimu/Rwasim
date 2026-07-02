import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // pin the workspace root: a stray lockfile in the user home directory was
  // making Next infer the wrong root, corrupting the dev chunk cache
  outputFileTracingRoot: process.cwd(),
};

export default nextConfig;

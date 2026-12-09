/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export", // a static site: no server to run, host anywhere
  trailingSlash: true,
  images: { unoptimized: true },
  poweredByHeader: false,
  reactStrictMode: true,
};
export default nextConfig;

import type { NextConfig } from "next";

// GitHub Pages 项目站点部署在 https://<user>.github.io/<repo>/ 下，
// 因此构建时通过 NEXT_PUBLIC_BASE_PATH 注入仓库名前缀（形如 "/tobacco-atlas"）。
// 若部署到 <user>.github.io 根仓库或自定义域名，留空即可。
const basePath = (process.env.NEXT_PUBLIC_BASE_PATH || "").replace(/\/$/, "");

const nextConfig: NextConfig = {
  // 纯静态导出，产物位于 out/，可直接由 GitHub Pages 托管
  output: "export",
  // 生成 /path/index.html，保证 GitHub Pages 刷新深层链接不 404
  trailingSlash: true,
  basePath: basePath || undefined,
  reactStrictMode: true,
  images: {
    // 静态导出不支持 Next 图片优化服务
    unoptimized: true,
    remotePatterns: [
      {
        protocol: "https",
        hostname: "www.ciggies.app",
      },
      {
        protocol: "https",
        hostname: "i.pravatar.cc",
      },
    ],
  },
};

export default nextConfig;

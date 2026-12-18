# 中国香烟博物馆 · Chinese Cigarette Museum

一个可静态部署到 **GitHub Pages** 的中文香烟图鉴 / 在线档案馆：收录 **218 个品牌、3,220 款产品、31 家烟草工业公司**，展示包装、名称、规格、参考价、真伪鉴别与雪茄养护等内容，支持中英文双语。

> 本项目不是从零手写，而是基于开源项目 **[gandli/tobacco-atlas](https://github.com/gandli/tobacco-atlas)**（`web` 分支，MIT）改造而来，并补充了 GitHub Pages 静态导出与自动部署配置。数据与图片来源于 [ciggies.app](https://www.ciggies.app/)。

## 在线访问

部署完成后站点地址为：

**https://zsz520.github.io/china-cigarette-museum/**

（如果仓库改名，地址会随之为 `https://<用户名>.github.io/<仓库名>/`，工作流会自动计算子路径，无需改代码。）

## 功能一览

| 模块 | 路由 | 说明 |
| --- | --- | --- |
| 首页 / 收藏 | `/` | 品牌产品流、Hero、口味推荐、搜索与筛选、包装画廊流 |
| 品牌列表 | `/brands` | 按地区（大陆 / 港澳台 / 国际 / 历史）浏览 218 个品牌 |
| 品牌详情 | `/brand/<拼音>` | 品牌简介与旗下全部产品，如 `/brand/zhonghua/` |
| 产品详情 | `/sku/<id>` | 包装图集、规格参数（焦油/烟碱/CO/长度）、参考价、条码 |
| 厂商列表 / 详情 | `/makers`、`/maker/<slug>` | 31 家烟草工业公司及其品牌、产品 |
| 真伪鉴别 | `/authenticity-guide`、`/authenticity-guide/<品牌>` | 15 个品牌的包装、烟支、气味、燃烧鉴别要点 |
| 雪茄养护 | `/cigar-preservation` | 养护指南、湿度计算器、问题排查 |
| 对比 | `/compare` | 多款产品参数对比 |
| 推荐 | `/recommend` | 口味偏好问答与个性化推荐 |
| 社区 / 动态 / 聊天 | `/community`、`/feed`、`/chat` | 静态演示页面（无后端） |
| 更新日志 | `/changelog` | 版本记录 |

## 技术栈

- **Next.js 16**（App Router）+ **React 18** + **TypeScript**
- **Tailwind CSS** + **shadcn/ui**（Radix UI）
- **i18next / react-i18next** 中英文双语
- 静态导出（`output: "export"`）：构建时预渲染 **3,656 个页面** 到 `out/`
- 部署：**GitHub Actions → GitHub Pages**

## 本地开发

环境要求：Node.js 20+（推荐 22）、npm。

```bash
npm ci            # 安装依赖（或 npm install）
npm run dev       # 开发服务器 http://localhost:8080
npm run build     # 生产构建（静态导出到 out/）
npm run lint      # ESLint
npm run typecheck # TypeScript 检查
```

### 本地模拟 GitHub Pages 子路径

GitHub Pages 项目站点部署在 `/<仓库名>/` 子路径下，本地构建时可注入同样的前缀验证：

```bash
# bash / Git Bash
NEXT_PUBLIC_BASE_PATH=/china-cigarette-museum NEXT_PUBLIC_SITE_URL=https://zsz520.github.io/china-cigarette-museum npm run build

# 预览 out/：任意静态服务器挂在 /china-cigarette-museum 路径下即可
npx serve out
```

> Windows PowerShell：`$env:NEXT_PUBLIC_BASE_PATH="/china-cigarette-museum"; npm run build`

`NEXT_PUBLIC_BASE_PATH` 留空时按根路径部署（适用于 `<用户名>.github.io` 根仓库或自定义域名）。

## 部署到 GitHub Pages

仓库已包含 `.github/workflows/deploy-pages.yml`：

1. 在 GitHub 新建公开仓库（例如 `china-cigarette-museum`），把本目录推送到 `main` 分支：

   ```bash
   git init -b main
   git add .
   git commit -m "feat: 中国香烟博物馆 GitHub Pages 部署版"
   git remote add origin https://github.com/<用户名>/china-cigarette-museum.git
   git push -u origin main
   ```

2. 打开仓库 **Settings → Pages**，确认 **Build and deployment → Source** 为 **GitHub Actions**（工作流里的 `configure-pages` 也会尝试自动开启；若未自动开启，手动切换即可）。

3. 推送后自动触发 **Deploy to GitHub Pages** 工作流：安装依赖 → `npm run build`（带仓库名作为 basePath）→ 上传 `out/` → 发布。约 2–5 分钟可在 **Actions** 页看到进度，成功后访问：

   `https://<用户名>.github.io/china-cigarette-museum/`

### 相比上游仓库的改造点

| 改动 | 文件 | 原因 |
| --- | --- | --- |
| 开启 `output: "export"`、`trailingSlash`、`unoptimized` 图片、动态 `basePath` | `next.config.ts` | GitHub Pages 只托管静态文件，且项目站点带子路径 |
| 为 5 个动态路由补充 `generateStaticParams`，并把客户端页面拆为服务端 `page.tsx` + 客户端组件 | `src/app/sku/[id]/`、`src/app/brand/[pinyin]/`、`src/app/maker/[name]/`、`src/app/authenticity-guide/[brand]/`、`src/app/manufacturer/[name]/` | 静态导出必须预先生成全部动态路径（3,220 产品 + 218 品牌 + 厂商 + 鉴别指南） |
| 兼容旧路径 `/manufacturers`、`/manufacturer/:name` 改为客户端跳转 | 对应 `page.tsx` | 静态导出不支持服务端 `redirect()` |
| 移除 6 个动态 OG 图片路由（依赖 Edge Runtime） | 已删除 `opengraph-image.tsx`、`twitter-image.tsx` | Edge Runtime 无法静态导出，社交卡片改用静态图标 |
| 返回首页/跳转路径带上 `basePath` | `src/app/sku/[id]/SkuDetailClient.tsx`、`src/app/layout.tsx` | 避免部署在子路径下时跳到域名根目录 |
| 新增 GitHub Actions 工作流、`.nojekyll` | `.github/workflows/deploy-pages.yml`、`public/.nojekyll` | 自动构建发布，并让 GitHub Pages 正常托管 `_next/` 目录 |
| 更新动态路由单元测试 | `src/app/**/page.test.tsx` | 适配 `useParams()` 与客户端组件拆分 |
| 清理 Vercel / Cloudflare / Bun 部署脚本与配置 | 已删除 | 只保留 GitHub Pages 一条部署链路 |

## 目录结构

```
├── .github/workflows/deploy-pages.yml   # GitHub Pages 自动部署
├── public/                              # 图标、manifests、.nojekyll
├── src/
│   ├── app/                             # Next.js App Router 页面（静态导出）
│   ├── components/                      # UI 组件（导航、产品卡片、推荐、对比等）
│   ├── data/                            # 本地数据：products/brands/manufacturers + 鉴别指南 + 雪茄养护
│   ├── hooks/  lib/                     # 推荐算法、i18n、主题、状态
│   └── locales/                         # zh-CN / en-US 文案
├── next.config.ts                       # 静态导出 + basePath 配置
├── tailwind.config.ts
└── package.json
```

## 数据说明

- 数据快照位于 `src/data/*.json` 与 `src/data/authenticity-guides/`，构建时打包进静态站点，无后端依赖。
- 产品与品牌图片通过 `https://www.ciggies.app/api/img/...` 外链加载；如上游图片防盗链或失效，可将图片下载到 `public/` 并批量替换 `image` 字段。
- 替换为新数据后重新执行 `npm run build` 并推送即可自动重新部署。

## 免责声明

- 本站为**香烟包装 / 品牌资料的数字档案馆与收藏图鉴**，不销售任何烟草制品，不提供购买链接，不鼓励吸烟。
- **吸烟有害健康，请勿在禁烟场所吸烟；未成年人请勿吸烟。**
- 产品名称、包装图案、价格与规格数据来源于公开网络（ciggies.app）及上游开源仓库，仅供学习、研究与收藏参考；如涉及版权或信息纠错，请提交 Issue 或联系仓库维护者处理。
- 本项目代码遵循上游仓库的 MIT License。

## 致谢

- 上游项目：[gandli/tobacco-atlas](https://github.com/gandli/tobacco-atlas)（`web` 分支）
- 设计灵感与数据来源：[ciggies.app — Chinese Cigarette Museum](https://www.ciggies.app/)

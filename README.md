# 中国香烟博物馆 · Chinese Cigarette Museum

一个可静态部署到 **GitHub Pages** 的中文香烟图鉴 / 在线档案馆：收录 **219 个品牌、3,304 款产品、27 家烟草工业公司**，展示包装、名称、规格、参考价、真伪鉴别与雪茄养护等内容，支持中英文双语。

> 本项目基于开源项目 **[gandli/tobacco-atlas](https://github.com/gandli/tobacco-atlas)**（`web` 分支，MIT）改造而来，补充了 GitHub Pages 静态导出、自动部署，以及**每周自动从 [ciggies.app](https://www.ciggies.app/) 同步数据**的爬虫工作流。数据与图片来源于 ciggies.app。

## 在线访问

**https://zsz520.github.io/china-cigarette-museum/**

（如果仓库改名，地址会随之为 `https://<用户名>.github.io/<仓库名>/`，工作流会自动计算子路径，无需改代码。）

## 数据更新机制（每周自动同步）

仓库内置爬虫 `crawler/crawl.py`，由 GitHub Actions 定时任务每周自动执行：

| 项目 | 说明 |
| --- | --- |
| 定时时间 | 每周一 02:17 UTC（**北京时间周一 10:17**），配置在 `.github/workflows/deploy-pages.yml` 的 `cron: "17 2 * * 1"` |
| 执行流程 | 安装 Python 依赖 → `python crawler/crawl.py --mode full --workers 8` → 数据有变化则以 `github-actions[bot]` 提交 `src/data` 与 `crawler/brand_pinyin.json` → `npm run build` 静态导出 → 发布 GitHub Pages |
| 抓取范围 | `sitemap.xml` 全量 SKU / 品牌 → 219 个品牌页（中英文名、公司、地区、Logo、中英文简介）→ 3,304 个产品页（JSON-LD + 服务端渲染 DOM：名称、价格、规格、条码、评分、图集、中英文说明） |
| 更新内容 | 新增 SKU / 品牌自动收录；已有产品的价格、规格、条码、评分、图集、说明随源站刷新；已下架的 SKU 自动移除 |
| 中文补全 | 优先取源站中文说明；源站缺失中文时按规格自动生成中文说明（如“烤烟型卷烟（细支），长97毫米，每盒20支。”），品牌按公司生成中文简介；站点首次访问默认显示中文 |
| 手动触发 | 仓库 **Actions → Update Data & Deploy to GitHub Pages → Run workflow**，勾选 `crawl` 即可立即全量同步并重新部署 |
| 防失败保护 | 单个页面失败自动重试；全量模式下失败的旧 SKU 沿用本地旧记录不丢失；爬虫步骤失败时不会提交，也不会发布半成品 |

> 说明：产品与品牌图片仍通过 `https://www.ciggies.app/api/img/...` 外链加载（每周只同步结构化数据，不搬运图片文件，避免仓库体积膨胀）。

## 功能一览

| 模块 | 路由 | 说明 |
| --- | --- | --- |
| 首页 / 收藏 | `/` | 品牌产品流、Hero、口味推荐、搜索与筛选、包装画廊流 |
| 品牌列表 | `/brands` | 按地区（大陆 120 / 港澳 9 / 国际 28 / 历史 62）浏览 219 个品牌 |
| 品牌详情 | `/brand/<拼音>` | 品牌简介与旗下全部产品，如 `/brand/zhonghua/`、`/brand/wenna/` |
| 产品详情 | `/sku/<id>` | 包装图集、规格参数（焦油/烟碱/CO/长度）、参考价、条码、中英文说明 |
| 厂商列表 / 详情 | `/makers`、`/maker/<slug>` | 27 家烟草工业公司及其品牌、产品 |
| 真伪鉴别 | `/authenticity-guide`、`/authenticity-guide/<品牌>` | 15 个品牌的包装、烟支、气味、燃烧鉴别要点 |
| 雪茄养护 | `/cigar-preservation` | 养护指南、湿度计算器、问题排查 |
| 对比 | `/compare` | 多款产品参数对比 |
| 推荐 | `/recommend` | 口味偏好问答与个性化推荐 |
| 社区 / 动态 / 聊天 | `/community`、`/feed`、`/chat` | 静态演示页面（无后端） |
| 更新日志 | `/changelog` | 版本记录 |

## 技术栈

- **Next.js 16**（App Router）+ **React 18** + **TypeScript**
- **Tailwind CSS** + **shadcn/ui**（Radix UI）
- **i18next / react-i18next** 中英文双语（默认中文，可切换 English）
- 静态导出（`output: "export"`）：构建时预渲染 **3,719 个页面** 到 `out/`
- 数据同步：**Python 3 + requests + BeautifulSoup4 + pypinyin**（`crawler/crawl.py`）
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

### 本地运行爬虫

环境要求：Python 3.9+。

```bash
pip install -r crawler/requirements.txt

# 全量刷新（与每周定时任务一致，约 10–20 分钟，3300+ 页面）
python crawler/crawl.py --mode full --workers 8

# 只抓新增 SKU（增量，几秒到几分钟）
python crawler/crawl.py --mode incremental

# 小样本测试：只抓 5 个产品，输出到临时目录，不动 src/data
python crawler/crawl.py --limit 5 --out-dir .tmp-data

# 可选参数：--workers 并发线程数（默认 6）
```

抓取完成后会自动重写以下文件：

```
src/data/products.json          # 产品全量数据（价格/规格/条码/评分/图集/中英文说明）
src/data/brands.json            # 品牌原始数据
src/data/brand-catalog.ts       # 品牌目录（拼音、地区、简介，供页面与路由使用）
src/data/home-products.json     # 首页/收藏流精简数据
src/data/gallery-products.json  # 画廊精简数据
src/data/manufacturers.json     # 按公司聚合的厂商数据
crawler/brand_pinyin.json       # 品牌名 → 拼音映射（已有品牌 URL 保持不变）
```

检查无误后提交推送即可，`main` 分支的 push 会自动触发构建与发布：

```bash
git add src/data crawler/brand_pinyin.json
git commit -m "chore(data): 同步 ciggies.app 最新数据"
git push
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

3. 工作流触发方式：
   - **push 到 `main`**：直接构建并发布；
   - **每周一北京时间 10:17（定时任务）**：先抓取最新数据并提交，再构建发布；
   - **手动 `workflow_dispatch`**：可选择是否勾选 `crawl` 同时刷新数据。

   成功后访问：`https://<用户名>.github.io/china-cigarette-museum/`

### 相比上游仓库的改造点

| 改动 | 文件 | 原因 |
| --- | --- | --- |
| 开启 `output: "export"`、`trailingSlash`、`unoptimized` 图片、动态 `basePath` | `next.config.ts` | GitHub Pages 只托管静态文件，且项目站点带子路径 |
| 为 5 个动态路由补充 `generateStaticParams`，并把客户端页面拆为服务端 `page.tsx` + 客户端组件 | `src/app/sku/[id]/`、`src/app/brand/[pinyin]/`、`src/app/maker/[name]/`、`src/app/authenticity-guide/[brand]/`、`src/app/manufacturer/[name]/` | 静态导出必须预先生成全部动态路径（3,304 产品 + 219 品牌 + 厂商 + 鉴别指南） |
| 兼容旧路径 `/manufacturers`、`/manufacturer/:name` 改为客户端跳转 | 对应 `page.tsx` | 静态导出不支持服务端 `redirect()` |
| 移除 6 个动态 OG 图片路由（依赖 Edge Runtime） | 已删除 `opengraph-image.tsx`、`twitter-image.tsx` | Edge Runtime 无法静态导出，社交卡片改用静态图标 |
| 返回首页/跳转路径带上 `basePath` | `src/app/sku/[id]/SkuDetailClient.tsx`、`src/app/layout.tsx` | 避免部署在子路径下时跳到域名根目录 |
| 新增爬虫与每周同步工作流 | `crawler/crawl.py`、`crawler/requirements.txt`、`crawler/brand_pinyin.json`、`.github/workflows/deploy-pages.yml` | 每周自动从 ciggies.app 全量刷新数据，自动提交、构建、发布 |
| 中文补全与默认中文 | `crawler/crawl.py`、`src/lib/i18n.ts`、`src/locales/zh-CN/` | 源站有中文优先取中文，缺失时按规格/公司生成中文说明；首次访问默认中文（localStorage → htmlTag → navigator）；注册 recommend / preservation / authenticity 命名空间，补全首页统计、品牌页、厂商页残留英文文案 |
| 统计数字自动推导 | `src/data/home-catalog.ts`、`src/data/brand-catalog.ts` | 品牌数/产品数不再写死，随每周数据自动更新 |
| 更新动态路由单元测试 | `src/app/**/page.test.tsx` | 适配 `useParams()` 与客户端组件拆分 |
| 清理 Vercel / Cloudflare / Bun 部署脚本与配置 | 已删除 | 只保留 GitHub Pages 一条部署链路 |

## 目录结构

```
├── .github/workflows/deploy-pages.yml   # 每周抓取 + 构建 + GitHub Pages 发布
├── crawler/
│   ├── crawl.py                         # ciggies.app 数据同步爬虫（全量/增量/中文补全/生成数据文件）
│   ├── requirements.txt                 # requests / beautifulsoup4 / pypinyin
│   └── brand_pinyin.json                # 品牌名 → 拼音映射（保障品牌 URL 稳定）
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
- 当前数据同步时间见 `products.json` 中的 `crawled_at` 字段；本次同步快照为 2026-12-19，共 219 品牌 / 3,304 产品 / 27 厂商。
- 产品与品牌图片通过 `https://www.ciggies.app/api/img/...` 外链加载；如上游图片防盗链或失效，可将图片下载到 `public/` 并批量替换 `image` 字段。
- 新品牌首次出现时由 `pypinyin` 自动生成拼音并写入 `crawler/brand_pinyin.json`，已有品牌的拼音与 URL 不会被改动。

## 免责声明

- 本站为**香烟包装 / 品牌资料的数字档案馆与收藏图鉴**，不销售任何烟草制品，不提供购买链接，不鼓励吸烟。
- **吸烟有害健康，请勿在禁烟场所吸烟；未成年人请勿吸烟。**
- 产品名称、包装图案、价格与规格数据来源于公开网络（ciggies.app）及上游开源仓库，仅供学习、研究与收藏参考；如涉及版权或信息纠错，请提交 Issue 或联系仓库维护者处理。
- 本项目代码遵循上游仓库的 MIT License。

## 致谢

- 上游项目：[gandli/tobacco-atlas](https://github.com/gandli/tobacco-atlas)（`web` 分支）
- 设计灵感与数据来源：[ciggies.app — Chinese Cigarette Museum](https://www.ciggies.app/)

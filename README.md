# inferground.org

Official website and engineering blog for [InferGround](https://github.com/InferGround/inferground) — **Exploring the physical limits of inference.**

Zero external build dependencies (Python 3.8+ standard library only). Automatically built and deployed to GitHub Pages via GitHub Actions.

## 目录结构

```text
inferground-site/
├── .github/workflows/deploy.yml   # GitHub Actions 自动构建与部署到 GitHub Pages
├── content/
│   └── blog/
│       ├── en/                    # 英文博客文章 (Markdown)
│       └── zh/                    # 中文博客文章 (Markdown)
├── scripts/
│   ├── build.py                   # 静态站构建脚本（零第三方依赖）
│   ├── md.py                      # Markdown 解析器（支持表格、代码高亮、Callout、TOC、数学公式）
│   ├── site_data.py               # 首页双语内容与基准数据
│   └── check.py                   # 产物与断链/XML/CNAME 校验脚本
├── static/                        # CSS / JS / Favicon / OG 卡片
└── dist/                          # 构建产物（.gitignore 已忽略，由 CI 自动生成）
```

## 本地构建与预览

```bash
python3 scripts/build.py
python3 scripts/check.py
python3 -m http.server 8000 -d dist
```

然后在浏览器访问：
- 英文首页：`http://127.0.0.1:8000/`
- 中文首页：`http://127.0.0.1:8000/zh/`
- 英文博客：`http://127.0.0.1:8000/blog/`
- 中文博客：`http://127.0.0.1:8000/zh/blog/`

## 如何发布新博客文章

在 `content/blog/en/` 和/或 `content/blog/zh/` 下新建 `.md` 文件（如 `2026-12-21-my-post.md`），顶部写 Frontmatter：

```markdown
---
title: "文章标题"
date: 2026-12-21
author: InferGround Team
tags: [Release, Performance]
slug: my-post
translation: my-post
summary: "一句话摘要，用于博客列表和 SEO/OG 预览。"
---

正文内容，支持标准 Markdown、表格、代码块、GitHub Callout (`> [!NOTE]`) 和 LaTeX 公式 (`$...$` / `$$...$$`)。
```

- 如果中英文文章使用相同的 `slug` 并填写 `translation`，文章页顶部和导航栏的语言切换会自动跳转至对应的译文页面。
- 推送到 `main` 分支后，GitHub Actions 会自动重新构建、校验并发布到 `inferground.org`。

## 更新首页基准数据

发新版本时，编辑 `scripts/site_data.py` 中的 `RELEASE_VERSION`、`BOUNDS_DATA` 和 `MODELS_MATRIX`，提交推送即可。

## 上线到 GitHub Pages 并绑定 `inferground.org`

### 1. 推送到 GitHub 仓库

在 GitHub（例如 `InferGround` 组织下）新建仓库（如 `inferground.org` 或 `inferground-site`），然后推送本地仓库：

```bash
cd /data/agy/inferground-site
git remote add origin git@github.com:InferGround/inferground.org.git
git push -u origin main
```

### 2. 开启 GitHub Pages（GitHub Actions 模式）

1. 打开仓库 **Settings → Pages**。
2. 在 **Build and deployment → Source** 选择 **GitHub Actions**。
3. 等待 Actions 中的 `Deploy inferground.org to GitHub Pages` 工作流运行完成（绿色勾）。

### 3. 配置域名 DNS（在你的域名注册商控制台）

为根域名 `inferground.org` 添加 GitHub Pages 的 4 条 `A` 记录（建议同时添加 `www` 的 `CNAME`）：

| Type | Host / Name | Value |
|---|---|---|
| `A` | `@` | `185.199.108.153` |
| `A` | `@` | `185.199.109.153` |
| `A` | `@` | `185.199.110.153` |
| `A` | `@` | `185.199.111.153` |
| `CNAME` | `www` | `<你的组织或用户名>.github.io` |

（可选 IPv6 `AAAA` 记录：`2606:50c0:8000::153`、`2606:50c0:8001::153`、`2606:50c0:8002::153`、`2606:50c0:8003::153`）

### 4. 验证自定义域名与 HTTPS

1. 返回仓库 **Settings → Pages → Custom domain**，确认已识别 `inferground.org`（构建产物已自带 `CNAME` 文件，也可在网页端填写保存）。
2. DNS 生效后（通常几分钟到半小时），勾选 **Enforce HTTPS** 即可自动签发 Let's Encrypt 证书并完成上线。

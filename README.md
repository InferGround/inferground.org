# inferground.org

Official website and engineering blog for [InferGround](https://github.com/InferGround/inferground) — **Exploring the physical limits of inference.**

Built with zero external dependencies (Python 3.8+ standard library only) and deployed automatically to GitHub Pages via GitHub Actions.

## Repository Layout

```text
inferground-site/
├── .github/workflows/deploy.yml   # GitHub Actions build, link check & Pages deployment
├── content/
│   └── blog/
│       ├── en/                    # English blog posts (Markdown + optional custom HTML)
│       └── zh/                    # Simplified Chinese blog posts (Markdown + optional custom HTML)
├── scripts/
│   ├── build.py                   # Zero-dependency static site generator
│   ├── md.py                      # Markdown parser (tables, code highlight, callouts, TOC, math)
│   ├── site_data.py               # Bilingual homepage copy, benchmark data & contact config
│   └── check.py                   # Automated build verification (links, anchors, XML, CNAME)
├── static/                        # Stylesheet, client JS, favicon, OG card
└── dist/                          # Generated output (gitignored, built fresh in CI)
```

## Local Build & Preview

```bash
python3 scripts/build.py
python3 scripts/check.py
python3 -m http.server 8000 -d dist
```

Then open in your browser:
- English homepage: `http://127.0.0.1:8000/`
- Chinese homepage: `http://127.0.0.1:8000/zh/`
- English blog: `http://127.0.0.1:8000/blog/`
- Chinese blog: `http://127.0.0.1:8000/zh/blog/`

To preview under a GitHub Pages subpath locally (e.g. `/inferground.org`):

```bash
python3 scripts/build.py --output dist --base-path "/inferground.org" --origin "https://inferground.github.io"
python3 scripts/check.py --base-path "/inferground.org"
```

## Publishing a Blog Post

### Standard Markdown Post

Add a `.md` file under `content/blog/en/` and/or `content/blog/zh/` (for example, `2026-12-21-my-post.md`) with frontmatter:

```markdown
---
title: "Post Title"
date: 2026-12-21
author: InferGround Team
tags: [Release, Performance]
slug: my-post
translation: my-post
summary: "One-sentence summary shown on the blog index, homepage cards, and RSS/OG tags."
---

Article body supporting standard Markdown, tables, fenced code blocks,
GitHub-style callouts (`> [!NOTE]`, `> [!IMPORTANT]`), and LaTeX math (`$...$` / `$$...$$`).
```

- When English and Chinese posts share the same `slug` and `translation`, the language switcher links directly between the two versions.
- Pushing to `main` automatically rebuilds, verifies, and publishes the site via GitHub Actions.

### Custom Standalone HTML Post

For richly designed long-form articles (such as HardwareGround and PostGround), place the standalone `.html` file alongside its metadata `.md` file and set `custom_html` in frontmatter:

```yaml
---
title: "Post Title"
date: 2026-12-21
author: InferGround Team
tags: [Architecture]
slug: my-showcase
translation: my-showcase
custom_html: my-showcase.html
summary: "Summary for the blog index and RSS feed."
---
```

The generator indexes the post across the homepage, blog list, tag filters, sitemap, and RSS feeds while rendering the standalone HTML page directly. Supported template placeholders inside custom HTML files: `{{HOME_HREF}}`, `{{BLOG_HREF}}`, `{{ALT_HREF}}`, `{{ASSETS_PREFIX}}`, and `{{CONTACT_EMAIL}}`.

## Updating Homepage Benchmarks & Copy

Edit `RELEASE_VERSION`, `BOUNDS_DATA`, `MODELS_MATRIX`, `CONTACT_EMAIL`, and bilingual `COPY` in `scripts/site_data.py`, then commit and push to `main`.

## GitHub Pages & Custom Domain (`inferground.org`)

1. **Enable GitHub Pages**: In repository **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**.
   - Without a custom domain bound, the workflow automatically builds for the project subpath and publishes at `https://inferground.github.io/inferground.org/`.
2. **Configure DNS records** at your domain registrar for `inferground.org`:

| Type | Host / Name | Value |
|---|---|---|
| `A` | `@` | `185.199.108.153` |
| `A` | `@` | `185.199.109.153` |
| `A` | `@` | `185.199.110.153` |
| `A` | `@` | `185.199.111.153` |
| `CNAME` | `www` | `inferground.github.io` |

   *(Optional IPv6 `AAAA` records: `2606:50c0:8000::153`, `2606:50c0:8001::153`, `2606:50c0:8002::153`, `2606:50c0:8003::153`)*

3. **Bind Custom Domain & HTTPS**: In **Settings → Pages → Custom domain**, enter `inferground.org`, save, wait for the DNS check to pass, check **Enforce HTTPS**, and re-run the deploy workflow so `base_path` switches automatically to root (`/`).

## Contact & License

- **Hardware collaboration / Call for Devices**: `bd@inferground.org` or [GitHub Issues](https://github.com/InferGround/inferground/issues)
- **Main Engine Repository**: [InferGround/inferground](https://github.com/InferGround/inferground) (Apache License 2.0)

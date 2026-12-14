# inferground.org

Website and engineering blog for [InferGround](https://github.com/InferGround/inferground) — **Exploring the physical limits of inference.**

## Quick Start

```bash
python3 scripts/build.py
python3 scripts/check.py
python3 -m http.server 8000 -d dist
```

No external dependencies are required (Python 3.8+ standard library only). Pushing to `main` automatically builds and deploys the site via GitHub Actions.

## Structure

- `content/blog/en/` & `content/blog/zh/` — Bilingual blog posts (Markdown or standalone HTML via `custom_html`)
- `scripts/site_data.py` — Homepage copy and benchmark data
- `scripts/build.py` — Static site generator
- `static/` — CSS, JS, and brand assets

## Contact

- Hardware collaboration / Call for Devices: `bd@inferground.org`
- Engine repository: [InferGround/inferground](https://github.com/InferGround/inferground) (Apache-2.0)

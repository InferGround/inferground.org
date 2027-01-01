#!/usr/bin/env python3
"""Static site generator for inferground.org.

Zero external dependencies (Python 3.8+ standard library only).
Usage:
    python3 scripts/build.py
    python3 scripts/build.py --output dist
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from md import ParsedDoc, parse_markdown  # noqa: E402
from site_data import (  # noqa: E402
    AGENT_DATA,
    BOUNDS_DATA,
    CONTACT_EMAIL,
    COPY,
    DEVICE_ISSUE_URL,
    DEVICE_MAILTO_URL,
    GITHUB_REPO,
    HANDBOOK_CHAPTERS,
    HARDWAREGROUND_REPO,
    MODELS_MATRIX,
    RELEASE_VERSION,
    SITE_URL,
)


@dataclass
class Post:
    slug: str
    lang: str
    title: str
    date: str
    author: str
    tags: List[str]
    summary: str
    translation: Optional[str]
    featured: bool
    doc: ParsedDoc
    order: int = 0
    popular_rank: Optional[int] = None
    custom_html_path: Optional[Path] = None

    @property
    def url(self) -> str:
        prefix = "/zh" if self.lang == "zh" else ""
        return f"{prefix}/blog/{self.slug}/"

    def href(self, base_path: str) -> str:
        return f"{base_path}{self.url}"

    def abs_url(self, base_url: str) -> str:
        return f"{base_url}{self.url}"


def _rewrite_post_url(url: str, base_path: str) -> str:
    if base_path and url.startswith("/") and not url.startswith("//"):
        if not (url == base_path or url.startswith(base_path + "/")):
            return f"{base_path}{url}"
    return url


def load_posts(content_dir: Path, lang: str, base_path: str = "") -> List[Post]:
    lang_dir = content_dir / "blog" / lang
    if not lang_dir.exists():
        return []

    rewriter = (lambda u: _rewrite_post_url(u, base_path)) if base_path else None
    posts: List[Post] = []
    for path in sorted(lang_dir.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        doc = parse_markdown(raw, link_rewriter=rewriter)
        meta = doc.meta
        if meta.get("draft") is True:
            continue

        # Default slug strips leading YYYY-MM-DD- from filename if present
        default_slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)
        slug = str(meta.get("slug") or default_slug).strip()
        title = str(meta.get("title") or slug).strip()
        date = str(meta.get("date") or "2026-12-14").strip()
        author = str(meta.get("author") or "InferGround Team").strip()
        raw_tags = meta.get("tags") or []
        tags = [str(t).strip() for t in raw_tags] if isinstance(raw_tags, list) else []
        summary = str(meta.get("summary") or "").strip()
        translation = str(meta.get("translation")).strip() if meta.get("translation") else None
        featured = bool(meta.get("featured", False))
        order_raw = meta.get("order")
        order_val = int(str(order_raw).strip()) if order_raw is not None and str(order_raw).strip().lstrip("-").isdigit() else 0
        popular_raw = meta.get("popular")
        popular_rank: Optional[int] = None
        if popular_raw is True:
            popular_rank = 99
        elif popular_raw is not None and str(popular_raw).strip().isdigit():
            popular_rank = int(str(popular_raw).strip())
        custom_html_rel = str(meta.get("custom_html")).strip() if meta.get("custom_html") else None
        custom_html_path = (lang_dir / custom_html_rel) if custom_html_rel else None
        if custom_html_path and custom_html_path.exists() and doc.word_count < 20:
            raw_custom = custom_html_path.read_text(encoding="utf-8")
            no_style = re.sub(r"<(style|script)[\s\S]*?</\1>", " ", raw_custom, flags=re.I)
            plain_custom = re.sub(r"<[^>]+>", " ", no_style)
            cjk = len(re.findall(r"[\u4e00-\u9fff]", plain_custom))
            latin = len(re.findall(r"[A-Za-z0-9_'-]+", plain_custom))
            doc.word_count = cjk + latin
            doc.reading_minutes = max(1, round(doc.word_count / 260))

        posts.append(
            Post(
                slug=slug,
                lang=lang,
                title=title,
                date=date,
                author=author,
                tags=tags,
                summary=summary,
                translation=translation,
                featured=featured,
                doc=doc,
                order=order_val,
                popular_rank=popular_rank,
                custom_html_path=custom_html_path,
            )
        )

    posts.sort(key=lambda p: (p.date, p.order, p.slug), reverse=True)
    return posts


def format_date(date_str: str, lang: str) -> str:
    try:
        d = dt.date.fromisoformat(date_str)
    except ValueError:
        return date_str
    if lang == "zh":
        return f"{d.year} 年 {d.month} 月 {d.day} 日"
    return d.strftime("%b %d, %Y")


def rfc822_date(date_str: str) -> str:
    try:
        d = dt.datetime.fromisoformat(date_str).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        d = dt.datetime(2026, 12, 14, tzinfo=dt.timezone.utc)
    return d.strftime("%a, %d %b %Y %H:%M:%S +0000")


def with_base(path: str, base_path: str) -> str:
    if not base_path:
        return path
    return f"{base_path}{path}"


def render_shell(
    *,
    lang: str,
    title: str,
    description: str,
    canonical_path: str,
    alt_path: str,
    active_nav: str,
    body_html: str,
    base_path: str = "",
    base_url: str = SITE_URL,
    has_math: bool = False,
    has_mermaid: bool = False,
    og_type: str = "website",
) -> str:
    c = COPY[lang]
    prefix = "/zh" if lang == "zh" else ""
    home_href = with_base(f"{prefix}/" if prefix else "/", base_path)
    blog_href = with_base(f"{prefix}/blog/", base_path)
    hg_overview_href = with_base(f"{prefix}/blog/hardwareground/", base_path)
    handbook_href = with_base(f"{prefix}/hardwareground/handbook/", base_path)
    rss_href = with_base(f"{prefix}/rss.xml", base_path)
    alt_href = with_base(alt_path, base_path)
    canonical_url = f"{base_url}{canonical_path}"
    en_href = canonical_path if lang == "en" else alt_path
    zh_href = canonical_path if lang == "zh" else alt_path
    assets_prefix = with_base("/assets", base_path)

    katex_head = ""
    if has_math:
        katex_head = """
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" crossorigin="anonymous">
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" crossorigin="anonymous"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" crossorigin="anonymous"
      onload="renderMathInElement(document.body,{delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],throwOnError:false});"></script>"""

    mermaid_foot = ""
    if has_mermaid:
        mermaid_foot = """
  <script type="module">
    import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';
    var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    mermaid.initialize({
      startOnLoad: true,
      theme: isDark ? 'dark' : 'base',
      themeVariables: isDark ? {
        primaryColor: '#14211c',
        primaryTextColor: '#eaf2ee',
        primaryBorderColor: '#22a075',
        lineColor: '#8aa096',
        secondaryColor: '#101a16',
        tertiaryColor: '#1a2b24'
      } : {
        primaryColor: '#dcede5',
        primaryTextColor: '#16201c',
        primaryBorderColor: '#0b6e4f',
        lineColor: '#5a6661',
        secondaryColor: '#eef3f0',
        tertiaryColor: '#fdf1e4'
      }
    });
  </script>"""

    return f"""<!DOCTYPE html>
<html lang="{c['lang_code']}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description)}">
  <link rel="canonical" href="{canonical_url}">
  <link rel="alternate" hreflang="en" href="{base_url}{en_href}">
  <link rel="alternate" hreflang="zh-CN" href="{base_url}{zh_href}">
  <link rel="alternate" hreflang="x-default" href="{base_url}{en_href}">
  <link rel="alternate" type="application/rss+xml" title="InferGround Blog ({c['lang_name']})" href="{rss_href}">
  <link rel="icon" type="image/svg+xml" href="{assets_prefix}/favicon.svg">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="InferGround">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(description)}">
  <meta property="og:url" content="{canonical_url}">
  <meta property="og:image" content="{base_url}/assets/og-card.svg">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title)}">
  <meta name="twitter:description" content="{html.escape(description)}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{assets_prefix}/style.css">
  <script>
    (function() {{
      var stored = localStorage.getItem('ig-theme');
      var prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
      var theme = stored || (prefersDark ? 'dark' : 'light');
      document.documentElement.setAttribute('data-theme', theme);
    }})();
  </script>{katex_head}
</head>
<body>
  <header class="site-header">
    <div class="container header-inner">
      <a class="brand" href="{home_href}" aria-label="InferGround Home">
        <span class="brand-mark" aria-hidden="true">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
            <rect x="2" y="2" width="20" height="20" rx="3" stroke="currentColor" stroke-width="1.75"/>
            <path d="M6.5 16.5L10.5 7.5H13.5L17.5 16.5" stroke="currentColor" stroke-width="1.75" stroke-linecap="square"/>
            <line x1="6" y1="16.5" x2="18" y2="16.5" stroke="var(--accent)" stroke-width="2"/>
          </svg>
        </span>
        <span class="brand-name">InferGround</span>
      </a>

      <nav class="site-nav" aria-label="Primary">
        <a href="{home_href}#benchmarks" class="nav-link">{c['nav']['benchmarks']}</a>
        <a href="{home_href}#architecture" class="nav-link">{c['nav']['architecture']}</a>
        <div class="nav-dropdown" data-dropdown>
          <button type="button" class="nav-link nav-drop-trigger{' is-active' if active_nav == 'handbook' else ''}" aria-expanded="false" aria-haspopup="true">
            <span>{c['nav']['hg']}</span>
            <svg class="nav-chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
          <div class="nav-drop-menu" role="menu">
            <a href="{handbook_href}" class="nav-drop-item" role="menuitem">
              <span class="nav-drop-title">{c['nav']['hg_handbook']}</span>
              <span class="nav-drop-desc">{c['nav']['hg_handbook_desc']}</span>
            </a>
            <a href="{hg_overview_href}" class="nav-drop-item" role="menuitem">
              <span class="nav-drop-title">{c['nav']['hg_overview']}</span>
              <span class="nav-drop-desc">{c['nav']['hg_overview_desc']}</span>
            </a>
            <a href="{HARDWAREGROUND_REPO}" target="_blank" rel="noopener noreferrer" class="nav-drop-item nav-drop-ext" role="menuitem">
              <span class="nav-drop-title">{c['nav']['hg_repo']} ↗</span>
            </a>
          </div>
        </div>
        <a href="{blog_href}" class="nav-link{' is-active' if active_nav == 'blog' else ''}">{c['nav']['blog']}</a>
        <a href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer" class="nav-link nav-ext">{c['nav']['github']} <span aria-hidden="true">↗</span></a>
        <a href="{home_href}#call-for-devices" class="nav-link nav-cta mono">{c['nav']['devices']}</a>
      </nav>

      <div class="header-actions">
        <a class="pill-btn mono" href="{alt_href}" title="Switch language">{c['alt_lang_label']}</a>
        <button type="button" class="icon-btn" id="theme-toggle" aria-label="Toggle color theme" title="Toggle theme">
          <svg class="icon-sun" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
            <circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>
          </svg>
          <svg class="icon-moon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
            <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
          </svg>
        </button>
        <button type="button" class="icon-btn nav-burger" id="nav-toggle" aria-label="Toggle menu" aria-expanded="false">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>
          </svg>
        </button>
      </div>
    </div>
    <div class="mobile-nav" id="mobile-nav" hidden>
      <a href="{home_href}#call-for-devices" class="accent-text strong">{c['nav']['devices']}</a>
      <a href="{home_href}#benchmarks">{c['nav']['benchmarks']}</a>
      <a href="{home_href}#architecture">{c['nav']['architecture']}</a>
      <a href="{home_href}#models">{c['nav']['models']}</a>
      <div class="mobile-nav-group mono">{c['nav']['hg']}</div>
      <a href="{handbook_href}" class="mobile-nav-sub">{c['nav']['hg_handbook']}</a>
      <a href="{hg_overview_href}" class="mobile-nav-sub">{c['nav']['hg_overview']}</a>
      <a href="{blog_href}">{c['nav']['blog']}</a>
      <a href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer">{c['nav']['github']} ↗</a>
    </div>
  </header>

  <main>
{body_html}
  </main>

  <footer class="site-footer">
    <div class="container footer-grid">
      <div class="footer-brand">
        <div class="brand">
          <span class="brand-name">InferGround</span>
          <span class="brand-ver mono">inferground.org</span>
        </div>
        <p class="muted">{c['footer']['tagline']}</p>
        <p class="mono small muted">{c['footer']['license']}</p>
        <p class="mono small muted">{c['footer']['contact_label']}: <a class="accent-text" href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>
      </div>
      <div class="footer-col">
        <div class="footer-heading mono">{c['footer']['links_project']}</div>
        <a href="{home_href}#call-for-devices" class="accent-text">{c['nav']['devices']}</a>
        <a href="{handbook_href}">{c['footer']['handbook']}</a>
        <a href="{home_href}#benchmarks">{c['nav']['benchmarks']}</a>
        <a href="{home_href}#architecture">{c['nav']['architecture']}</a>
        <a href="{blog_href}">{c['nav']['blog']}</a>
      </div>
      <div class="footer-col">
        <div class="footer-heading mono">{c['footer']['links_resources']}</div>
        <a href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>
        <a href="{HARDWAREGROUND_REPO}" target="_blank" rel="noopener noreferrer">HardwareGround ↗</a>
        <a href="{GITHUB_REPO}/blob/main/docs/en/architecture.md" target="_blank" rel="noopener noreferrer">{c['footer']['docs']} ↗</a>
        <a href="{GITHUB_REPO}/blob/main/CHANGELOG.md" target="_blank" rel="noopener noreferrer">{c['footer']['changelog']} ↗</a>
        <a href="{rss_href}">{c['footer']['rss']}</a>
      </div>
    </div>
  </footer>
  <script src="{assets_prefix}/app.js" defer></script>{mermaid_foot}
</body>
</html>
"""


def render_homepage(lang: str, posts: List[Post], base_path: str = "", base_url: str = SITE_URL) -> str:
    c = COPY[lang]
    prefix = "/zh" if lang == "zh" else ""
    blog_href = with_base(f"{prefix}/blog/", base_path)
    alt_path = "/zh/" if lang == "en" else "/"

    # Hero metrics strip
    hero_metrics_html = "".join(
        f"""<div class="metric-cell">
          <div class="metric-value mono">{m['value']}{f'<span class="metric-unit">{m["unit"]}</span>' if m.get('unit') else ''}</div>
          <div class="metric-label">{m['label']}</div>
        </div>"""
        for m in c["hero"]["metrics"]
    )

    # Long Agent table rows (v2026.12.28 centerpiece, Node A)
    agent_rows_html = []
    for row in AGENT_DATA:
        model_label = row["model_en"] if lang == "en" else row["model_zh"]
        peer_str = (
            f"{row['peer_name']}: {row['peer_total']:,} / {row['peer_user']}"
            if row["peer_total"] is not None
            else (row["peer_en"] if lang == "en" else row["peer_zh"])
        )
        ratio_total = row["ratio_total_en"] if lang == "en" else row["ratio_total_zh"]
        agent_rows_html.append(
            f"""<tr>
              <td><a href="{row['perf_url']}" target="_blank" rel="noopener noreferrer" class="table-link">{model_label}</a></td>
              <td class="num mono strong">{row['curr_total']:,}</td>
              <td class="num mono">{row['curr_out']:,}</td>
              <td class="num mono">{row['curr_user']}</td>
              <td class="mono small">{peer_str}</td>
              <td class="num mono strong">{ratio_total}</td>
              <td class="num mono">{row['ratio_user']}</td>
            </tr>"""
        )

    # Visual bounds bars + table
    bounds_bars_html = []
    bounds_rows_html = []
    peer_cards_html = []

    for row in BOUNDS_DATA:
        att_text = row["attainable_en"] if lang == "en" else row["attainable_zh"]
        att_share = row["attainable_share_en"] if lang == "en" else row["attainable_share_zh"]
        delta_text = row["delta_en"] if lang == "en" else row["delta_zh"]
        att_marker = ""
        if row["attainable_bar_pct"] is not None:
            att_marker = (
                f'<span class="bound-marker" style="left:{row["attainable_bar_pct"]}%" '
                f'title="{c["bounds"]["legend_attainable"]}: {att_text} tok/s"></span>'
            )

        if row["theoretical_tps"] is not None:
            bounds_bars_html.append(
                f"""<div class="bound-row">
                  <div class="bound-row-head">
                    <div class="bound-model">
                      <a href="{row['perf_url']}" target="_blank" rel="noopener noreferrer">{row['model']} ↗</a>
                      <span class="delta-badge mono">{delta_text}</span>
                    </div>
                    <div class="bound-nums mono">
                      <span class="num-primary">{row['curr_tps']:,}</span>
                      <span class="muted">/ {row['theoretical_tps']:,} tok/s ({row['measured_pct_of_theory']}%)</span>
                    </div>
                  </div>
                  <div class="bound-track" role="img" aria-label="{row['model']}: {row['curr_tps']:,} of {row['theoretical_tps']:,} tok/s theoretical bound">
                    <div class="bound-fill-curr" style="width:{row['measured_pct_of_theory']}%"></div>
                    <div class="bound-fill-prev" style="width:{row['prev_pct_of_theory']}%"></div>
                    {att_marker}
                  </div>
                  <div class="bound-meta mono small muted">
                    <span>{c['bounds']['th_attainable']}: {att_text}{f' ({att_share})' if att_share != '—' else ''}</span>
                    <span>Node {row['node']}</span>
                  </div>
                </div>"""
            )

        prev_cell = f"{row['prev_tps']:,}" if row["prev_tps"] is not None else "—"
        theory_cell = f"{row['theoretical_tps']:,}" if row["theoretical_tps"] is not None else "—"
        bounds_rows_html.append(
            f"""<tr>
              <td><a href="{row['perf_url']}" target="_blank" rel="noopener noreferrer" class="table-link">{row['model']}</a></td>
              <td class="num mono">{prev_cell}</td>
              <td class="num mono strong">{row['curr_tps']:,}</td>
              <td class="num mono delta-text">{delta_text}</td>
              <td class="num mono">{att_text}</td>
              <td class="num mono muted">{theory_cell}</td>
            </tr>"""
        )

        # Peer comparison card (all 7 LLMs measured directly on Node A in v2026.12.28)
        ig_peer_tps = row["curr_tps"]
        ig_peer_label = f"InferGround {RELEASE_VERSION}"
        max_tps = max([ig_peer_tps] + [p["tps"] for p in row["peers"]])
        peer_bars = [
            f"""<div class="peer-bar-row is-ig">
              <div class="peer-bar-label"><span>{ig_peer_label}</span><span class="mono strong">{ig_peer_tps:,} tok/s</span></div>
              <div class="peer-track"><div class="peer-fill is-ig" style="width:{round(ig_peer_tps/max_tps*100,1)}%"></div></div>
            </div>"""
        ]
        for p in row["peers"]:
            peer_bars.append(
                f"""<div class="peer-bar-row">
                  <div class="peer-bar-label">
                    <span>{p['name']}</span>
                    <span class="mono">{p['tps']:,} tok/s <em class="ratio-pill">{p['ratio']}</em></span>
                  </div>
                  <div class="peer-track"><div class="peer-fill" style="width:{round(p['tps']/max_tps*100,1)}%"></div></div>
                </div>"""
            )
        peer_cards_html.append(
            f"""<div class="peer-card">
              <div class="peer-card-head">
                <h3>{row['model']}</h3>
                <span class="mono small muted">8× B200 · Node {row['node']} · DP8+EP8</span>
              </div>
              {''.join(peer_bars)}
            </div>"""
        )

    video_stats_html = "".join(
        f"""<div class="video-stat">
          <div class="video-stat-val mono">{s['value']}</div>
          <div class="video-stat-lbl">{s['label']}</div>
        </div>"""
        for s in c["bounds"]["video_stats"]
    )

    bad_points = "".join(f"<li>{pt}</li>" for pt in c["arch"]["compare_bad_points"])
    good_points = "".join(f"<li>{pt}</li>" for pt in c["arch"]["compare_good_points"])

    walls_html = "".join(
        f"""<article class="wall-card">
          <div class="wall-num mono">{w['num']}</div>
          <h3>{w['title']}</h3>
          <p>{w['body']}</p>
        </article>"""
        for w in c["arch"]["walls"]
    )

    models_rows_html = []
    for m in MODELS_MATRIX:
        mod = m["modality_en"] if lang == "en" else m["modality_zh"]
        models_rows_html.append(
            f"""<tr>
              <td>
                <div class="strong">{m['name']}</div>
                <div class="mono small muted">{m['build_cmd']}</div>
              </td>
              <td>{mod}</td>
              <td class="mono">{m['layout']}</td>
              <td class="mono">{m['context']}</td>
              <td class="mono">{m['spec_decode']}</td>
              <td class="mono">
                <a href="{m['guide_url']}" target="_blank" rel="noopener noreferrer">{c['models']['guide']} ↗</a>
                <span class="sep">·</span>
                <a href="{m['perf_url']}" target="_blank" rel="noopener noreferrer">{c['models']['perf']} ↗</a>
              </td>
            </tr>"""
        )

    qs_badges_html = "".join(
        f'<span class="feature-chip mono">{b}</span>' for b in c["quickstart"]["badges"]
    )

    # Hero latest post strip (always shows the #1 newest article above the fold)
    hero_latest_html = ""
    if posts:
        newest = posts[0]
        hero_latest_html = (
            f'<a class="hero-latest-strip" href="{newest.href(base_path)}">'
            f'<span class="hero-latest-pill mono">{c["blog_section"]["hero_latest"]}</span>'
            f'<span class="hero-latest-date mono small muted">{format_date(newest.date, lang)}</span>'
            f'<span class="hero-latest-title">{html.escape(newest.title)}</span>'
            f'<span class="hero-latest-arrow mono">→</span>'
            f"</a>"
        )

    # Latest posts: 1 lead card + next 4 compact feed rows (5 latest visible right on homepage)
    lead_post_html = ""
    latest_feed_html = []
    if posts:
        lead = posts[0]
        lead_tags = "".join(f'<span class="tag mono">{html.escape(t)}</span>' for t in lead.tags[:3])
        lead_post_html = f"""<article class="blog-lead-card">
          <div class="post-card-meta mono small muted">
            <span class="badge-new">{c['blog_section']['new_badge']}</span>
            <time datetime="{lead.date}">{format_date(lead.date, lang)}</time>
            <span>·</span>
            <span>{lead.doc.reading_minutes} {c['blog_page']['min_read']}</span>
          </div>
          <h3 class="blog-lead-title"><a href="{lead.href(base_path)}">{html.escape(lead.title)}</a></h3>
          <p class="blog-lead-summary">{html.escape(lead.summary)}</p>
          <div class="post-card-foot">
            <div class="tag-row">{lead_tags}</div>
            <a class="read-link mono" href="{lead.href(base_path)}">{c['blog_section']['read_more']} →</a>
          </div>
        </article>"""

        for p in posts[1:5]:
            first_tag = f'<span class="tag mono">{html.escape(p.tags[0])}</span>' if p.tags else ""
            latest_feed_html.append(
                f"""<a class="blog-feed-row" href="{p.href(base_path)}">
                  <div class="blog-feed-meta mono small muted">
                    <time datetime="{p.date}">{format_date(p.date, lang)}</time>
                    {first_tag}
                  </div>
                  <div class="blog-feed-title">{html.escape(p.title)}</div>
                  <div class="blog-feed-summary small muted">{html.escape(p.summary)}</div>
                </a>"""
            )

    # Popular posts: ordered by `popular: 1..N` frontmatter (falls back to featured/latest)
    popular_posts = sorted(
        [p for p in posts if p.popular_rank is not None],
        key=lambda p: (p.popular_rank or 999, p.date),
    )
    if len(popular_posts) < 5:
        seen = {p.slug for p in popular_posts}
        for p in posts:
            if p.slug not in seen:
                popular_posts.append(p)
                seen.add(p.slug)
            if len(popular_posts) >= 5:
                break
    popular_posts = popular_posts[:5]

    popular_items_html = []
    for idx, p in enumerate(popular_posts, start=1):
        first_tag = f'<span class="tag mono">{html.escape(p.tags[0])}</span>' if p.tags else ""
        popular_items_html.append(
            f"""<a class="popular-item" href="{p.href(base_path)}">
              <span class="popular-rank mono">{idx:02d}</span>
              <div class="popular-body">
                <div class="popular-title">{html.escape(p.title)}</div>
                <div class="popular-meta mono small muted">
                  {first_tag}
                  <span>{format_date(p.date, lang)}</span>
                  <span>·</span>
                  <span>{p.doc.reading_minutes} {c['blog_page']['min_read']}</span>
                </div>
              </div>
            </a>"""
        )

    rss_href = with_base(f"{prefix}/rss.xml", base_path)

    cd_pillars_html = "".join(
        f"""<div class="device-pillar">
          <h3>{p['title']}</h3>
          <p>{p['body']}</p>
        </div>"""
        for p in c["call_devices"]["pillars"]
    )
    cd_checklist_html = "".join(
        f"""<li class="device-check-item">
          <span class="device-check-num mono">{item['num']}</span>
          <div>
            <div class="strong">{item['label']}</div>
            <div class="small muted">{item['detail']}</div>
          </div>
        </li>"""
        for item in c["call_devices"]["checklist"]
    )

    body = f"""
    <section class="hero">
      <div class="container">
        <div class="hero-badge mono">
          <span class="status-dot" aria-hidden="true"></span>
          {c['hero']['badge']}
        </div>
        <h1 class="hero-title">
          {c['hero']['title_line1']}<br>
          <span class="accent-text">{c['hero']['title_line2']}</span>
        </h1>
        <p class="hero-subtitle">{c['hero']['subtitle']}</p>
        <div class="hero-actions">
          <a href="#call-for-devices" class="btn btn-primary">{c['hero']['cta_devices']} →</a>
          <a href="#blog" class="btn btn-secondary">{c['hero']['cta_blog']}</a>
          <a href="#quickstart" class="btn btn-ghost">{c['hero']['cta_quickstart']}</a>
          <a href="{GITHUB_REPO}" target="_blank" rel="noopener noreferrer" class="btn btn-ghost">{c['hero']['cta_github']} ↗</a>
        </div>
        {hero_latest_html}
        <div class="metrics-strip">
          {hero_metrics_html}
        </div>
      </div>
    </section>

    <section class="section section-featured" id="call-for-devices">
      <div class="container">
        <div class="device-call-card">
          <div class="device-call-main">
            <div class="device-call-top">
              <span class="eyebrow mono">{c['call_devices']['eyebrow']}</span>
              <span class="device-pill mono"><span class="status-dot" aria-hidden="true"></span>{c['call_devices']['badge']}</span>
            </div>
            <h2>{c['call_devices']['title']}</h2>
            <p class="section-sub">{c['call_devices']['subtitle']}</p>

            <div class="device-pillars">
              {cd_pillars_html}
            </div>

            <div class="device-call-actions">
              <a href="{DEVICE_MAILTO_URL}" class="btn btn-primary">{c['call_devices']['cta_email']}</a>
              <a href="{with_base(f'{prefix}/hardwareground/handbook/', base_path)}" class="btn btn-secondary">{c['call_devices']['cta_handbook']} →</a>
              <a href="{DEVICE_ISSUE_URL}" target="_blank" rel="noopener noreferrer" class="btn btn-ghost">{c['call_devices']['cta_issue']} ↗</a>
            </div>
            <p class="small muted device-nda-note">{c['call_devices']['nda_note']}</p>
          </div>

          <aside class="device-call-aside">
            <div class="device-aside-title mono">{c['call_devices']['checklist_title']}</div>
            <ol class="device-checklist">
              {cd_checklist_html}
            </ol>
          </aside>
        </div>
      </div>
    </section>

    <section class="section" id="blog">
      <div class="container">
        <div class="section-head-row">
          <div>
            <div class="eyebrow mono">{c['blog_section']['eyebrow']}</div>
            <h2>{c['blog_section']['title']}</h2>
            <p class="section-sub">{c['blog_section']['subtitle']}</p>
          </div>
          <div class="blog-head-actions">
            <a href="{blog_href}" class="btn btn-primary">{c['blog_section']['view_all']} ({len(posts)}) →</a>
            <a href="{rss_href}" class="btn btn-secondary mono">RSS ↗</a>
          </div>
        </div>

        <div class="blog-hub">
          <div class="blog-hub-latest">
            <div class="blog-col-head mono">
              <span>{c['blog_section']['latest_heading']}</span>
              <a href="{blog_href}">{c['blog_section']['view_all']} →</a>
            </div>
            {lead_post_html}
            <div class="blog-feed">
              {''.join(latest_feed_html)}
            </div>
          </div>

          <aside class="popular-box" aria-label="{c['blog_section']['popular_heading']}">
            <div class="blog-col-head mono">
              <span><span class="hot-dot" aria-hidden="true"></span>{c['blog_section']['popular_heading']}</span>
              <span class="badge-hot">{c['blog_section']['hot_badge']}</span>
            </div>
            <div class="popular-list">
              {''.join(popular_items_html)}
            </div>
            <a href="{blog_href}" class="popular-more mono">{c['blog_section']['view_all']} ({len(posts)}) →</a>
          </aside>
        </div>
      </div>
    </section>

    <section class="section section-alt" id="benchmarks">
      <div class="container">
        <div class="section-head">
          <div class="eyebrow mono">{c['bounds']['eyebrow']}</div>
          <h2>{c['bounds']['title']}</h2>
          <p class="section-sub">{c['bounds']['subtitle']}</p>
        </div>

        <div class="tabs" data-tabs>
          <div class="tab-list" role="tablist">
            <button type="button" class="tab-btn is-active mono" role="tab" aria-selected="true" data-tab="agent">{c['bounds']['tab_agent']}</button>
            <button type="button" class="tab-btn mono" role="tab" aria-selected="false" data-tab="bounds">{c['bounds']['tab_bounds']}</button>
            <button type="button" class="tab-btn mono" role="tab" aria-selected="false" data-tab="peers">{c['bounds']['tab_peers']}</button>
            <button type="button" class="tab-btn mono" role="tab" aria-selected="false" data-tab="video">{c['bounds']['tab_video']}</button>
          </div>

          <div class="tab-panel is-active" data-panel="agent">
            <div class="panel-card">
              <p class="small muted" style="margin:0 0 16px;">{c['bounds']['agent_intro']}</p>
              <div class="table-wrap">
                <table class="table-wide">
                  <thead>
                    <tr>
                      <th>{c['bounds']['th_model']}</th>
                      <th class="num">{c['bounds']['th_agent_total']}</th>
                      <th class="num">{c['bounds']['th_agent_out']}</th>
                      <th class="num">{c['bounds']['th_agent_user']}</th>
                      <th>{c['bounds']['th_agent_peer']}</th>
                      <th class="num">{c['bounds']['th_agent_ratio_total']}</th>
                      <th class="num">{c['bounds']['th_agent_ratio_user']}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {''.join(agent_rows_html)}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="tab-panel" data-panel="bounds" hidden>
            <div class="panel-card">
              <div class="bound-legend mono small">
                <span><i class="swatch swatch-curr"></i>{c['bounds']['legend_curr']}</span>
                <span><i class="swatch swatch-prev"></i>{c['bounds']['legend_prev']}</span>
                <span><i class="swatch swatch-att"></i>{c['bounds']['legend_attainable']}</span>
                <span><i class="swatch swatch-theory"></i>{c['bounds']['legend_theory']}</span>
              </div>
              <div class="bounds-chart">
                {''.join(bounds_bars_html)}
              </div>
              <div class="table-wrap compact-top">
                <table>
                  <thead>
                    <tr>
                      <th>{c['bounds']['th_model']}</th>
                      <th class="num">{c['bounds']['th_prev']}</th>
                      <th class="num">{c['bounds']['th_curr']}</th>
                      <th class="num">{c['bounds']['th_delta']}</th>
                      <th class="num">{c['bounds']['th_attainable']}</th>
                      <th class="num">{c['bounds']['th_theory']}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {''.join(bounds_rows_html)}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div class="tab-panel" data-panel="peers" hidden>
            <div class="peers-grid">
              {''.join(peer_cards_html)}
            </div>
          </div>

          <div class="tab-panel" data-panel="video" hidden>
            <div class="panel-card video-panel">
              <h3>{c['bounds']['video_title']}</h3>
              <p class="muted">{c['bounds']['video_desc']}</p>
              <div class="video-stats-grid">
                {video_stats_html}
              </div>
              <a href="{GITHUB_REPO}/blob/main/models/mxh3/b200x8/PERFORMANCE-v2026.12.14.md" target="_blank" rel="noopener noreferrer" class="btn btn-secondary">
                {c['bounds']['video_link']} ↗
              </a>
            </div>
          </div>
        </div>

        <p class="footnote">{c['bounds']['method_note']}</p>
      </div>
    </section>

    <section class="section" id="architecture">
      <div class="container">
        <div class="section-head">
          <div class="eyebrow mono">{c['arch']['eyebrow']}</div>
          <h2>{c['arch']['title']}</h2>
          <p class="section-sub">{c['arch']['subtitle']}</p>
        </div>

        <div class="compare-grid">
          <div class="compare-card is-muted">
            <div class="compare-tag mono">{c['arch']['compare_bad_tag']}</div>
            <h3>{c['arch']['compare_bad_title']}</h3>
            <ul>{bad_points}</ul>
          </div>
          <div class="compare-card is-highlight">
            <div class="compare-tag mono">{c['arch']['compare_good_tag']}</div>
            <h3>{c['arch']['compare_good_title']}</h3>
            <ul>{good_points}</ul>
          </div>
        </div>

        <div class="arch-diagram">
          <div class="arch-diagram-title mono small muted">{c['arch']['layers_title']}</div>
          <div class="arch-layer arch-serving">
            <div class="arch-layer-head">
              <span class="mono strong">{c['arch']['serving_name']}</span>
              <span class="mono small accent-text">crates/ · devicefree CI gate</span>
            </div>
            <p class="small">{c['arch']['serving_items']}</p>
          </div>
          <div class="arch-connector mono small muted">
            <span>▼</span> Compile-time feature boundary (batch → step → tokens) <span>▼</span>
          </div>
          <div class="arch-devices">
            <div class="arch-device-box">
              <div class="mono strong">models/glm53/b200x8</div>
              <div class="small muted">Mega MoE · MTP · FP8</div>
            </div>
            <div class="arch-device-box">
              <div class="mono strong">models/dsv4/b200x8</div>
              <div class="small muted">1M Context · MTP · EP8</div>
            </div>
            <div class="arch-device-box">
              <div class="mono strong">models/dsv41f/b200x8</div>
              <div class="small muted">DSpark · Engram · Vision</div>
            </div>
            <div class="arch-device-box">
              <div class="mono strong">models/hy4/b200x8</div>
              <div class="small muted">Pooled Prefill · DFly2</div>
            </div>
            <div class="arch-device-box is-dashed">
              <div class="mono strong">models/&lt;m&gt;/&lt;your-hw&gt;</div>
              <div class="small muted">Vendor-native stack</div>
            </div>
          </div>
          <p class="small muted arch-caption">{c['arch']['device_name']}: {c['arch']['device_items']}</p>
        </div>

        <div class="sub-eyebrow mono">{c['arch']['walls_eyebrow']}</div>
        <div class="walls-grid">
          {walls_html}
        </div>
      </div>
    </section>

    <section class="section section-alt" id="models">
      <div class="container">
        <div class="section-head">
          <div class="eyebrow mono">{c['models']['eyebrow']}</div>
          <h2>{c['models']['title']}</h2>
          <p class="section-sub">{c['models']['subtitle']}</p>
        </div>
        <div class="panel-card no-pad">
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{c['models']['th_model']}</th>
                  <th>{c['models']['th_modality']}</th>
                  <th>{c['models']['th_layout']}</th>
                  <th>{c['models']['th_context']}</th>
                  <th>{c['models']['th_spec']}</th>
                  <th>{c['models']['th_links']}</th>
                </tr>
              </thead>
              <tbody>
                {''.join(models_rows_html)}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section class="section" id="quickstart">
      <div class="container">
        <div class="section-head">
          <div class="eyebrow mono">{c['quickstart']['eyebrow']}</div>
          <h2>{c['quickstart']['title']}</h2>
          <p class="section-sub">{c['quickstart']['subtitle']}</p>
        </div>

        <div class="code-block" data-lang="bash">
          <div class="code-header">
            <span class="code-lang">BASH · 8× NVIDIA B200</span>
            <button type="button" class="copy-btn" data-copy-code aria-label="Copy commands">Copy</button>
          </div>
          <pre><code><span class="tok-comment">{html.escape(c['quickstart']['code_comment_1'])}</span>
<span class="tok-cmd">./build.sh</span> <span class="tok-flag">--model</span> glm53 <span class="tok-flag">--hw</span> b200x8

<span class="tok-comment">{html.escape(c['quickstart']['code_comment_2'])}</span>
<span class="tok-cmd">./target/release/inferground</span> serve <span class="tok-flag">--model-path</span> /path/to/GLM-5.3 <span class="tok-flag">--port</span> 30000

<span class="tok-comment">{html.escape(c['quickstart']['code_comment_3'])}</span>
<span class="tok-cmd">curl</span> http://127.0.0.1:30000/v1/chat/completions \\
  <span class="tok-flag">-H</span> <span class="tok-str">'Content-Type: application/json'</span> \\
  <span class="tok-flag">-d</span> <span class="tok-str">'{{"model": "glm-5.3", "messages": [{{"role": "user", "content": "Hello"}}]}}'</span></code></pre>
        </div>

        <div class="chip-row">
          {qs_badges_html}
        </div>
      </div>
    </section>

    <section class="section section-alt">
      <div class="container">
        <div class="cta-banner">
          <div>
            <div class="eyebrow mono">{c['community']['eyebrow']}</div>
            <h2>{c['community']['title']}</h2>
            <p class="section-sub">{c['community']['subtitle']}</p>
          </div>
          <div class="cta-actions">
            <a href="#call-for-devices" class="btn btn-primary">{c['community']['cta_devices']} ↑</a>
            <a href="{GITHUB_REPO}/blob/main/CONTRIBUTING.md" target="_blank" rel="noopener noreferrer" class="btn btn-secondary">{c['community']['cta_contrib']} ↗</a>
            <a href="{DEVICE_MAILTO_URL}" class="btn btn-ghost mono">{c['community']['cta_email']}: {CONTACT_EMAIL}</a>
          </div>
        </div>
      </div>
    </section>
"""

    canonical_path = "/" if lang == "en" else "/zh/"
    return render_shell(
        lang=lang,
        title=c["site_title"],
        description=c["site_desc"],
        canonical_path=canonical_path,
        alt_path=alt_path,
        active_nav="home",
        body_html=body,
        base_path=base_path,
        base_url=base_url,
    )


def render_blog_index(lang: str, posts: List[Post], base_path: str = "", base_url: str = SITE_URL) -> str:
    c = COPY[lang]
    prefix = "/zh" if lang == "zh" else ""
    canonical_path = f"{prefix}/blog/"
    alt_path = "/zh/blog/" if lang == "en" else "/blog/"
    rss_href = with_base(f"{prefix}/rss.xml", base_path)

    all_tags = sorted({t for p in posts for t in p.tags})
    popular_count = sum(1 for p in posts if p.popular_rank is not None)
    tag_buttons = [
        f'<button type="button" class="filter-chip is-active mono" data-tag="all">{c["blog_page"]["all_tags"]} ({len(posts)})</button>',
    ]
    if popular_count:
        tag_buttons.append(
            f'<button type="button" class="filter-chip filter-chip-hot mono" data-tag="__popular__">{c["blog_section"]["popular_heading"]} ({popular_count})</button>'
        )
    for t in all_tags:
        cnt = sum(1 for p in posts if t in p.tags)
        tag_buttons.append(
            f'<button type="button" class="filter-chip mono" data-tag="{html.escape(t.lower())}">{html.escape(t)} ({cnt})</button>'
        )

    items_html = []
    for p in posts:
        tags_attr = ",".join(t.lower() for t in p.tags)
        if p.popular_rank is not None:
            tags_attr = (tags_attr + ",__popular__").strip(",")
        tags_html = "".join(f'<span class="tag mono">{html.escape(t)}</span>' for t in p.tags)
        hot_badge = f'<span class="badge-hot">{c["blog_section"]["hot_badge"]}</span>' if p.popular_rank is not None else ""
        search_blob = html.escape(f"{p.title} {p.summary} {' '.join(p.tags)}".lower())
        items_html.append(
            f"""<article class="blog-list-item" data-tags="{html.escape(tags_attr)}" data-search="{search_blob}">
              <div class="blog-list-date mono small muted">
                <time datetime="{p.date}">{format_date(p.date, lang)}</time>
                <div class="reading-time">{p.doc.reading_minutes} {c['blog_page']['min_read']}</div>
                {hot_badge}
              </div>
              <div class="blog-list-body">
                <h2><a href="{p.href(base_path)}">{html.escape(p.title)}</a></h2>
                <p>{html.escape(p.summary)}</p>
                <div class="post-card-foot">
                  <div class="tag-row">{tags_html}</div>
                  <a class="read-link mono" href="{p.href(base_path)}">{c['blog_section']['read_more']} →</a>
                </div>
              </div>
            </article>"""
        )

    body = f"""
    <section class="page-hero">
      <div class="container">
        <div class="eyebrow mono">INFERGROUND.ORG / BLOG</div>
        <div class="page-hero-row">
          <div>
            <h1>{c['blog_page']['heading']}</h1>
            <p class="section-sub">{c['blog_page']['subtitle']}</p>
          </div>
          <a href="{rss_href}" class="btn btn-secondary mono">RSS ↗</a>
        </div>

        <div class="blog-controls">
          <div class="filter-bar" role="group" aria-label="Filter by tag">
            {''.join(tag_buttons)}
          </div>
          <input type="search" id="blog-search" class="search-input mono" placeholder="{html.escape(c['blog_page']['search_placeholder'])}" aria-label="{html.escape(c['blog_page']['search_placeholder'])}">
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="blog-list" id="blog-list">
          {''.join(items_html)}
        </div>
        <p id="blog-empty" class="empty-state mono muted" hidden>{c['blog_page']['empty']}</p>
      </div>
    </section>
"""

    return render_shell(
        lang=lang,
        title=c["blog_page"]["title"],
        description=c["blog_page"]["subtitle"],
        canonical_path=canonical_path,
        alt_path=alt_path,
        active_nav="blog",
        body_html=body,
        base_path=base_path,
        base_url=base_url,
    )


def _inline_diagram_svgs(
    html_body: str, static_dir: Path, lang: str
) -> str:
    """Inline local /assets/diagrams/*.svg figures for crisp native vector zoom on mobile."""
    diagrams_dir = static_dir / "diagrams"
    if not diagrams_dir.exists():
        return html_body

    pattern = re.compile(
        r'<p><img\s+src="([^"]*/assets/diagrams/([A-Za-z0-9_.-]+\.svg))"\s+alt="([^"]*)"(?:\s+loading="lazy")?\s*/?></p>'
    )
    counter = [0]

    zoom_label = "放大清晰查看" if lang == "zh" else "Zoom Vector"
    raw_label = "原图 SVG ↗" if lang == "zh" else "Raw SVG ↗"
    hint_label = "点击图表放大 · 支持双指无损缩放" if lang == "zh" else "Tap to zoom · Lossless vector"

    def repl(m: re.Match[str]) -> str:
        src = m.group(1)
        fname = m.group(2)
        alt_escaped = m.group(3)
        svg_path = diagrams_dir / fname
        if not svg_path.exists():
            return m.group(0)

        idx = counter[0]
        counter[0] += 1
        prefix = f"igd{idx}"

        svg_raw = svg_path.read_text(encoding="utf-8").strip()
        # Strip XML prolog if present
        svg_raw = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg_raw)

        # Extract viewBox dimensions
        vb_m = re.search(r'viewBox="([^"]+)"', svg_raw)
        vb_w, vb_h = "920", "600"
        if vb_m:
            parts = vb_m.group(1).replace(",", " ").split()
            if len(parts) == 4:
                vb_w, vb_h = parts[2], parts[3]

        # Scope all internal IDs so multiple inline SVGs on one page never collide
        ids = set(re.findall(r'\bid="([^"]+)"', svg_raw))
        for old_id in sorted(ids, key=len, reverse=True):
            new_id = f"{prefix}-{old_id}"
            svg_raw = svg_raw.replace(f'id="{old_id}"', f'id="{new_id}"')
            svg_raw = svg_raw.replace(f"url(#{old_id})", f"url(#{new_id})")
            svg_raw = svg_raw.replace(f'href="#{old_id}"', f'href="#{new_id}"')

        def repl_labelledby(lm: re.Match[str]) -> str:
            toks = [f"{prefix}-{t}" if t in ids else t for t in lm.group(1).split()]
            return f'aria-labelledby="{" ".join(toks)}"'

        svg_raw = re.sub(r'aria-labelledby="([^"]+)"', repl_labelledby, svg_raw)

        # Scope SVG <style> classes (.sans / .mono) to this diagram root class
        def repl_style(sm: re.Match[str]) -> str:
            css = sm.group(1)
            css = re.sub(r"(?m)(^\s*)\.([A-Za-z_][\w-]*)\s*\{", rf"\1.{prefix} .\2 {{", css)
            return f"<style>{css}</style>"

        svg_raw = re.sub(r"<style>([\s\S]*?)</style>", repl_style, svg_raw)

        # Normalize root <svg> attributes: remove fixed px width/height, keep viewBox & add responsive class
        def repl_svg_open(om: re.Match[str]) -> str:
            attrs = om.group(1)
            attrs = re.sub(r'\s+(?:width|height)="[^"]*"', "", attrs)
            if 'preserveAspectRatio="' not in attrs:
                attrs += ' preserveAspectRatio="xMidYMid meet"'
            if 'class="' in attrs:
                attrs = re.sub(r'class="([^"]*)"', rf'class="\1 diagram-svg {prefix}"', attrs)
            else:
                attrs += f' class="diagram-svg {prefix}"'
            return f"<svg{attrs}>"

        svg_raw = re.sub(r"<svg([^>]*)>", repl_svg_open, svg_raw, count=1)

        return (
            f'<figure class="diagram-figure" data-diagram data-diagram-src="{src}" '
            f'data-vb-w="{vb_w}" data-vb-h="{vb_h}" data-diagram-title="{alt_escaped}">'
            f'<div class="diagram-stage" data-diagram-open role="button" tabindex="0" '
            f'aria-label="{zoom_label}: {alt_escaped}">'
            f"{svg_raw}"
            f"</div>"
            f'<figcaption class="diagram-bar">'
            f'<span class="diagram-caption">{alt_escaped}<span class="diagram-hint"> · {hint_label}</span></span>'
            f'<span class="diagram-actions">'
            f'<button type="button" class="diagram-btn" data-diagram-open>{zoom_label}</button>'
            f'<a class="diagram-btn diagram-btn-ghost" href="{src}" target="_blank" rel="noopener noreferrer">{raw_label}</a>'
            f"</span>"
            f"</figcaption>"
            f"</figure>"
        )

    return pattern.sub(repl, html_body)


def render_post(
    post: Post,
    all_posts_in_lang: List[Post],
    other_lang_posts: Dict[str, Post],
    base_path: str = "",
    base_url: str = SITE_URL,
) -> str:
    lang = post.lang
    c = COPY[lang]
    prefix = "/zh" if lang == "zh" else ""
    blog_href = with_base(f"{prefix}/blog/", base_path)

    # Resolve language switch target: exact translated post if present, else blog index
    other_prefix = "/zh" if lang == "en" else ""
    alt_post = None
    if post.translation and post.translation in other_lang_posts:
        alt_post = other_lang_posts[post.translation]
    elif post.slug in other_lang_posts:
        alt_post = other_lang_posts[post.slug]
    alt_path = alt_post.url if alt_post else f"{other_prefix}/blog/"

    if post.custom_html_path and post.custom_html_path.exists():
        raw_html = post.custom_html_path.read_text(encoding="utf-8")
        home_href = with_base(f"{prefix}/" if prefix else "/", base_path)
        alt_href = with_base(alt_path, base_path)
        assets_prefix = with_base("/assets", base_path)
        return (
            raw_html.replace("{{HOME_HREF}}", home_href)
            .replace("{{BLOG_HREF}}", blog_href)
            .replace("{{HANDBOOK_HREF}}", with_base(f"{prefix}/hardwareground/handbook/", base_path))
            .replace("{{ALT_HREF}}", alt_href)
            .replace("{{ASSETS_PREFIX}}", assets_prefix)
            .replace("{{CONTACT_EMAIL}}", CONTACT_EMAIL)
        )

    tags_html = "".join(f'<span class="tag mono">{html.escape(t)}</span>' for t in post.tags)
    alt_banner = ""
    if alt_post:
        alt_banner = f'<a class="alt-lang-pill mono" href="{alt_post.href(base_path)}">{c["blog_page"]["read_in_alt"]} →</a>'

    toc_html = ""
    if post.doc.toc:
        toc_links = "".join(
            f'<a href="#{item.slug}" class="toc-link toc-l{item.level}">{html.escape(item.text)}</a>'
            for item in post.doc.toc
        )
        toc_html = f"""
        <aside class="post-toc" aria-label="Table of contents">
          <div class="toc-title mono">{c['blog_page']['on_this_page']}</div>
          <nav class="toc-nav">{toc_links}</nav>
        </aside>"""

    # Previous / Next posts
    idx = next((i for i, p in enumerate(all_posts_in_lang) if p.slug == post.slug), -1)
    newer = all_posts_in_lang[idx - 1] if idx > 0 else None
    older = all_posts_in_lang[idx + 1] if 0 <= idx < len(all_posts_in_lang) - 1 else None

    nav_cards = []
    if newer:
        lbl = "Newer" if lang == "en" else "上一篇"
        nav_cards.append(
            f'<a class="post-nav-card" href="{newer.href(base_path)}"><span class="mono small muted">← {lbl}</span><span class="strong">{html.escape(newer.title)}</span></a>'
        )
    else:
        nav_cards.append("<div></div>")
    if older:
        lbl = "Older" if lang == "en" else "下一篇"
        nav_cards.append(
            f'<a class="post-nav-card is-right" href="{older.href(base_path)}"><span class="mono small muted">{lbl} →</span><span class="strong">{html.escape(older.title)}</span></a>'
        )

    rendered_post_html = _inline_diagram_svgs(post.doc.html, ROOT / "static", lang)

    body = f"""
    <article class="post-page">
      <header class="post-header">
        <div class="container post-header-inner">
          <div class="post-top-bar">
            <a href="{blog_href}" class="back-link mono">{c['blog_page']['back_to_blog']}</a>
            {alt_banner}
          </div>
          <h1 class="post-title">{html.escape(post.title)}</h1>
          <p class="post-summary">{html.escape(post.summary)}</p>
          <div class="post-meta mono small muted">
            <span>{c['blog_page']['published']}: <time datetime="{post.date}">{format_date(post.date, lang)}</time></span>
            <span>·</span>
            <span>{c['blog_page']['author']}: {html.escape(post.author)}</span>
            <span>·</span>
            <span>{post.doc.reading_minutes} {c['blog_page']['min_read']}</span>
          </div>
          <div class="tag-row">{tags_html}</div>
        </div>
      </header>

      <div class="container post-layout">
        <div class="prose">
          {rendered_post_html}
          <nav class="post-pager" aria-label="Post navigation">
            {''.join(nav_cards)}
          </nav>
        </div>
        {toc_html}
      </div>
    </article>
"""

    return render_shell(
        lang=lang,
        title=f"{post.title} — InferGround",
        description=post.summary or c["site_desc"],
        canonical_path=post.url,
        alt_path=alt_path,
        active_nav="blog",
        body_html=body,
        base_path=base_path,
        base_url=base_url,
        has_math=post.doc.has_math,
        og_type="article",
    )


def _handbook_chapter_url(lang: str, slug: str) -> str:
    prefix = "/zh" if lang == "zh" else ""
    if not slug:
        return f"{prefix}/hardwareground/handbook/"
    return f"{prefix}/hardwareground/handbook/{slug}/"


def _make_handbook_link_rewriter(lang: str, base_path: str):
    chapter_by_file = {ch["file"]: ch["slug"] for ch in HANDBOOK_CHAPTERS}
    other_lang = "zh" if lang == "en" else "en"

    def rewrite(raw_url: str) -> str:
        if raw_url.startswith(("http://", "https://", "mailto:", "#")):
            return raw_url

        path_part, frag = (raw_url.split("#", 1) + [""])[:2]
        frag_suffix = f"#{frag}" if frag else ""
        clean = path_part.lstrip("./")

        # Same-language chapter links (e.g. 01-foundations.md, README.md)
        if clean in chapter_by_file:
            return with_base(_handbook_chapter_url(lang, chapter_by_file[clean]), base_path) + frag_suffix

        # Cross-language links: EN uses ../<file>, ZH uses en/<file>
        if lang == "en" and path_part.startswith("../") and not path_part.startswith("../../"):
            fname = path_part[3:]
            if fname in chapter_by_file:
                return with_base(_handbook_chapter_url(other_lang, chapter_by_file[fname]), base_path) + frag_suffix
        if lang == "zh" and clean.startswith("en/"):
            fname = clean[3:]
            if fname in chapter_by_file:
                return with_base(_handbook_chapter_url(other_lang, chapter_by_file[fname]), base_path) + frag_suffix

        # Upstream HardwareGround repo links (relative to docs/handbook/en/ or docs/handbook/)
        base_parts = ["docs", "handbook", "en"] if lang == "en" else ["docs", "handbook"]
        parts = list(base_parts)
        for seg in path_part.split("/"):
            if seg in ("", "."):
                continue
            if seg == "..":
                if parts:
                    parts.pop()
            else:
                parts.append(seg)
        repo_rel = "/".join(parts)
        is_dir = path_part.endswith("/")
        mode = "tree" if is_dir else "blob"
        return f"{HARDWAREGROUND_REPO}/{mode}/main/{repo_rel}{frag_suffix}"

    return rewrite


def render_handbook_page(
    *,
    lang: str,
    chapter_idx: int,
    content_dir: Path,
    base_path: str = "",
    base_url: str = SITE_URL,
) -> str:
    c = COPY[lang]
    hc = c["handbook"]
    ch = HANDBOOK_CHAPTERS[chapter_idx]
    prefix = "/zh" if lang == "zh" else ""
    other_lang = "zh" if lang == "en" else "en"

    src_file = content_dir / "handbook" / lang / ch["file"]
    raw = src_file.read_text(encoding="utf-8")

    # Extract H1 as page title
    h1_m = re.search(r"^#\s+(.+)$", raw, re.M)
    page_title = h1_m.group(1).strip() if h1_m else (ch["short_en"] if lang == "en" else ch["short_zh"])

    doc = parse_markdown(
        raw,
        link_rewriter=_make_handbook_link_rewriter(lang, base_path),
        strip_first_h1=True,
    )

    canonical_path = _handbook_chapter_url(lang, ch["slug"])
    alt_path = _handbook_chapter_url(other_lang, ch["slug"])
    alt_href = with_base(alt_path, base_path)

    gh_rel = f"docs/handbook/en/{ch['file']}" if lang == "en" else f"docs/handbook/{ch['file']}"
    gh_src_url = f"{HARDWAREGROUND_REPO}/blob/main/{gh_rel}"
    gh_quickstart_url = f"{HARDWAREGROUND_REPO}/blob/main/docs/VENDOR_ONBOARDING.md"
    hg_intro_href = with_base(f"{prefix}/blog/hardwareground/", base_path)

    # Sidebar chapter list
    sidebar_items = []
    mobile_chips = []
    for idx, item in enumerate(HANDBOOK_CHAPTERS):
        label = item["short_en"] if lang == "en" else item["short_zh"]
        href = with_base(_handbook_chapter_url(lang, item["slug"]), base_path)
        active_cls = " is-active" if idx == chapter_idx else ""
        sidebar_items.append(
            f'<a href="{href}" class="docs-nav-link{active_cls}">'
            f'<span class="docs-nav-num mono">{item["num"]}</span>'
            f'<span>{html.escape(label)}</span>'
            f"</a>"
        )
        mobile_chips.append(
            f'<a href="{href}" class="docs-mobile-chip mono{active_cls}">{item["num"]} · {html.escape(label)}</a>'
        )

    # Right sticky TOC
    toc_html = ""
    if doc.toc:
        toc_links = "".join(
            f'<a href="#{item.slug}" class="toc-link toc-l{item.level}">{html.escape(item.text)}</a>'
            for item in doc.toc
        )
        toc_html = f"""
        <aside class="post-toc docs-toc" aria-label="Table of contents">
          <div class="toc-title mono">{hc['on_this_page']}</div>
          <nav class="toc-nav">{toc_links}</nav>
        </aside>"""

    # Prev / Next chapter pager
    prev_ch = HANDBOOK_CHAPTERS[chapter_idx - 1] if chapter_idx > 0 else None
    next_ch = HANDBOOK_CHAPTERS[chapter_idx + 1] if chapter_idx < len(HANDBOOK_CHAPTERS) - 1 else None
    nav_cards = []
    if prev_ch:
        lbl = prev_ch["short_en"] if lang == "en" else prev_ch["short_zh"]
        nav_cards.append(
            f'<a class="post-nav-card" href="{with_base(_handbook_chapter_url(lang, prev_ch["slug"]), base_path)}">'
            f'<span class="mono small muted">← {hc["prev_chapter"]}</span>'
            f'<span class="strong">{prev_ch["num"]} · {html.escape(lbl)}</span>'
            f"</a>"
        )
    else:
        nav_cards.append("<div></div>")
    if next_ch:
        lbl = next_ch["short_en"] if lang == "en" else next_ch["short_zh"]
        nav_cards.append(
            f'<a class="post-nav-card is-right" href="{with_base(_handbook_chapter_url(lang, next_ch["slug"]), base_path)}">'
            f'<span class="mono small muted">{hc["next_chapter"]} →</span>'
            f'<span class="strong">{next_ch["num"]} · {html.escape(lbl)}</span>'
            f"</a>"
        )

    body = f"""
    <div class="docs-header">
      <div class="container docs-header-inner">
        <div class="post-top-bar">
          <span class="eyebrow mono" style="margin:0;">{hc['eyebrow']} · {ch['num']}</span>
          <a class="alt-lang-pill mono" href="{alt_href}">{hc['read_in_alt']} →</a>
        </div>
        <h1 class="docs-title">{html.escape(page_title)}</h1>
        <div class="post-meta mono small muted">
          <span>{doc.reading_minutes} {hc['min_read']}</span>
          <span>·</span>
          <a href="{gh_src_url}" target="_blank" rel="noopener noreferrer">{hc['edit_source']} ↗</a>
        </div>
        <div class="docs-mobile-nav" aria-label="Handbook chapters">
          {''.join(mobile_chips)}
        </div>
      </div>
    </div>

    <div class="container docs-layout">
      <aside class="docs-sidebar" aria-label="Handbook navigation">
        <div class="docs-side-group">
          <div class="toc-title mono">{hc['sidebar_title']}</div>
          <nav class="docs-nav-list">
            {''.join(sidebar_items)}
          </nav>
        </div>
        <div class="docs-side-group docs-side-links">
          <div class="toc-title mono">{hc['resources_title']}</div>
          <a href="{hg_intro_href}" class="docs-ext-link">{hc['intro_link']} →</a>
          <a href="{gh_quickstart_url}" target="_blank" rel="noopener noreferrer" class="docs-ext-link">{hc['quickstart_link']} ↗</a>
          <a href="{HARDWAREGROUND_REPO}" target="_blank" rel="noopener noreferrer" class="docs-ext-link">{hc['repo_link']} ↗</a>
        </div>
      </aside>

      <article class="prose docs-content">
        {doc.html}
        <nav class="post-pager" aria-label="Chapter navigation">
          {''.join(nav_cards)}
        </nav>
      </article>

      {toc_html}
    </div>
"""

    return render_shell(
        lang=lang,
        title=f"{page_title} — HardwareGround Handbook · InferGround",
        description=hc["desc"],
        canonical_path=canonical_path,
        alt_path=alt_path,
        active_nav="handbook",
        body_html=body,
        base_path=base_path,
        base_url=base_url,
        has_math=doc.has_math,
        has_mermaid=doc.has_mermaid,
        og_type="article",
    )


def render_404(base_path: str = "", base_url: str = SITE_URL) -> str:
    c = COPY["en"]
    body = f"""
    <section class="not-found">
      <div class="container">
        <div class="eyebrow mono">ERROR 404</div>
        <h1>{c['not_found']['heading']}</h1>
        <p class="section-sub">{c['not_found']['body']}</p>
        <div class="hero-actions">
          <a href="{with_base('/', base_path)}" class="btn btn-primary">{c['not_found']['home_cta']}</a>
          <a href="{with_base('/blog/', base_path)}" class="btn btn-secondary">{c['not_found']['blog_cta']}</a>
          <a href="{with_base('/zh/', base_path)}" class="btn btn-ghost">中文首页</a>
        </div>
      </div>
    </section>
"""
    return render_shell(
        lang="en",
        title=c["not_found"]["title"],
        description=c["not_found"]["body"],
        canonical_path="/404.html",
        alt_path="/zh/",
        active_nav="",
        body_html=body,
        base_path=base_path,
        base_url=base_url,
    )


def render_rss(lang: str, posts: List[Post], base_url: str = SITE_URL) -> str:
    c = COPY[lang]
    prefix = "/zh" if lang == "zh" else ""
    self_url = f"{base_url}{prefix}/rss.xml"
    blog_url = f"{base_url}{prefix}/blog/"
    items = []
    for p in posts:
        cats = "".join(f"<category>{html.escape(t)}</category>" for t in p.tags)
        p_abs = p.abs_url(base_url)
        items.append(
            f"""    <item>
      <title>{html.escape(p.title)}</title>
      <link>{p_abs}</link>
      <guid isPermaLink="true">{p_abs}</guid>
      <pubDate>{rfc822_date(p.date)}</pubDate>
      <description>{html.escape(p.summary)}</description>
      {cats}
    </item>"""
        )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{html.escape(c['blog_page']['title'])}</title>
    <link>{blog_url}</link>
    <atom:link href="{self_url}" rel="self" type="application/rss+xml"/>
    <description>{html.escape(c['blog_page']['subtitle'])}</description>
    <language>{c['lang_code']}</language>
{chr(10).join(items)}
  </channel>
</rss>
"""


def render_sitemap(urls: List[str], base_url: str = SITE_URL) -> str:
    entries = "\n".join(
        f"  <url><loc>{base_url}{u}</loc></url>" for u in sorted(set(urls))
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{entries}
</urlset>
"""


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build(output_dir: Path, base_path: str = "", origin: str = "") -> None:
    content_dir = ROOT / "content"
    static_dir = ROOT / "static"

    norm_base = base_path.strip()
    if norm_base == "/":
        norm_base = ""
    elif norm_base:
        norm_base = "/" + norm_base.strip("/")

    norm_origin = (origin.strip().rstrip("/") if origin else SITE_URL)
    base_url = f"{norm_origin}{norm_base}"

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Copy static assets
    if static_dir.exists():
        shutil.copytree(static_dir, output_dir / "assets")

    en_posts = load_posts(content_dir, "en", norm_base)
    zh_posts = load_posts(content_dir, "zh", norm_base)
    en_map = {p.slug: p for p in en_posts}
    zh_map = {p.slug: p for p in zh_posts}

    sitemap_urls = ["/", "/zh/", "/blog/", "/zh/blog/"]

    # Homepages
    write_text(output_dir / "index.html", render_homepage("en", en_posts, norm_base, base_url))
    write_text(output_dir / "zh" / "index.html", render_homepage("zh", zh_posts, norm_base, base_url))

    # Blog indices
    write_text(output_dir / "blog" / "index.html", render_blog_index("en", en_posts, norm_base, base_url))
    write_text(output_dir / "zh" / "blog" / "index.html", render_blog_index("zh", zh_posts, norm_base, base_url))

    # Individual posts
    for p in en_posts:
        write_text(
            output_dir / "blog" / p.slug / "index.html",
            render_post(p, en_posts, zh_map, norm_base, base_url),
        )
        sitemap_urls.append(p.url)

    for p in zh_posts:
        write_text(
            output_dir / "zh" / "blog" / p.slug / "index.html",
            render_post(p, zh_posts, en_map, norm_base, base_url),
        )
        sitemap_urls.append(p.url)

    # HardwareGround Handbook (EN + ZH)
    handbook_count = 0
    for lang in ("en", "zh"):
        lang_hb_dir = content_dir / "handbook" / lang
        if not lang_hb_dir.exists():
            continue
        for idx, ch in enumerate(HANDBOOK_CHAPTERS):
            if not (lang_hb_dir / ch["file"]).exists():
                continue
            rel_out = Path("zh/hardwareground/handbook") if lang == "zh" else Path("hardwareground/handbook")
            if ch["slug"]:
                rel_out = rel_out / ch["slug"]
            write_text(
                output_dir / rel_out / "index.html",
                render_handbook_page(
                    lang=lang,
                    chapter_idx=idx,
                    content_dir=content_dir,
                    base_path=norm_base,
                    base_url=base_url,
                ),
            )
            sitemap_urls.append(_handbook_chapter_url(lang, ch["slug"]))
            handbook_count += 1
        # Keep lightweight redirect from legacy /handbook/ -> /hardwareground/handbook/
        target_href = with_base(_handbook_chapter_url(lang, ""), norm_base)
        legacy_dir = Path("zh/handbook") if lang == "zh" else Path("handbook")
        write_text(
            output_dir / legacy_dir / "index.html",
            f'<!DOCTYPE html><html lang="{COPY[lang]["lang_code"]}"><head><meta charset="utf-8">'
            f'<meta http-equiv="refresh" content="0; url={target_href}">'
            f'<link rel="canonical" href="{base_url}{_handbook_chapter_url(lang, "")}">'
            f'<title>Redirecting to HardwareGround Handbook</title></head>'
            f'<body><p>Redirecting to <a href="{target_href}">HardwareGround Handbook</a>...</p></body></html>\n',
        )

    # RSS feeds
    write_text(output_dir / "rss.xml", render_rss("en", en_posts, base_url))
    write_text(output_dir / "zh" / "rss.xml", render_rss("zh", zh_posts, base_url))

    # 404, .nojekyll, robots.txt, sitemap.xml (CNAME only when serving at custom root domain)
    write_text(output_dir / "404.html", render_404(norm_base, base_url))
    if not norm_base and "inferground.org" in norm_origin:
        write_text(output_dir / "CNAME", "inferground.org\n")
    write_text(output_dir / ".nojekyll", "")
    write_text(
        output_dir / "robots.txt",
        f"User-agent: *\nAllow: /\nSitemap: {base_url}/sitemap.xml\n",
    )
    write_text(output_dir / "sitemap.xml", render_sitemap(sitemap_urls, base_url))

    print(
        f"Built {base_url} -> {output_dir} "
        f"(base_path={norm_base!r}, {len(en_posts)} EN posts, {len(zh_posts)} ZH posts, {handbook_count} handbook pages, {len(sitemap_urls)} total pages)"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build inferground.org static site")
    parser.add_argument("--output", default=str(ROOT / "dist"), help="Output directory")
    parser.add_argument("--base-path", default="", help="Optional URL base path (e.g. /inferground.org)")
    parser.add_argument("--origin", default="", help="Optional site origin (e.g. https://inferground.github.io)")
    args = parser.parse_args()
    build(Path(args.output), base_path=args.base_path, origin=args.origin)


if __name__ == "__main__":
    main()

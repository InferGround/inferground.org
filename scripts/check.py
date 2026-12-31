#!/usr/bin/env python3
"""Verify built site integrity: required files, XML validity, and internal links."""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


class LinkInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if attr_map.get("id"):
            self.ids.add(attr_map["id"])
        for key in ("href", "src"):
            val = attr_map.get(key)
            if val:
                self.links.append(val)


def resolve_local_path(dist_dir: Path, link: str, base_path: str) -> Path | None:
    if link.startswith(("http://", "https://", "mailto:", "tel:", "javascript:")):
        return None
    clean = link.split("#", 1)[0].split("?", 1)[0]
    if not clean:
        return None
    if clean.startswith("/"):
        if base_path:
            if not (clean == base_path or clean.startswith(base_path + "/")):
                return dist_dir / "__missing_base_path__"
            clean = clean[len(base_path) :] or "/"
        rel = clean.lstrip("/")
        target = dist_dir / rel
        if target.is_dir():
            return target / "index.html"
        return target
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-path", default="")
    args = parser.parse_args()
    base_path = args.base_path.strip()
    if base_path == "/":
        base_path = ""
    elif base_path:
        base_path = "/" + base_path.strip("/")

    errors: list[str] = []

    required = [
        "index.html",
        "zh/index.html",
        "blog/index.html",
        "zh/blog/index.html",
        "hardwareground/handbook/index.html",
        "hardwareground/handbook/01-foundations/index.html",
        "hardwareground/handbook/02-models-architecture/index.html",
        "hardwareground/handbook/03-operators-reference/index.html",
        "hardwareground/handbook/04-abi-verification-and-debugging/index.html",
        "zh/hardwareground/handbook/index.html",
        "zh/hardwareground/handbook/01-foundations/index.html",
        "zh/hardwareground/handbook/02-models-architecture/index.html",
        "zh/hardwareground/handbook/03-operators-reference/index.html",
        "zh/hardwareground/handbook/04-abi-verification-and-debugging/index.html",
        "404.html",
        ".nojekyll",
        "rss.xml",
        "zh/rss.xml",
        "sitemap.xml",
        "robots.txt",
        "llms.txt",
        "assets/style.css",
        "assets/app.js",
        "assets/favicon.svg",
        "assets/og-card.svg",
    ]
    for rel in required:
        if not (DIST / rel).exists():
            errors.append(f"Missing required file: {rel}")

    if (DIST / "CNAME").exists():
        cname = (DIST / "CNAME").read_text(encoding="utf-8").strip()
        if cname != "inferground.org":
            errors.append(f"Unexpected CNAME content: {cname!r}")

    for xml_rel in ("rss.xml", "zh/rss.xml", "sitemap.xml"):
        p = DIST / xml_rel
        if p.exists():
            try:
                ET.fromstring(p.read_text(encoding="utf-8"))
            except ET.ParseError as exc:
                errors.append(f"Invalid XML in {xml_rel}: {exc}")

    html_files = sorted(DIST.rglob("*.html"))
    if len(html_files) < 8:
        errors.append(f"Expected at least 8 HTML files, found {len(html_files)}")

    for hf in html_files:
        text = hf.read_text(encoding="utf-8")
        if "\x00PH" in text:
            errors.append(f"Unreplaced placeholder token in {hf.relative_to(DIST)}")

        inspector = LinkInspector()
        inspector.feed(text)
        for link in inspector.links:
            if link.startswith("#"):
                anchor = link[1:]
                if anchor and anchor not in inspector.ids:
                    errors.append(
                        f"Broken same-page anchor #{anchor} in {hf.relative_to(DIST)}"
                    )
                continue
            target = resolve_local_path(DIST, link, base_path)
            if target is not None and not target.exists():
                errors.append(
                    f"Broken internal link {link!r} in {hf.relative_to(DIST)} (missing {target.relative_to(DIST)})"
                )

    if errors:
        print("FAILED site checks:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(
        f"PASSED: {len(html_files)} HTML pages, XML feeds/sitemap, and all internal links verified (base_path={base_path!r})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

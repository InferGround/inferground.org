"""Zero-dependency Markdown to HTML converter for inferground.org.

Supports:
- YAML-like frontmatter (title, date, author, tags, summary, translation, draft)
- Headings h1-h6 with stable anchor IDs and TOC extraction
- Fenced code blocks with language tags, copy button, and lightweight syntax highlighting
- Tables with column alignment
- Blockquotes and GitHub-style callouts (> [!NOTE], > [!IMPORTANT], > [!WARNING])
- Ordered and unordered lists (with nesting)
- Inline formatting: bold, italic, strikethrough, inline code, links, images
- Math preservation ($...$ and $$...$$) for optional KaTeX rendering
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple


@dataclass
class TocItem:
    level: int
    text: str
    slug: str


@dataclass
class ParsedDoc:
    meta: Dict[str, object]
    html: str
    toc: List[TocItem] = field(default_factory=list)
    word_count: int = 0
    reading_minutes: int = 1
    has_math: bool = False
    has_mermaid: bool = False


def parse_frontmatter(raw: str) -> Tuple[Dict[str, object], str]:
    raw = raw.lstrip("\ufeff")
    if not raw.startswith("---\n") and not raw.startswith("---\r\n"):
        return {}, raw

    lines = raw.splitlines()
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        return {}, raw

    meta: Dict[str, object] = {}
    for line in lines[1:end_idx]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            if not inner:
                meta[key] = []
            else:
                meta[key] = [
                    item.strip().strip('"').strip("'")
                    for item in inner.split(",")
                    if item.strip()
                ]
        elif val.lower() in ("true", "false"):
            meta[key] = val.lower() == "true"
        else:
            if (val.startswith('"') and val.endswith('"')) or (
                val.startswith("'") and val.endswith("'")
            ):
                val = val[1:-1]
            meta[key] = val

    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def slugify(text: str, used: Dict[str, int]) -> str:
    plain = re.sub(r"<[^>]+>", "", text)
    plain = re.sub(r"[`*_~]", "", plain).strip().lower()
    # Keep ASCII alphanumerics, CJK characters, hyphens and spaces
    slug = re.sub(r"[^\w\u4e00-\u9fff\s-]", "", plain)
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    if not slug:
        slug = "section"
    count = used.get(slug, 0)
    used[slug] = count + 1
    return slug if count == 0 else f"{slug}-{count + 1}"


def _highlight_code(code: str, lang: str) -> str:
    """Lightweight deterministic tokenizer for common systems languages."""
    escaped = html.escape(code)
    lang = (lang or "").lower().strip()
    if lang in ("", "text", "plain", "plaintext"):
        return escaped

    if lang in ("bash", "sh", "shell", "zsh"):
        out_lines = []
        for line in escaped.splitlines():
            stripped = line.lstrip()
            if stripped.startswith("#"):
                out_lines.append(f'<span class="tok-comment">{line}</span>')
                continue
            # Highlight flags and strings carefully
            line = re.sub(
                r"(&#x27;[^&#x27;]*&#x27;|&quot;[^&quot;]*&quot;)",
                r'<span class="tok-str">\1</span>',
                line,
            )
            line = re.sub(
                r"(^|\s)(--?[a-zA-Z0-9_-]+)",
                r'\1<span class="tok-flag">\2</span>',
                line,
            )
            line = re.sub(
                r"^(\s*)(\./[\w./-]+|curl|git|cargo|python3|docker|bash|pytest)\b",
                r'\1<span class="tok-cmd">\2</span>',
                line,
            )
            out_lines.append(line)
        return "\n".join(out_lines)

    if lang in ("toml", "ini"):
        out_lines = []
        for line in escaped.splitlines():
            stripped = line.lstrip()
            if stripped.startswith("#"):
                out_lines.append(f'<span class="tok-comment">{line}</span>')
            elif stripped.startswith("[") and stripped.endswith("]"):
                out_lines.append(f'<span class="tok-kw">{line}</span>')
            elif "=" in line:
                k, v = line.split("=", 1)
                v = re.sub(
                    r"(&quot;[^&quot;]*&quot;)",
                    r'<span class="tok-str">\1</span>',
                    v,
                )
                v = re.sub(
                    r"\b(true|false)\b",
                    r'<span class="tok-kw">\1</span>',
                    v,
                )
                v = re.sub(
                    r"\b(\d+(?:\.\d+)?)\b",
                    r'<span class="tok-num">\1</span>',
                    v,
                )
                out_lines.append(f'<span class="tok-key">{k}</span>={v}')
            else:
                out_lines.append(line)
        return "\n".join(out_lines)

    if lang in ("rust", "rs", "c", "cpp", "cuda", "cu"):
        out_lines = []
        kw_pattern = (
            r"\b(fn|pub|struct|enum|impl|trait|let|mut|const|match|if|else|for|while|return|"
            r"use|mod|where|async|await|unsafe|extern|type|self|Self|true|false|int|void|"
            r"__global__|__device__|float|double|size_t|uint32_t|uint64_t)\b"
        )
        for line in escaped.splitlines():
            if "//" in line:
                idx = line.index("//")
                code_part, comment_part = line[:idx], line[idx:]
                comment_html = f'<span class="tok-comment">{comment_part}</span>'
            else:
                code_part, comment_html = line, ""
            code_part = re.sub(
                r"(&quot;[^&quot;]*&quot;)",
                r'<span class="tok-str">\1</span>',
                code_part,
            )
            code_part = re.sub(kw_pattern, r'<span class="tok-kw">\1</span>', code_part)
            out_lines.append(code_part + comment_html)
        return "\n".join(out_lines)

    if lang in ("json",):
        escaped = re.sub(
            r"(&quot;[^&quot;]+&quot;)(\s*:)",
            r'<span class="tok-key">\1</span>\2',
            escaped,
        )
        escaped = re.sub(
            r"(:\s*)(&quot;[^&quot;]*&quot;)",
            r'\1<span class="tok-str">\2</span>',
            escaped,
        )
        escaped = re.sub(
            r"\b(true|false|null)\b", r'<span class="tok-kw">\1</span>', escaped
        )
        return escaped

    return escaped


def _render_inline(
    text: str,
    math_flag: List[bool],
    link_rewriter: Optional[Callable[[str], str]] = None,
) -> str:
    placeholders: List[str] = []

    def stash(html_fragment: str) -> str:
        idx = len(placeholders)
        placeholders.append(html_fragment)
        return f"\x00PH{idx}\x00"

    # Inline code first so nothing inside is processed
    def repl_code(m: re.Match[str]) -> str:
        return stash(f"<code>{html.escape(m.group(1))}</code>")

    text = re.sub(r"`([^`\n]+)`", repl_code, text)

    # Inline math $...$ (avoid matching prices like $100 followed by space/punctuation)
    def repl_math(m: re.Match[str]) -> str:
        math_flag[0] = True
        return stash(f'<span class="math-inline">${html.escape(m.group(1))}$</span>')

    text = re.sub(r"(?<!\\)\$(?!\s)([^$\n]+?)(?<!\s)\$", repl_math, text)

    # Escape HTML in remaining text
    text = html.escape(text)
    # Unescape escaped dollar \$
    text = text.replace(r"\$", "$")

    # Images ![alt](url)
    def repl_img(m: re.Match[str]) -> str:
        alt, url = m.group(1), m.group(2)
        if link_rewriter:
            url = link_rewriter(html.unescape(url))
        return stash(f'<img src="{html.escape(url, quote=True)}" alt="{alt}" loading="lazy">')

    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", repl_img, text)

    # Links [label](url)
    def repl_link(m: re.Match[str]) -> str:
        label, url = m.group(1), m.group(2)
        raw_url = html.unescape(url)
        if link_rewriter:
            raw_url = link_rewriter(raw_url)
        ext = raw_url.startswith("http://") or raw_url.startswith("https://")
        attrs = ' target="_blank" rel="noopener noreferrer"' if ext else ""
        return stash(f'<a href="{html.escape(raw_url, quote=True)}"{attrs}>{label}</a>')

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", repl_link, text)

    # Bold + Italic
    text = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)__([^_]+)__(?!\w)", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", text)

    # Restore placeholders (support nested link inside formatting)
    for _ in range(4):
        if "\x00PH" not in text:
            break
        text = re.sub(
            r"\x00PH(\d+)\x00", lambda m: placeholders[int(m.group(1))], text
        )

    return text


def _is_table_sep(line: str) -> bool:
    stripped = line.strip()
    if "|" not in stripped:
        return False
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    if not cells:
        return False
    return all(bool(re.match(r"^:?-{1,}:?$", c)) for c in cells)


def _split_table_row(line: str) -> List[str]:
    stripped = line.strip().strip("|")
    return [c.strip() for c in stripped.split("|")]


def _parse_alignments(sep_line: str) -> List[str]:
    cells = _split_table_row(sep_line)
    aligns: List[str] = []
    for c in cells:
        left = c.startswith(":")
        right = c.endswith(":")
        if left and right:
            aligns.append("center")
        elif right:
            aligns.append("right")
        else:
            aligns.append("left")
    return aligns


def _count_words(text: str) -> int:
    # Remove code fences for reading time estimate
    clean = re.sub(r"```[\s\S]*?```", " ", text)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", clean))
    latin = len(re.findall(r"[A-Za-z0-9_'-]+", clean))
    return cjk + latin


def parse_markdown(
    raw: str,
    link_rewriter: Optional[Callable[[str], str]] = None,
    strip_first_h1: bool = False,
) -> ParsedDoc:
    meta, body = parse_frontmatter(raw)
    lines = body.splitlines()
    out: List[str] = []
    toc: List[TocItem] = []
    used_slugs: Dict[str, int] = {}
    math_flag = [False]
    mermaid_flag = [False]
    stripped_h1 = False

    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Blank line
        if not stripped:
            i += 1
            continue

        # Fenced code block
        fence_m = re.match(r"^(`{3,}|~{3,})\s*([a-zA-Z0-9_+-]*)\s*$", stripped)
        if fence_m:
            fence = fence_m.group(1)
            lang = fence_m.group(2)
            i += 1
            code_lines: List[str] = []
            while i < n and not lines[i].strip().startswith(fence):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            code_str = "\n".join(code_lines)
            if lang.lower() == "mermaid":
                mermaid_flag[0] = True
                out.append(
                    f'<div class="mermaid-wrap"><pre class="mermaid">{html.escape(code_str)}</pre></div>'
                )
            else:
                lang_label = lang.upper() if lang else "CODE"
                highlighted = _highlight_code(code_str, lang)
                out.append(
                    f'<div class="code-block" data-lang="{html.escape(lang or "text")}">'
                    f'<div class="code-header">'
                    f'<span class="code-lang">{html.escape(lang_label)}</span>'
                    f'<button type="button" class="copy-btn" data-copy-code aria-label="Copy code">Copy</button>'
                    f"</div>"
                    f'<pre><code>{highlighted}</code></pre>'
                    f"</div>"
                )
            continue

        # Display math block $$...$$
        if stripped.startswith("$$"):
            math_flag[0] = True
            if stripped.endswith("$$") and len(stripped) > 4:
                expr = stripped[2:-2].strip()
                out.append(f'<div class="math-block">$${html.escape(expr)}$$</div>')
                i += 1
                continue
            i += 1
            math_lines = []
            while i < n and not lines[i].strip().startswith("$$"):
                math_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            out.append(
                f'<div class="math-block">$${html.escape(chr(10).join(math_lines))}$$</div>'
            )
            continue

        # Horizontal rule
        if re.match(r"^(\*{3,}|-{3,}|_{3,})$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Heading
        h_m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if h_m:
            level = len(h_m.group(1))
            raw_text = h_m.group(2).strip()
            if level == 1 and strip_first_h1 and not stripped_h1:
                stripped_h1 = True
                i += 1
                continue
            slug = slugify(raw_text, used_slugs)
            rendered = _render_inline(raw_text, math_flag, link_rewriter)
            if level in (2, 3):
                plain_title = re.sub(r"<[^>]+>", "", rendered)
                toc.append(TocItem(level=level, text=plain_title, slug=slug))
            out.append(
                f'<h{level} id="{slug}">'
                f'{rendered}'
                f'<a class="heading-anchor" href="#{slug}" aria-label="Permalink">#</a>'
                f"</h{level}>"
            )
            i += 1
            continue

        # Blockquote / Callout
        if stripped.startswith(">"):
            bq_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            callout_kind = None
            if bq_lines:
                c_m = re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.*)$", bq_lines[0].strip())
                if c_m:
                    callout_kind = c_m.group(1).lower()
                    first_rest = c_m.group(2).strip()
                    bq_lines = ([first_rest] if first_rest else []) + bq_lines[1:]
            inner_doc = parse_markdown("\n".join(bq_lines), link_rewriter=link_rewriter)
            if inner_doc.has_math:
                math_flag[0] = True
            if inner_doc.has_mermaid:
                mermaid_flag[0] = True
            if callout_kind:
                label = callout_kind.upper()
                out.append(
                    f'<aside class="callout callout-{callout_kind}">'
                    f'<div class="callout-title">{label}</div>'
                    f'<div class="callout-body">{inner_doc.html}</div>'
                    f"</aside>"
                )
            else:
                out.append(f"<blockquote>{inner_doc.html}</blockquote>")
            continue

        # Table
        if "|" in line and i + 1 < n and _is_table_sep(lines[i + 1]):
            headers = _split_table_row(line)
            aligns = _parse_alignments(lines[i + 1])
            i += 2
            rows: List[List[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(_split_table_row(lines[i]))
                i += 1
            th_cells = []
            for idx, h in enumerate(headers):
                align = aligns[idx] if idx < len(aligns) else "left"
                cls = f' class="num"' if align == "right" else ""
                th_cells.append(f"<th{cls}>{_render_inline(h, math_flag, link_rewriter)}</th>")
            tr_rows = []
            for row in rows:
                tds = []
                for idx, cell in enumerate(row):
                    align = aligns[idx] if idx < len(aligns) else "left"
                    cls = f' class="num"' if align == "right" else ""
                    tds.append(f"<td{cls}>{_render_inline(cell, math_flag, link_rewriter)}</td>")
                tr_rows.append(f"<tr>{''.join(tds)}</tr>")
            table_cls = ' class="table-wide"' if len(headers) >= 5 else ""
            out.append(
                f'<div class="table-wrap"><table{table_cls}>'
                f"<thead><tr>{''.join(th_cells)}</tr></thead>"
                f"<tbody>{''.join(tr_rows)}</tbody>"
                "</table></div>"
            )
            continue

        # Unordered or Ordered list (supports nested sub-lists)
        ul_m = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        ol_m = re.match(r"^(\s*)\d+\.\s+(.*)$", line)
        if ul_m or ol_m:
            is_ordered = bool(ol_m)
            tag = "ol" if is_ordered else "ul"
            base_indent = len((ol_m or ul_m).group(1))
            items: List[str] = []
            while i < n:
                cur = lines[i]
                if not cur.strip():
                    if i + 1 < n and (
                        re.match(r"^\s*[-*+]\s+", lines[i + 1])
                        or re.match(r"^\s*\d+\.\s+", lines[i + 1])
                    ):
                        i += 1
                        continue
                    break
                m = (
                    re.match(r"^(\s*)\d+\.\s+(.*)$", cur)
                    if is_ordered
                    else re.match(r"^(\s*)[-*+]\s+(.*)$", cur)
                )
                if m and len(m.group(1)) == base_indent:
                    item_text_lines = [m.group(2)]
                    sub_block_lines: List[str] = []
                    i += 1
                    while i < n:
                        nxt = lines[i]
                        if not nxt.strip():
                            break
                        nxt_list = re.match(r"^(\s*)([-*+]|\d+\.)\s+", nxt)
                        if nxt_list and len(nxt_list.group(1)) <= base_indent:
                            break
                        if nxt.startswith(" " * (base_indent + 2)) or nxt.startswith("\t"):
                            if nxt_list or sub_block_lines:
                                # Dedent by base_indent + 2 for recursive nested list parsing
                                sub_block_lines.append(
                                    nxt[base_indent + 2 :] if nxt.startswith(" " * (base_indent + 2)) else nxt.lstrip("\t")
                                )
                            else:
                                item_text_lines.append(nxt.strip())
                            i += 1
                        else:
                            break
                    rendered_item = _render_inline(" ".join(item_text_lines), math_flag, link_rewriter)
                    if sub_block_lines:
                        sub_doc = parse_markdown("\n".join(sub_block_lines), link_rewriter=link_rewriter)
                        if sub_doc.has_math:
                            math_flag[0] = True
                        if sub_doc.has_mermaid:
                            mermaid_flag[0] = True
                        rendered_item += sub_doc.html
                    items.append(f"<li>{rendered_item}</li>")
                else:
                    break
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue

        # Paragraph (collect contiguous lines until blank or block start)
        para_lines = [line.strip()]
        i += 1
        while i < n:
            nxt = lines[i]
            nxt_s = nxt.strip()
            if not nxt_s:
                break
            if (
                re.match(r"^(#{1,6}\s|```|~~~|\$\$|>|[-*+]\s|\d+\.\s)", nxt_s)
                or re.match(r"^(\*{3,}|-{3,}|_{3,})$", nxt_s)
                or ("|" in nxt and i + 1 < n and _is_table_sep(lines[i + 1]))
            ):
                break
            para_lines.append(nxt_s)
            i += 1
        out.append(f"<p>{_render_inline(' '.join(para_lines), math_flag, link_rewriter)}</p>")

    word_count = _count_words(body)
    reading_minutes = max(1, round(word_count / 260))

    return ParsedDoc(
        meta=meta,
        html="\n".join(out),
        toc=toc,
        word_count=word_count,
        reading_minutes=reading_minutes,
        has_math=math_flag[0],
        has_mermaid=mermaid_flag[0],
    )

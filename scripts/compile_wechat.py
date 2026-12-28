#!/usr/bin/env python3
"""Deterministic WeChat HTML Compiler (v2.1 · Refined Minimalist Tech Column).

Single Source of Truth: article.md + metadata.json + config/brand.yaml -> article.html
Guarantees by construction:
- ZERO <div>, ZERO <style>, ZERO class=, ZERO DOCTYPE, ZERO HTML comments
- ZERO flex / grid / gradient, ZERO <ul> / <li>
- Centered Chinese editorial headers for Summary & Checklist cards (no English clutter)
- WeChat-proof dark terminal code blocks (&nbsp; indentation + <br /> line breaks + JSON highlight)
- Clean, uniform-typography Brand & Follow card (supports QR image auto-upload & optional mp-common-profile)
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    BRAND_CONFIG_PATH,
    PROJECT_ROOT,
    count_prose_chars,
    load_brand_config,
    load_metadata,
)


def split_bold_lead(line: str) -> tuple[str | None, str]:
    """Split '- **标题**：正文' or '**标题**: 正文' into (title, body)."""
    m = re.match(r"^\*\*([^*]+)\*\*\s*[：:]\s*(.+)$", line.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, line.strip()


def render_inline(text: str, c: dict[str, str], font_mono: str) -> str:
    """Escape HTML and render inline code, bold, italic, and links safely."""
    placeholders: list[str] = []
    inline_bg = c.get("code_inline_bg", "#f1f5f9")
    inline_ink = c.get("code_inline_ink", "#0f172a")

    def stash(snippet: str) -> str:
        idx = len(placeholders)
        placeholders.append(snippet)
        return f"\x00PH{idx}\x00"

    # 1. Inline code
    def repl_code(m: re.Match[str]) -> str:
        code = html.escape(m.group(1))
        return stash(
            f'<code style="font-family:{font_mono};font-size:13.5px;'
            f'background-color:{inline_bg};color:{inline_ink};'
            f'padding:2px 6px;border-radius:3px;word-break:break-all;">{code}</code>'
        )

    text = re.sub(r"`([^`]+)`", repl_code, text)

    # 2. Links [label](url)
    def repl_link(m: re.Match[str]) -> str:
        label = html.escape(m.group(1))
        url = html.escape(m.group(2))
        return stash(
            f'<span style="color:{c["accent"]};font-weight:500;">{label}</span>'
            f'<span style="color:{c["ink_muted"]};font-size:12px;word-break:break-all;"> ({url})</span>'
        )

    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", repl_link, text)

    escaped = html.escape(text)

    # 3. Bold **text**
    escaped = re.sub(
        r"\*\*([^*]+)\*\*",
        lambda m: f'<strong style="color:{c["ink_heading"]};font-weight:700;">{m.group(1)}</strong>',
        escaped,
    )
    # 4. Italic *text*
    escaped = re.sub(
        r"(?<!\*)\*([^*]+)\*(?!\*)",
        lambda m: f'<em style="color:{c["ink_secondary"]};font-style:italic;">{m.group(1)}</em>',
        escaped,
    )

    for idx, snippet in enumerate(placeholders):
        escaped = escaped.replace(f"\x00PH{idx}\x00", snippet)
    return escaped


def _render_card_header(title: str, c: dict[str, str]) -> str:
    """Clean centered Chinese card title with subtle short cobalt underline."""
    return (
        f'<p style="margin:0 0 8px 0;text-align:center;font-size:15.5px;font-weight:700;'
        f'letter-spacing:0.08em;color:{c["ink_heading"]};">{html.escape(title)}</p>'
        f'<section style="width:28px;margin:0 auto 16px auto;border-top:2px solid {c["accent"]};"></section>'
    )


def render_tldr(
    lines: list[str],
    c: dict[str, str],
    font_mono: str,
    title: str = "30 秒速览",
) -> str:
    """Centered summary card with crisp 2-level item hierarchy and zero clutter dots."""
    raw_items = [re.sub(r"^[-*]\s+", "", ln.strip()) for ln in lines if ln.strip()]
    blocks: list[str] = []
    for idx, item in enumerate(raw_items):
        lead, body = split_bold_lead(item)
        is_last = idx == len(raw_items) - 1
        border_css = "" if is_last else f'border-bottom:1px solid {c["border"]};padding-bottom:12px;margin-bottom:12px;'
        if lead:
            blocks.append(
                f'<section style="{border_css}">'
                f'<p style="margin:0 0 5px 0;font-size:13.5px;font-weight:700;'
                f'letter-spacing:0.04em;color:{c["accent"]};">{html.escape(lead)}</p>'
                f'<p style="margin:0;font-size:14.5px;line-height:1.78;color:{c["ink_primary"]};">'
                f'{render_inline(body, c, font_mono)}</p></section>'
            )
        else:
            blocks.append(
                f'<section style="{border_css}">'
                f'<p style="margin:0;font-size:14.5px;line-height:1.78;color:{c["ink_primary"]};">'
                f'{render_inline(body, c, font_mono)}</p></section>'
            )

    return (
        f'<section style="margin:22px 0 28px 0;padding:20px 18px;'
        f'background-color:{c["surface"]};border:1px solid {c["border"]};'
        f'border-radius:8px;">'
        f'{_render_card_header(title, c)}'
        f'{"".join(blocks)}</section>'
    )


def render_takeaways(
    lines: list[str],
    c: dict[str, str],
    font_mono: str,
    title: str = "这件事跟你有什么关系",
) -> str:
    """Centered editorial takeaways card for AI news / trend analysis articles."""
    raw_items = [re.sub(r"^(?:[-*]|\d+\.)\s+", "", ln.strip()) for ln in lines if ln.strip()]
    blocks: list[str] = []
    for idx, item in enumerate(raw_items, 1):
        lead, body = split_bold_lead(item)
        is_last = idx == len(raw_items)
        border_css = "" if is_last else f'border-bottom:1px solid {c["border"]};padding-bottom:14px;margin-bottom:14px;'
        if lead:
            blocks.append(
                f'<section style="{border_css}">'
                f'<p style="margin:0 0 6px 0;font-size:14.5px;line-height:1.5;font-weight:700;'
                f'color:{c["accent"]};">{html.escape(lead)}</p>'
                f'<p style="margin:0;font-size:14.5px;line-height:1.8;color:{c["ink_primary"]};">'
                f'{render_inline(body, c, font_mono)}</p></section>'
            )
        else:
            blocks.append(
                f'<section style="{border_css}">'
                f'<p style="margin:0;font-size:14.5px;line-height:1.8;color:{c["ink_primary"]};">'
                f'{render_inline(body, c, font_mono)}</p></section>'
            )

    return (
        f'<section style="margin:26px 0;padding:20px 18px;'
        f'background-color:{c["surface"]};border:1px solid {c["border"]};border-radius:8px;">'
        f'{_render_card_header(title, c)}'
        f'{"".join(blocks)}</section>'
    )


def render_alert(
    lines: list[str],
    c: dict[str, str],
    font_mono: str,
    title: str = "高危现场",
) -> str:
    paras: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        paras.append(
            f'<p style="margin:0 0 8px 0;font-size:14.5px;line-height:1.8;color:{c["ink_primary"]};">'
            f'{render_inline(line, c, font_mono)}</p>'
        )
    if paras:
        paras[-1] = paras[-1].replace("margin:0 0 8px 0;", "margin:0;")
    return (
        f'<section style="margin:22px 0;padding:15px 16px;'
        f'background-color:{c["alert_bg"]};border-left:3px solid {c["alert_accent"]};'
        f'border-radius:0 6px 6px 0;">'
        f'<p style="margin:0 0 8px 0;font-size:12.5px;'
        f'font-weight:700;letter-spacing:0.06em;color:{c["alert_accent"]};">{html.escape(title)}</p>'
        f'{"".join(paras)}</section>'
    )


def render_checklist(
    lines: list[str],
    c: dict[str, str],
    font_mono: str,
    title: str = "立刻能做的排查动作",
) -> str:
    """Centered action checklist card with clean 2-level step hierarchy."""
    raw_items = [re.sub(r"^(?:[-*]|\d+\.)\s+", "", ln.strip()) for ln in lines if ln.strip()]
    blocks: list[str] = []
    for idx, item in enumerate(raw_items, 1):
        lead, body = split_bold_lead(item)
        is_last = idx == len(raw_items)
        border_css = "" if is_last else f'border-bottom:1px solid {c["border"]};padding-bottom:14px;margin-bottom:14px;'
        badge = (
            f'<span style="font-family:{font_mono};font-size:12px;font-weight:700;'
            f'color:#ffffff;background-color:{c["accent"]};'
            f'padding:1px 7px;border-radius:3px;margin-right:8px;">{idx:02d}</span>'
        )
        if lead:
            blocks.append(
                f'<section style="{border_css}">'
                f'<p style="margin:0 0 6px 0;font-size:15px;line-height:1.5;font-weight:700;'
                f'color:{c["ink_heading"]};">{badge}{html.escape(lead)}</p>'
                f'<p style="margin:0;font-size:14.5px;line-height:1.8;color:{c["ink_secondary"]};">'
                f'{render_inline(body, c, font_mono)}</p></section>'
            )
        else:
            blocks.append(
                f'<section style="{border_css}">'
                f'<p style="margin:0;font-size:14.5px;line-height:1.8;color:{c["ink_primary"]};">'
                f'{badge}{render_inline(body, c, font_mono)}</p></section>'
            )

    return (
        f'<section style="margin:26px 0;padding:20px 18px;'
        f'background-color:{c["surface"]};border:1px solid {c["border"]};border-radius:8px;">'
        f'{_render_card_header(title, c)}'
        f'{"".join(blocks)}</section>'
    )


def _highlight_code_line(raw_line: str, lang: str) -> str:
    """Preserve exact indentation via &nbsp; and add clean dark-theme syntax coloring."""
    m = re.match(r"^( +)", raw_line)
    indent_html = "&nbsp;" * len(m.group(1)) if m else ""
    rest = raw_line[len(m.group(1)) :] if m else raw_line

    if not rest:
        return "&nbsp;"

    if lang.lower() == "json":
        # Highlight key: value lines cleanly
        kv = re.match(r'^("[^"]+")(\s*:\s*)(.*)$', rest)
        if kv:
            key_html = f'<span style="color:#93c5fd;">{html.escape(kv.group(1))}</span>'
            colon_html = f'<span style="color:#9ca3af;">{html.escape(kv.group(2)).replace(" ", "&nbsp;")}</span>'
            val_part = kv.group(3)
            val_html = _highlight_json_value(val_part)
            return f"{indent_html}{key_html}{colon_html}{val_html}"
        return f"{indent_html}{_highlight_json_value(rest)}"

    # Generic dark-theme code: preserve internal multi-spaces cleanly
    escaped = html.escape(rest).replace("  ", "&nbsp;&nbsp;")
    return f'{indent_html}<span style="color:#f3f4f6;">{escaped}</span>'


def _highlight_json_value(val: str) -> str:
    """Color JSON string literals, numbers, booleans, and structural brackets."""
    token_re = re.compile(r'("[^"]*")|(\b(?:true|false|null|-?\d+(?:\.\d+)?)\b)|([{}\[\],])')
    out: list[str] = []
    pos = 0
    for m in token_re.finditer(val):
        if m.start() > pos:
            out.append(html.escape(val[pos : m.start()]).replace(" ", "&nbsp;"))
        if m.group(1) is not None:
            out.append(f'<span style="color:#86efac;">{html.escape(m.group(1))}</span>')
        elif m.group(2) is not None:
            out.append(f'<span style="color:#fcd34d;">{html.escape(m.group(2))}</span>')
        else:
            out.append(f'<span style="color:#cbd5e1;">{html.escape(m.group(3))}</span>')
        pos = m.end()
    if pos < len(val):
        out.append(html.escape(val[pos:]).replace(" ", "&nbsp;"))
    return "".join(out)


def render_code_block(lang: str, code_lines: list[str], c: dict[str, str], font_mono: str) -> str:
    """Dark terminal code block with macOS 3-dot header and WeChat-proof &nbsp;/<br /> layout."""
    code_bg = c.get("code_bg", "#111827")
    code_bar = c.get("code_bar", "#1f2937")
    code_ink = c.get("code_ink", "#f3f4f6")
    label = html.escape(lang.strip().upper()) if lang.strip() else "CODE"

    rendered_lines = [_highlight_code_line(ln, lang) for ln in code_lines]
    body_html = "<br />".join(rendered_lines)

    header = (
        f'<p style="margin:0;padding:8px 14px;background-color:{code_bar};'
        f'border-bottom:1px solid #374151;line-height:1.4;">'
        f'<span style="color:#ef4444;font-size:11px;margin-right:5px;">●</span>'
        f'<span style="color:#f59e0b;font-size:11px;margin-right:5px;">●</span>'
        f'<span style="color:#22c55e;font-size:11px;margin-right:10px;">●</span>'
        f'<span style="font-family:{font_mono};font-size:11px;font-weight:700;'
        f'letter-spacing:0.08em;color:#9ca3af;">{label}</span></p>'
    )
    return (
        f'<section style="margin:22px 0;background-color:{code_bg};'
        f'border-radius:8px;overflow:hidden;">'
        f"{header}"
        f'<section style="padding:14px 16px;overflow-x:auto;">'
        f'<p style="margin:0;font-family:{font_mono};font-size:13px;line-height:1.75;'
        f'color:{code_ink};white-space:nowrap;">{body_html}</p>'
        f"</section></section>"
    )


def render_table(table_lines: list[str], c: dict[str, str], font_mono: str) -> str:
    rows = []
    for idx, line in enumerate(table_lines):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if idx == 1 and all(re.match(r"^:?-{2,}:?$", cell) for cell in cells):
            continue
        rows.append(cells)
    if not rows:
        return ""
    header = rows[0]
    body_rows = rows[1:]
    thead = (
        "<tr>"
        + "".join(
            f'<th style="text-align:left;padding:9px 10px;background-color:{c["surface"]};'
            f'border-bottom:1.5px solid {c["ink_heading"]};font-size:13.5px;'
            f'font-weight:700;color:{c["ink_heading"]};">{render_inline(cell, c, font_mono)}</th>'
            for cell in header
        )
        + "</tr>"
    )
    tbody_parts = []
    for r in body_rows:
        tds = "".join(
            f'<td style="text-align:left;padding:9px 10px;border-bottom:1px solid {c["border"]};'
            f'font-size:13.5px;line-height:1.6;color:{c["ink_primary"]};vertical-align:top;">'
            f'{render_inline(cell, c, font_mono)}</td>'
            for cell in r
        )
        tbody_parts.append(f"<tr>{tds}</tr>")
    return (
        f'<section style="margin:22px 0;overflow-x:auto;">'
        f'<table style="width:100%;border-collapse:collapse;border-spacing:0;">'
        f"<thead>{thead}</thead><tbody>{''.join(tbody_parts)}</tbody></table></section>"
    )


def render_h2(title: str, sec_num: int, c: dict[str, str], font_mono: str) -> str:
    num_str = f"{sec_num:02d}"
    clean_title = html.escape(title.replace("`", ""))
    return (
        f'<section style="margin:36px 0 16px 0;padding-top:16px;border-top:1px solid {c["border"]};">'
        f'<p style="margin:0 0 6px 0;font-family:{font_mono};font-size:12px;'
        f'font-weight:700;letter-spacing:0.12em;color:{c["accent"]};">SECTION {num_str}</p>'
        f'<h2 style="margin:0;font-size:18.5px;line-height:1.4;font-weight:700;'
        f'color:{c["ink_heading"]};letter-spacing:0.01em;">{clean_title}</h2></section>'
    )


def render_references_section(lines: list[str], c: dict[str, str], font_mono: str) -> str:
    items = []
    idx = 0
    for raw in lines:
        ln = raw.strip()
        if not ln:
            continue
        ln = re.sub(r"^(?:[-*]|\d+\.)\s+", "", ln)
        idx += 1
        items.append(
            f'<p style="margin:0 0 6px 0;font-size:12.5px;line-height:1.65;color:{c["ink_muted"]};word-break:break-all;">'
            f'<span style="font-family:{font_mono};color:{c["ink_secondary"]};margin-right:6px;">[{idx}]</span>'
            f'{render_inline(ln, c, font_mono)}</p>'
        )
    return (
        f'<section style="margin:28px 0 24px 0;padding-top:16px;border-top:1px solid {c["border"]};">'
        f'<p style="margin:0 0 10px 0;font-size:12.5px;'
        f'font-weight:700;letter-spacing:0.06em;color:{c["ink_muted"]};">参考信源</p>'
        f'{"".join(items)}</section>'
    )


def render_brand_card(brand: dict[str, Any], c: dict[str, str]) -> str:
    """Clean, magazine-grade author card + native clickable WeChat <mp-common-profile> card."""
    name = html.escape(str(brand.get("name", "")).strip())
    tagline = html.escape(str(brand.get("tagline", "")).strip())
    cadence = html.escape(str(brand.get("cadence", "")).strip())
    profile = brand.get("profile_card") or {}

    profile_html = ""
    if isinstance(profile, dict) and profile.get("enabled") and profile.get("data_id"):
        p_id = html.escape(str(profile["data_id"]).strip())
        p_nick = html.escape(str(profile.get("nickname") or name).strip())
        p_alias = html.escape(str(profile.get("alias") or brand.get("wechat_id", "")).strip())
        p_head = html.escape(str(profile.get("headimg", "")).strip())
        p_sig = html.escape(str(profile.get("signature", "")).strip())
        profile_html = (
            f'<section style="margin:16px 0 0 0;">'
            f'<mp-common-profile class="js_uneditable custom_select_card mp_profile_iframe" '
            f'data-pluginname="mpprofile" data-nickname="{p_nick}" data-alias="{p_alias}" '
            f'data-from="0" data-headimg="{p_head}" data-signature="{p_sig}" '
            f'data-id="{p_id}" data-is_biz_ban="0" data-servicetype="0" data-verify_status="0">'
            f"</mp-common-profile></section>"
        )

    return (
        f'<section style="margin:28px 0 8px 0;padding:22px 20px;'
        f'background-color:{c["surface"]};border:1px solid {c["border"]};border-radius:8px;">'
        f'<p style="margin:0 0 6px 0;text-align:center;font-size:12px;'
        f'letter-spacing:0.12em;color:{c["ink_muted"]};">关于专栏</p>'
        f'<p style="margin:0 0 10px 0;text-align:center;font-size:17px;font-weight:700;'
        f'color:{c["ink_heading"]};letter-spacing:0.02em;">{name}</p>'
        f'<section style="width:28px;margin:0 auto 14px auto;border-top:2px solid {c["accent"]};"></section>'
        f'<p style="margin:0 0 8px 0;font-size:14px;line-height:1.8;color:{c["ink_primary"]};">{tagline}</p>'
        f'<p style="margin:0;font-size:14px;line-height:1.8;color:{c["ink_secondary"]};">{cadence}</p>'
        f"{profile_html}"
        f"</section>"
    )


def compile_markdown_to_wechat_html(
    md_text: str,
    metadata: dict[str, Any],
    brand_cfg: dict[str, Any],
) -> str:
    theme = brand_cfg["theme"]
    c = theme["colors"]
    # Defense-in-depth: never allow double quotes inside double-quoted HTML style="..." attributes
    font_sans = str(theme["font_sans"]).replace('"', "'")
    font_mono = str(theme["font_mono"]).replace('"', "'")
    brand = brand_cfg["brand"]
    columns = brand_cfg["rules"]["columns"]

    col_key = str(metadata.get("column", "deep"))
    col_label = columns.get(col_key, {}).get("label", col_key)
    char_count = count_prose_chars(md_text)
    read_mins = max(2, round(char_count / 420))

    blocks: list[str] = []

    # Subtle reading-time strip (no column badge, never a 22px bold duplicate title)
    blocks.append(
        f'<p style="margin:0 0 20px 0;font-size:12.5px;line-height:1.6;color:{c["ink_muted"]};">'
        f"正文约 {char_count} 字 · 预计阅读 {read_mins} 分钟</p>"
    )

    lines = md_text.splitlines()
    i = 0
    sec_num = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Ignore accidental H1 (WeChat renders title natively)
        if stripped.startswith("# ") and not stripped.startswith("## "):
            i += 1
            continue

        # Custom semantic fenced directives: :::tldr / :::alert / :::checklist / :::takeaways [可选自定义标题]
        if stripped.startswith(":::") and len(stripped) > 3:
            header_tokens = stripped[3:].strip().split(None, 1)
            kind = header_tokens[0].lower()
            custom_title = header_tokens[1].strip() if len(header_tokens) > 1 else ""
            inner: list[str] = []
            i += 1
            while i < n and lines[i].strip() != ":::":
                inner.append(lines[i])
                i += 1
            i += 1  # consume closing :::
            if kind == "tldr":
                blocks.append(render_tldr(inner, c, font_mono, title=custom_title or "30 秒速览"))
            elif kind == "alert":
                blocks.append(render_alert(inner, c, font_mono, title=custom_title or "高危现场"))
            elif kind == "checklist":
                blocks.append(render_checklist(inner, c, font_mono, title=custom_title or "立刻能做的排查动作"))
            elif kind == "takeaways":
                blocks.append(render_takeaways(inner, c, font_mono, title=custom_title or "这件事跟你有什么关系"))
            else:
                raise ValueError(f"未知的自定义语意块: :::{kind}（Fail-Closed）")
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            blocks.append(render_code_block(lang, code_lines, c, font_mono))
            continue

        # H2 section headings
        if stripped.startswith("## "):
            heading = stripped[3:].strip()
            if heading in ("参考信源", "参考资料", "信源", "References"):
                ref_lines: list[str] = []
                i += 1
                while i < n and not lines[i].strip().startswith("## "):
                    ref_lines.append(lines[i])
                    i += 1
                blocks.append(render_references_section(ref_lines, c, font_mono))
                continue
            sec_num += 1
            blocks.append(render_h2(heading, sec_num, c, font_mono))
            i += 1
            continue

        # H3 subheadings
        if stripped.startswith("### "):
            sub = stripped[4:].strip()
            blocks.append(
                f'<h3 style="margin:24px 0 10px 0;font-size:16px;line-height:1.45;'
                f'font-weight:700;color:{c["ink_heading"]};">'
                f'<span style="color:{c["accent"]};margin-right:7px;font-size:12px;">▪</span>'
                f"{html.escape(sub)}</h3>"
            )
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", stripped):
            blocks.append(
                f'<section style="margin:26px 0;border-top:1px solid {c["border"]};"></section>'
            )
            i += 1
            continue

        # Standalone image ![caption](path)
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)\s]+)\)$", stripped)
        if img_match:
            caption = html.escape(img_match.group(1).strip())
            src = html.escape(img_match.group(2).strip())
            cap_html = (
                f'<p style="margin:8px 0 0 0;text-align:center;font-size:12.5px;'
                f'line-height:1.5;color:{c["ink_muted"]};">{caption}</p>'
                if caption
                else ""
            )
            blocks.append(
                f'<section style="margin:24px 0;">'
                f'<img src="{src}" alt="{caption}" style="display:block;width:100%;height:auto;'
                f'border:1px solid {c["border"]};border-radius:6px;" />'
                f"{cap_html}</section>"
            )
            i += 1
            continue

        # Blockquote >
        if stripped.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            q_html = "<br />".join(render_inline(ql, c, font_mono) for ql in q_lines if ql)
            blocks.append(
                f'<section style="margin:20px 0;padding:12px 16px;'
                f'background-color:{c["surface"]};border-left:3px solid {c["accent"]};'
                f'border-radius:0 4px 4px 0;">'
                f'<p style="margin:0;font-size:14.5px;line-height:1.8;color:{c["ink_secondary"]};">'
                f"{q_html}</p></section>"
            )
            continue

        # Markdown Table
        if "|" in stripped and i + 1 < n and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            t_lines: list[str] = []
            while i < n and "|" in lines[i].strip():
                t_lines.append(lines[i])
                i += 1
            blocks.append(render_table(t_lines, c, font_mono))
            continue

        # Unordered list -> clean styled <p> items (ZERO <ul>/<li>)
        if re.match(r"^[-*]\s+", stripped):
            list_parts: list[str] = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                list_parts.append(
                    f'<p style="margin:0 0 10px 0;padding-left:14px;text-indent:-14px;'
                    f'font-size:15.5px;line-height:1.85;color:{c["ink_primary"]};">'
                    f'<span style="color:{c["accent"]};font-weight:700;margin-right:8px;">—</span>'
                    f'{render_inline(item_text, c, font_mono)}</p>'
                )
                i += 1
            blocks.append(f'<section style="margin:0 0 18px 0;">{"".join(list_parts)}</section>')
            continue

        # Ordered list -> clean styled <p> items with monospace numbers
        if re.match(r"^\d+\.\s+", stripped):
            olist_parts: list[str] = []
            idx_num = 0
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                idx_num += 1
                item_text = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                olist_parts.append(
                    f'<p style="margin:0 0 10px 0;font-size:15.5px;line-height:1.85;color:{c["ink_primary"]};">'
                    f'<span style="font-family:{font_mono};font-size:13px;font-weight:700;'
                    f'color:{c["accent"]};margin-right:8px;">{idx_num:02d}.</span>'
                    f'{render_inline(item_text, c, font_mono)}</p>'
                )
                i += 1
            blocks.append(f'<section style="margin:0 0 18px 0;">{"".join(olist_parts)}</section>')
            continue

        # Regular paragraph
        p_lines: list[str] = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", ":::", "```", ">", "!["))
                or re.match(r"^([-*]|\d+\.)\s+", nxt)
                or re.match(r"^-{3,}$", nxt)
            ):
                break
            p_lines.append(nxt)
            i += 1
        para_text = " ".join(p_lines)
        blocks.append(
            f'<p style="margin:0 0 18px 0;font-size:15.5px;line-height:1.85;'
            f'letter-spacing:0.03em;color:{c["ink_primary"]};">'
            f'{render_inline(para_text, c, font_mono)}</p>'
        )

    # Append redesigned brand & follow card
    blocks.append(render_brand_card(brand, c))

    inner_html = "\n".join(blocks)
    return (
        f'<section data-compiler="wechat-v2.1" style="max-width:680px;margin:0 auto;'
        f'padding:8px 2px 24px 2px;background-color:{c["canvas"]};color:{c["ink_primary"]};'
        f'font-family:{font_sans};font-size:15.5px;line-height:1.85;letter-spacing:0.03em;'
        f'word-break:break-word;">\n{inner_html}\n</section>\n'
    )


def compile_article_dir(
    article_dir: Path,
    brand_path: Path = BRAND_CONFIG_PATH,
    check_only: bool = False,
) -> Path:
    brand_cfg = load_brand_config(brand_path)
    metadata = load_metadata(article_dir)
    md_path = article_dir / "article.md"
    if not md_path.exists():
        raise FileNotFoundError(f"缺少 article.md: {md_path}")
    md_text = md_path.read_text(encoding="utf-8")
    out_html = compile_markdown_to_wechat_html(md_text, metadata, brand_cfg)
    out_path = article_dir / "article.html"
    if not check_only:
        out_path.write_text(out_html, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="确定性微信公众号 HTML 编译器 (v2.1)")
    parser.add_argument("article_dir", type=Path, help="文章目录")
    parser.add_argument("--check", action="store_true", help="仅校验编译不落盘")
    args = parser.parse_args()

    out = compile_article_dir(args.article_dir, check_only=args.check)
    if args.check:
        print(f"✅ 编译校验通过（未写入文件）: {args.article_dir}")
    else:
        print(f"✅ 已编译微信内联 HTML: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

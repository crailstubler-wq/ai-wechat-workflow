#!/usr/bin/env python3
"""All-in-One High-Fidelity Acceptance Previewer (Gate 2).

Generates preview.html showing side-by-side:
1. Authentic 375px mobile WeChat reader rendering of the compiled article.html
2. 2.35:1 WeChat subscription-feed cover crop simulation (with bottom title overlay)
3. 1:1 WeChat share-card crop simulation (title + digest + square thumbnail)
4. Gate status badges & Red-Team audit summary
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

import markdown

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    BRAND_CONFIG_PATH,
    count_prose_chars,
    find_cover_path,
    load_brand_config,
    load_metadata,
)


def build_preview(article_dir: Path, brand_path: Path = BRAND_CONFIG_PATH) -> Path:
    article_dir = article_dir.resolve()
    brand_cfg = load_brand_config(brand_path)
    meta = load_metadata(article_dir)
    brand = brand_cfg["brand"]

    html_path = article_dir / "article.html"
    md_path = article_dir / "article.md"
    if not html_path.exists():
        raise FileNotFoundError(f"缺少 article.html，请先运行 compile_wechat.py: {html_path}")

    compiled_html = html_path.read_text(encoding="utf-8")
    # Render WeChat's custom <mp-common-profile> tag visually in local browser preview only
    def _mock_profile_card(m: re.Match[str]) -> str:
        tag = m.group(0)
        nick = re.search(r'data-nickname="([^"]*)"', tag)
        sig = re.search(r'data-signature="([^"]*)"', tag)
        head = re.search(r'data-headimg="([^"]*)"', tag)
        n_txt = nick.group(1) if nick else brand_name
        s_txt = (sig.group(1).replace("\n", " ") if sig else "")[:46]
        h_url = head.group(1) if head else ""
        img_el = f'<img src="{h_url}" style="width:44px;height:44px;border-radius:50%;object-fit:cover;flex-shrink:0;" />' if h_url else ""
        return (
            '<div style="display:flex;align-items:center;gap:12px;padding:12px 14px;'
            'background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;margin-top:8px;">'
            f'{img_el}<div style="flex:1;min-width:0;">'
            f'<div style="font-size:15px;font-weight:700;color:#09090b;">{n_txt}</div>'
            f'<div style="font-size:12px;color:#71717a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{s_txt}</div>'
            '</div><div style="font-size:12px;color:#07c160;font-weight:600;border:1px solid #07c160;'
            'padding:4px 10px;border-radius:4px;white-space:nowrap;">公众号名片</div></div>'
        )

    preview_article_html = re.sub(
        r"<mp-common-profile\b[^>]*>\s*</mp-common-profile>",
        _mock_profile_card,
        compiled_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    char_count = count_prose_chars(md_path.read_text(encoding="utf-8")) if md_path.exists() else 0

    cover_path = find_cover_path(article_dir)
    cover_rel = cover_path.relative_to(article_dir).as_posix() if cover_path else ""

    gate_path = article_dir / "gate_result.json"
    gate_data = json.loads(gate_path.read_text(encoding="utf-8")) if gate_path.exists() else None

    rt_path = article_dir / "redteam_review.md"
    rt_html = (
        markdown.markdown(rt_path.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"])
        if rt_path.exists()
        else "<p style='color:#71717a'>尚未生成 redteam_review.md</p>"
    )

    gate_status = gate_data["status"].upper() if gate_data else "NOT RUN"
    gate_badge_bg = "#ecfdf5" if gate_status == "PASS" else "#fef2f2"
    gate_badge_fg = "#047857" if gate_status == "PASS" else "#b91c1c"

    checks_rows = ""
    if gate_data:
        for chk in gate_data.get("checks", []):
            dot = {"pass": "#10b981", "warn": "#f59e0b", "fail": "#ef4444"}.get(chk["status"], "#71717a")
            checks_rows += (
                f"<tr>"
                f"<td style='padding:6px 8px;border-bottom:1px solid #e2e8f0;white-space:nowrap;'>"
                f"<span style='display:inline-block;width:8px;height:8px;border-radius:50%;background:{dot};margin-right:6px;'></span>"
                f"<code style='font-size:12px'>{html.escape(chk['name'])}</code></td>"
                f"<td style='padding:6px 8px;border-bottom:1px solid #e2e8f0;font-size:12.5px;color:#3f3f46;'>"
                f"{html.escape(chk['detail'])}</td></tr>"
            )

    title_esc = html.escape(str(meta.get("title", "")))
    digest_esc = html.escape(str(meta.get("digest", "")))
    date_esc = html.escape(str(meta.get("date", "")))
    status_esc = html.escape(str(meta.get("status", "draft")))
    brand_name = html.escape(str(brand.get("name", "")))
    author_name = html.escape(str(meta.get("author") or brand.get("author", "")))

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>发布验收台 · {title_esc}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: #f1f5f9;
    color: #18181b;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
  }}
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: rgba(255,255,255,0.92);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid #e2e8f0;
    padding: 12px 28px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}
  .topbar-title {{
    font-size: 14px;
    font-weight: 700;
    color: #09090b;
  }}
  .topbar-meta {{
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 12.5px;
    color: #52525b;
  }}
  .pill {{
    padding: 3px 10px;
    border-radius: 999px;
    font-family: Menlo, Monaco, monospace;
    font-size: 11.5px;
    font-weight: 700;
  }}
  .layout {{
    max-width: 1360px;
    margin: 28px auto 64px auto;
    padding: 0 24px;
    display: grid;
    grid-template-columns: 420px 1fr;
    gap: 32px;
    align-items: start;
  }}
  @media (max-width: 980px) {{
    .layout {{ grid-template-columns: 1fr; }}
  }}
  /* Realistic iPhone 375px frame */
  .phone-shell {{
    width: 407px;
    margin: 0 auto;
    background: #09090b;
    border-radius: 38px;
    padding: 16px;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.16);
  }}
  .phone-screen {{
    width: 375px;
    background: #ffffff;
    border-radius: 24px;
    overflow: hidden;
  }}
  .wx-nav {{
    padding: 12px 18px 10px 18px;
    border-bottom: 1px solid #f4f4f5;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 13px;
    color: #52525b;
  }}
  .wx-body {{
    padding: 20px 20px 32px 20px;
    max-height: 78vh;
    overflow-y: auto;
  }}
  .wx-title {{
    margin: 0 0 10px 0;
    font-size: 21px;
    line-height: 1.4;
    font-weight: 700;
    color: #09090b;
    letter-spacing: 0.01em;
  }}
  .wx-byline {{
    margin: 0 0 20px 0;
    font-size: 13px;
    color: #71717a;
  }}
  .wx-byline span {{
    color: #1d4ed8;
    font-weight: 600;
    margin-right: 8px;
  }}
  .panel {{
    display: flex;
    flex-direction: column;
    gap: 22px;
  }}
  .card {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 20px 22px;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }}
  .card h2 {{
    margin: 0 0 14px 0;
    font-size: 13px;
    font-family: Menlo, Monaco, monospace;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #1d4ed8;
  }}
  .cover-grid {{
    display: grid;
    grid-template-columns: 1.35fr 1fr;
    gap: 18px;
    align-items: start;
  }}
  @media (max-width: 720px) {{
    .cover-grid {{ grid-template-columns: 1fr; }}
  }}
  .label {{
    font-size: 12px;
    color: #71717a;
    margin-bottom: 8px;
    font-family: Menlo, Monaco, monospace;
  }}
  /* WeChat Feed 2.35:1 */
  .wx-feed-card {{
    position: relative;
    width: 100%;
    aspect-ratio: 2.35 / 1;
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid #e2e8f0;
    background: #0f172a;
  }}
  .wx-feed-card img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center;
    display: block;
  }}
  .wx-feed-overlay {{
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    padding: 26px 14px 10px 14px;
    background: linear-gradient(transparent, rgba(9,9,11,0.82));
    color: #ffffff;
    font-size: 14px;
    font-weight: 600;
    line-height: 1.35;
  }}
  /* WeChat Share 1:1 */
  .wx-share-card {{
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px;
    background: #fafafa;
  }}
  .wx-share-title {{
    font-size: 14px;
    font-weight: 600;
    color: #09090b;
    margin: 0 0 8px 0;
    line-height: 1.35;
  }}
  .wx-share-row {{
    display: flex;
    gap: 10px;
    align-items: flex-start;
  }}
  .wx-share-digest {{
    flex: 1;
    font-size: 12px;
    line-height: 1.5;
    color: #71717a;
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}
  .wx-share-thumb {{
    width: 58px;
    height: 58px;
    border-radius: 4px;
    object-fit: cover;
    object-position: center;
    flex-shrink: 0;
    border: 1px solid #e2e8f0;
  }}
  .rt-body {{
    font-size: 13.5px;
    line-height: 1.75;
    color: #3f3f46;
  }}
  .rt-body h1, .rt-body h2, .rt-body h3 {{
    font-size: 14px;
    color: #09090b;
    margin: 14px 0 6px 0;
  }}
  .rt-body ul, .rt-body ol {{
    padding-left: 18px;
    margin: 6px 0;
  }}
  .rt-body code {{
    background: #f4f4f5;
    padding: 1px 5px;
    border-radius: 3px;
    font-size: 12px;
  }}
</style>
</head>
<body>
  <div class="topbar">
    <div class="topbar-title">Gate 2 发布验收台 · {brand_name}</div>
    <div class="topbar-meta">
      <span>正文 {char_count} 字</span>
      <span class="pill" style="background:#f4f4f5;color:#3f3f46;">STATUS: {status_esc.upper()}</span>
      <span class="pill" style="background:{gate_badge_bg};color:{gate_badge_fg};">GATE: {gate_status}</span>
    </div>
  </div>

  <div class="layout">
    <!-- Left: Authentic 375px Mobile Reader -->
    <div class="phone-shell">
      <div class="phone-screen">
        <div class="wx-nav">
          <span>‹ 返回</span>
          <strong>{brand_name}</strong>
          <span>···</span>
        </div>
        <div class="wx-body">
          <h1 class="wx-title">{title_esc}</h1>
          <div class="wx-byline"><span>{brand_name}</span>{author_name} · {date_esc}</div>
          {preview_article_html}
        </div>
      </div>
    </div>

    <!-- Right: Cover Crop Simulations + Gate Checks + Red-Team Audit -->
    <div class="panel">
      <div class="card">
        <h2>01 · 微信双端封面裁切模拟（2.35:1 列表态 + 1:1 转发态）</h2>
        <div class="cover-grid">
          <div>
            <div class="label">订阅号消息列表首图（2.35:1 自动居中裁切）</div>
            <div class="wx-feed-card">
              <img src="{html.escape(cover_rel)}" alt="2.35:1 封面预览" />
              <div class="wx-feed-overlay">{title_esc}</div>
            </div>
          </div>
          <div>
            <div class="label">转发好友 / 微信群卡片（1:1 居中裁切）</div>
            <div class="wx-share-card">
              <div class="wx-share-title">{title_esc}</div>
              <div class="wx-share-row">
                <div class="wx-share-digest">{digest_esc}</div>
                <img class="wx-share-thumb" src="{html.escape(cover_rel)}" alt="1:1 缩略图预览" />
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <h2>02 · Fail-Closed 门禁逐项结果</h2>
        <table style="width:100%;border-collapse:collapse;">
          <tbody>{checks_rows or "<tr><td style='color:#71717a;font-size:13px;'>请先运行 scripts/gate.py</td></tr>"}</tbody>
        </table>
      </div>

      <div class="card">
        <h2>03 · 独立红队审校记录（Red-Team Review）</h2>
        <div class="rt-body">{rt_html}</div>
      </div>
    </div>
  </div>
</body>
</html>
"""
    out_path = article_dir / "preview.html"
    out_path.write_text(page, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="生成一体化发布验收预览页 preview.html")
    parser.add_argument("article_dir", type=Path, help="文章目录")
    args = parser.parse_args()

    out = build_preview(args.article_dir)
    print(f"✅ 已生成一体化验收页: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

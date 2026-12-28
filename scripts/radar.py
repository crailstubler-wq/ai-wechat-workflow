#!/usr/bin/env python3
"""Automated AI / Cybersecurity topic radar.

Fetches RSS/Atom feeds defined in config/sources.yaml, filters by recency,
deduplicates, scores by technical signal strength, and prints a concise
daily briefing ready for Gate 1 decision.
"""

from __future__ import annotations

import argparse
import email.utils
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PROJECT_ROOT, SOURCES_CONFIG_PATH, load_yaml


@dataclass
class RadarItem:
    title: str
    url: str
    source: str
    tier: str
    category: str
    published: datetime | None
    summary: str
    score: float
    matched_keywords: list[str]


def parse_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    iso = raw.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def strip_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", " ", text or "")
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean[:240]


def parse_feed_xml(xml_bytes: bytes, source_name: str, tier: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_bytes)
    items: list[dict[str, Any]] = []

    # RSS 2.0
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = item.findtext("pubDate") or item.findtext("{http://purl.org/dc/elements/1.1/}date")
        desc = item.findtext("description") or ""
        if title and link:
            items.append(
                {
                    "title": title,
                    "url": link,
                    "source": source_name,
                    "tier": tier,
                    "published": parse_date(pub),
                    "summary": strip_html(desc),
                }
            )

    # Atom
    atom_ns = "{http://www.w3.org/2005/Atom}"
    for entry in root.findall(f".//{atom_ns}entry"):
        title = (entry.findtext(f"{atom_ns}title") or "").strip()
        link = ""
        for link_el in entry.findall(f"{atom_ns}link"):
            rel = link_el.attrib.get("rel", "alternate")
            href = link_el.attrib.get("href", "").strip()
            if href and rel == "alternate":
                link = href
                break
            if href and not link:
                link = href
        pub = entry.findtext(f"{atom_ns}updated") or entry.findtext(f"{atom_ns}published")
        desc = entry.findtext(f"{atom_ns}summary") or entry.findtext(f"{atom_ns}content") or ""
        if title and link:
            items.append(
                {
                    "title": title,
                    "url": link,
                    "source": source_name,
                    "tier": tier,
                    "published": parse_date(pub),
                    "summary": strip_html(desc),
                }
            )
    return items


def _keyword_matches(kw: str, haystack: str) -> bool:
    """Use word boundaries for pure ASCII keywords (prevents 'source' matching 'RCE')."""
    low = kw.lower()
    if low.isascii():
        return re.search(rf"(?<![a-z0-9]){re.escape(low)}(?![a-z0-9])", haystack) is not None
    return low in haystack


def score_item(
    raw: dict[str, Any],
    weight: float,
    high_kw: list[str],
    noise_kw: list[str],
    now: datetime,
) -> RadarItem:
    haystack = f"{raw['title']} {raw['summary']}".lower()
    matched = [kw for kw in high_kw if _keyword_matches(kw, haystack)]
    noise_hits = [kw for kw in noise_kw if _keyword_matches(kw, haystack)]

    base = 10.0 * weight
    signal_bonus = min(len(matched) * 4.5, 22.0)
    noise_penalty = len(noise_hits) * 8.0

    recency_bonus = 0.0
    pub = raw.get("published")
    if pub is not None:
        age_hours = max(0.0, (now - pub.astimezone(timezone.utc)).total_seconds() / 3600.0)
        if age_hours <= 24:
            recency_bonus = 6.0
        elif age_hours <= 72:
            recency_bonus = 3.5
        elif age_hours <= 168:
            recency_bonus = 1.0

    total = round(max(0.0, base + signal_bonus + recency_bonus - noise_penalty), 1)
    return RadarItem(
        title=raw["title"],
        url=raw["url"],
        source=raw["source"],
        tier=raw["tier"],
        category=raw.get("category", "general"),
        published=pub,
        summary=raw["summary"],
        score=total,
        matched_keywords=matched[:6],
    )


def run_radar(
    config_path: Path = SOURCES_CONFIG_PATH,
    days: int = 7,
    top: int = 5,
    timeout: int = 12,
    category: str = "all",
) -> tuple[list[RadarItem], list[str]]:
    cfg = load_yaml(config_path)
    scoring = cfg.get("scoring", {})
    high_kw = scoring.get("high_signal_keywords", [])
    noise_kw = scoring.get("noise_keywords", [])
    sources = cfg.get("sources", [])

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=days)
    all_items: list[RadarItem] = []
    errors: list[str] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()

    headers = {"User-Agent": "WeChatSecurityRadar/2.1 (+local-editorial-tool)"}

    for src in sources:
        src_cat = str(src.get("category", "general"))
        if category != "all" and src_cat != category:
            continue
        name = src["name"]
        url = src["url"]
        weight = float(src.get("weight", 1.0))
        tier = str(src.get("tier", "media"))
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            parsed = parse_feed_xml(resp.content, name, tier)
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            continue

        for raw in parsed:
            raw["category"] = src_cat
            pub = raw.get("published")
            if pub is not None and pub.astimezone(timezone.utc) < cutoff:
                continue
            norm_url = raw["url"].split("?")[0].rstrip("/").lower()
            norm_title = re.sub(r"\W+", "", raw["title"].lower())
            if norm_url in seen_urls or norm_title in seen_titles:
                continue
            seen_urls.add(norm_url)
            seen_titles.add(norm_title)
            all_items.append(score_item(raw, weight, high_kw, noise_kw, now))

    all_items.sort(key=lambda x: (x.score, x.published or datetime.min.replace(tzinfo=timezone.utc)), reverse=True)
    return all_items[:top], errors


def format_briefing(items: list[RadarItem], errors: list[str], days: int, category: str = "all") -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    lines = [
        f"# AI 安全与趋势选题雷达简报 · {today}",
        f"> 扫描窗口：近 {days} 天 ｜ 分类：`{category}` ｜ 命中候选：{len(items)} 条（按一手权重 + 技术信号分排序）",
        "",
    ]
    if not items:
        lines.append("当前时间窗口内未抓取到新条目（请检查网络或调大 `--days`）。")
    for idx, item in enumerate(items, 1):
        pub_str = item.published.strftime("%Y-%m-%d") if item.published else "日期未知"
        kw_str = " / ".join(item.matched_keywords) if item.matched_keywords else "常规动态"
        lines.extend(
            [
                f"### {idx}. {item.title}",
                f"- **信号分**：`{item.score}` ｜ **分类**：`{item.category}` ｜ **来源**：{item.source}（`{item.tier}`）｜ **日期**：{pub_str}",
                f"- **命中信号**：{kw_str}",
                f"- **一手链接**：{item.url}",
                f"- **摘要**：{item.summary or '（无摘要）'}",
                "",
            ]
        )
    if errors:
        lines.append("---")
        lines.append(f"⚠️ 以下 {len(errors)} 个信源抓取失败（不影响其余结果）：")
        for err in errors:
            lines.append(f"- {err}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="AI 安全与前沿趋势自动选题雷达")
    parser.add_argument("--config", type=Path, default=SOURCES_CONFIG_PATH)
    parser.add_argument("--days", type=int, default=7, help="回溯天数（默认 7）")
    parser.add_argument("--top", type=int, default=5, help="输出前 N 条高信号候选（默认 5）")
    parser.add_argument(
        "--category",
        choices=["all", "security", "ai-trend"],
        default="all",
        help="筛选信源分类：all（默认）/ security / ai-trend",
    )
    parser.add_argument("--save", action="store_true", help="将简报保存到 data/ 目录")
    args = parser.parse_args()

    items, errors = run_radar(args.config, days=args.days, top=args.top, category=args.category)
    report = format_briefing(items, errors, days=args.days, category=args.category)
    print(report)

    if args.save:
        out_dir = PROJECT_ROOT / "data"
        out_dir.mkdir(parents=True, exist_ok=True)
        suffix = "" if args.category == "all" else f"_{args.category}"
        out_path = out_dir / f"radar_brief_{datetime.now().strftime('%Y-%m-%d')}{suffix}.md"
        out_path.write_text(report, encoding="utf-8")
        print(f"\n✅ 已保存简报: {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

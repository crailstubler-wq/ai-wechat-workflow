#!/usr/bin/env python3
"""Fetch primary source webpage text and save cleanly under data/sources/."""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import PROJECT_ROOT


def slugify_url(url: str) -> str:
    tail = url.rstrip("/").split("/")[-1]
    slug = re.sub(r"[^a-zA-Z0-9-]+", "-", tail).strip("-").lower()
    return slug[:48] or "source"


def fetch_primary_source(url: str, out_path: Path | None = None, timeout: int = 20) -> Path:
    resp = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) WeChatEditorial/2.1"},
        timeout=timeout,
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.content.decode("utf-8", errors="replace"), "html.parser")
    main = soup.find("main") or soup.find("article") or soup.body
    if main is None:
        raise RuntimeError("未能解析网页正文节点")
    for tag in main.find_all(["script", "style", "nav", "footer", "aside"]):
        tag.decompose()
    text = main.get_text("\n", strip=True)

    if out_path is None:
        today = datetime.now().strftime("%Y-%m-%d")
        out_path = PROJECT_ROOT / "data" / "sources" / f"{today}-{slugify_url(url)}.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(f"SOURCE_URL: {url}\nFETCHED_AT: {datetime.now().isoformat()}\n\n{text}\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="抓取一手信源正文并归档至 data/sources/")
    parser.add_argument("url", help="一手原文 URL")
    parser.add_argument("--out", type=Path, default=None, help="自定义输出路径")
    args = parser.parse_args()

    try:
        saved = fetch_primary_source(args.url, out_path=args.out)
    except Exception as exc:
        print(f"❌ 抓取失败: {exc}", file=sys.stderr)
        return 1
    print(f"✅ 一手原文已归档: {saved} ({saved.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

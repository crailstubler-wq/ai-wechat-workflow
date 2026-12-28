#!/usr/bin/env python3
"""Targeted WeChat draft box inspector & deleter (NEVER bulk-clears all drafts)."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wechat_push import WeChatClient


def list_drafts(client: WeChatClient, count: int = 20) -> list[dict]:
    token = client.get_access_token()
    data = client._request_json(
        "POST",
        "/cgi-bin/draft/batchget",
        "draft/batchget",
        params={"access_token": token},
        data=json.dumps({"offset": 0, "count": count, "no_content": 1}).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        timeout=20,
    )
    return data.get("item", [])


def delete_one_draft(client: WeChatClient, media_id: str) -> None:
    token = client.get_access_token()
    client._request_json(
        "POST",
        "/cgi-bin/draft/delete",
        "draft/delete",
        params={"access_token": token},
        data=json.dumps({"media_id": media_id}).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        timeout=20,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="微信公众号草稿箱盘点与定向删除（禁止批量清空）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_list = sub.add_parser("list", help="列出当前草稿箱")
    p_list.add_argument("--count", type=int, default=20)
    p_del = sub.add_parser("delete", help="定向删除单条草稿")
    p_del.add_argument("media_id", help="要删除的草稿 media_id")
    args = parser.parse_args()

    try:
        client = WeChatClient()
        if args.cmd == "list":
            items = list_drafts(client, count=args.count)
            print(f"当前草稿箱共 {len(items)} 条：")
            for idx, item in enumerate(items, 1):
                mid = item.get("media_id", "")
                ts = item.get("update_time", 0)
                dt = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else "-"
                titles = [a.get("title", "(无标题)") for a in item.get("content", {}).get("news_item", [])]
                print(f"  {idx:02d}. [{dt}] {mid} | {' / '.join(titles)}")
        elif args.cmd == "delete":
            delete_one_draft(client, args.media_id)
            print(f"✅ 已定向删除草稿: {args.media_id}")
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

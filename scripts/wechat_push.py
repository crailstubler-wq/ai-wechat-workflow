#!/usr/bin/env python3
"""Safe WeChat Draft Pusher (v2.0) with automatic inline image upload (media/uploadimg).

Security & Reliability Guarantees:
- NO --force / --skip-gate bypass.
- Verifies gate_result.json status == "pass", schema_version == "2.0", slug match,
  metadata.status == "final", and exact SHA-256 match of all canonical files + images.
- Automatically uploads local inline images in article.html via cgi-bin/media/uploadimg
  and rewrites <img src="..."> to WeChat CDN URLs before calling draft/add.
- Supports --dry-run (zero network requests, zero drafts created).
- Supports optional fixed-IP relay via config/.env.credentials.yaml network.api_base_url.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    BRAND_CONFIG_PATH,
    EXPECTED_SCHEMA_VERSION,
    PROJECT_ROOT,
    compute_article_fingerprints,
    find_cover_path,
    load_brand_config,
    load_metadata,
    load_yaml,
    resolve_credentials_path,
)

IMG_SRC_RE = re.compile(r'(<img\b[^>]*\bsrc=")([^"]+)(")', re.IGNORECASE)

WECHAT_ERROR_HINTS = {
    40164: "出口 IP 不在白名单。建议：在固定 IP 轻量云/云函数架设反代并配置 network.api_base_url，或把报错里的 IP 加入公众号后台白名单（约 10 分钟生效）。",
    40013: "invalid appid。先检查 clear_env_proxy 是否生效（防止代理污染），再核对 config/credentials.local.yaml 中 app_id 格式。",
    48001: "api unauthorized。当前账号主体资质无此接口权限（个人订阅号仅开放草稿箱与素材接口，群发需人工后台点）。",
    45009: "接口调用频率超限，请稍后重试。",
    40001: "access_token 失效或被刷新，重新运行脚本即可自动换取新 token。",
}


def resolve_local_image_path(article_dir: Path, src: str) -> Path:
    """Resolve an image src relative to article_dir first, then PROJECT_ROOT (e.g. config/wechat_qr.png)."""
    p = article_dir / src
    if p.exists():
        return p
    p_root = PROJECT_ROOT / src
    if p_root.exists():
        return p_root
    return p


def verify_preflight_gate(article_dir: Path) -> tuple[dict[str, Any], list[str]]:
    """Run all four ironclad pre-flight checks. Raises RuntimeError on any violation."""
    article_dir = article_dir.resolve()
    gate_path = article_dir / "gate_result.json"
    if not gate_path.exists():
        raise RuntimeError("拒绝推送：缺少 gate_result.json，请先运行 scripts/gate.py。")

    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    if str(gate.get("schema_version")) != EXPECTED_SCHEMA_VERSION:
        raise RuntimeError(f"拒绝推送：gate_result.json schema_version 非 {EXPECTED_SCHEMA_VERSION}。")
    if gate.get("status") != "pass":
        raise RuntimeError("拒绝推送：门禁未通过（status != pass），请查看 gate.log 并修复。")
    if gate.get("article_slug") != article_dir.name:
        raise RuntimeError(
            f"拒绝推送：gate_result.json 属于 {gate.get('article_slug')!r}，而非当前目录 {article_dir.name!r}。"
        )

    meta = load_metadata(article_dir)
    if str(meta.get("status", "")).strip().lower() != "final":
        raise RuntimeError(
            f"拒绝推送：metadata.status={meta.get('status')!r}，定稿推送前必须改为 'final' 并重跑 gate.py。"
        )

    recorded_fps = gate.get("fingerprints", {})
    current_fps = compute_article_fingerprints(article_dir)
    if not recorded_fps or recorded_fps != current_fps:
        diffs = sorted(set(recorded_fps.keys()) ^ set(current_fps.keys()))
        changed = [k for k in current_fps if recorded_fps.get(k) != current_fps[k]]
        raise RuntimeError(
            f"拒绝推送：文件指纹与门禁记录不一致（变更项: {', '.join(sorted(set(diffs + changed)))}）。请重跑 compile_wechat.py 与 gate.py。"
        )

    html_text = (article_dir / "article.html").read_text(encoding="utf-8")
    local_imgs: list[str] = []
    for _prefix, src, _suffix in IMG_SRC_RE.findall(html_text):
        if src.startswith(("http://", "https://", "data:")):
            continue
        p = resolve_local_image_path(article_dir, src)
        if not p.exists():
            raise RuntimeError(f"拒绝推送：article.html 引用的本地图片不存在: {src}")
        if src not in local_imgs:
            local_imgs.append(src)

    if find_cover_path(article_dir) is None:
        raise RuntimeError("拒绝推送：缺少封面图 cover.png。")

    return meta, local_imgs


def rewrite_html_image_urls(html_text: str, url_map: dict[str, str]) -> str:
    def repl(m: re.Match[str]) -> str:
        prefix, src, suffix = m.group(1), m.group(2), m.group(3)
        if src in url_map:
            return f"{prefix}{url_map[src]}{suffix}"
        return m.group(0)

    return IMG_SRC_RE.sub(repl, html_text)


class WeChatClient:
    def __init__(self, creds_path: Path | None = None) -> None:
        self.creds_path = creds_path or resolve_credentials_path()
        self.cfg = load_yaml(self.creds_path)
        self.wechat = self.cfg.get("wechat", {})
        net = self.cfg.get("network", {})
        self.base_url = str(net.get("api_base_url") or "https://api.weixin.qq.com").rstrip("/")
        if net.get("clear_env_proxy", True):
            for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
                os.environ.pop(k, None)
        self.session = requests.Session()
        self.session.trust_env = False

    def _check_resp(self, data: dict[str, Any], action: str) -> dict[str, Any]:
        errcode = data.get("errcode", 0)
        if errcode and errcode != 0:
            hint = WECHAT_ERROR_HINTS.get(errcode, "请对照微信官方文档排查。")
            raise RuntimeError(f"微信接口 {action} 失败: errcode={errcode}, errmsg={data.get('errmsg')} | 处置建议: {hint}")
        return data

    def _redact(self, text: str) -> str:
        return re.sub(r"(secret|access_token)=[^&\s)'\"]+", r"\1=***REDACTED***", text)

    def _request_json(self, method: str, path: str, action: str, **kwargs: Any) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        try:
            resp = self.session.request(method, url, **kwargs)
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError(f"连接微信接口 {action} 失败: {self._redact(str(exc))}") from None
        return self._check_resp(json.loads(resp.content.decode("utf-8")), action)

    def get_access_token(self) -> str:
        now = int(time.time())
        cached = str(self.wechat.get("access_token") or "").strip()
        expires = int(self.wechat.get("token_expires") or 0)
        if cached and expires - now > 180:
            return cached

        app_id = str(self.wechat.get("app_id") or "").strip()
        app_secret = str(self.wechat.get("app_secret") or "").strip()
        if not app_id or app_id.startswith("<") or not app_secret or app_secret.startswith("<"):
            raise RuntimeError(f"请先在 {self.creds_path} 填写真实的 app_id 与 app_secret。")

        data = self._request_json(
            "GET",
            "/cgi-bin/token",
            "cgi-bin/token",
            params={"grant_type": "client_credential", "appid": app_id, "secret": app_secret},
            timeout=15,
        )
        token = data["access_token"]
        self.wechat["access_token"] = token
        self.wechat["token_expires"] = now + int(data.get("expires_in", 7200))
        self.cfg["wechat"] = self.wechat
        self.creds_path.write_text(yaml.safe_dump(self.cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return token

    def upload_inline_image(self, image_path: Path) -> str:
        token = self.get_access_token()
        with image_path.open("rb") as f:
            data = self._request_json(
                "POST",
                "/cgi-bin/media/uploadimg",
                f"media/uploadimg ({image_path.name})",
                params={"access_token": token},
                files={"media": (image_path.name, f, "image/png")},
                timeout=30,
            )
        return data["url"]

    def upload_cover_material(self, cover_path: Path) -> str:
        token = self.get_access_token()
        with cover_path.open("rb") as f:
            data = self._request_json(
                "POST",
                "/cgi-bin/material/add_material",
                f"material/add_material ({cover_path.name})",
                params={"access_token": token, "type": "image"},
                files={"media": (cover_path.name, f, "image/png")},
                timeout=30,
            )
        return data["media_id"]

    def add_draft(
        self,
        title: str,
        author: str,
        digest: str,
        content_html: str,
        thumb_media_id: str,
    ) -> str:
        token = self.get_access_token()
        payload = {
            "articles": [
                {
                    "title": title,
                    "author": author,
                    "digest": digest,
                    "content": content_html,
                    "thumb_media_id": thumb_media_id,
                    "need_open_comment": 1,
                    "only_fans_can_comment": 0,
                }
            ]
        }
        data = self._request_json(
            "POST",
            "/cgi-bin/draft/add",
            "draft/add",
            params={"access_token": token},
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=30,
        )
        return data["media_id"]


def push_article(
    article_dir: Path,
    dry_run: bool = False,
    creds_path: Path | None = None,
    brand_path: Path = BRAND_CONFIG_PATH,
) -> dict[str, Any]:
    article_dir = article_dir.resolve()
    brand_cfg = load_brand_config(brand_path)
    meta, local_imgs = verify_preflight_gate(article_dir)
    cover = find_cover_path(article_dir)
    assert cover is not None

    author = str(meta.get("author") or brand_cfg["brand"].get("author", "")).strip()

    if dry_run:
        return {
            "mode": "dry_run",
            "title": meta["title"],
            "author": author,
            "cover": cover.relative_to(article_dir).as_posix(),
            "inline_images_to_upload": local_imgs,
            "message": "✅ 卡口已全部通过（指纹一致 + status=final）。未发起任何网络请求，未产生草稿。",
        }

    client = WeChatClient(creds_path=creds_path)
    html_text = (article_dir / "article.html").read_text(encoding="utf-8")

    # 1. Upload every local inline image via media/uploadimg
    url_map: dict[str, str] = {}
    for rel in local_imgs:
        cdn_url = client.upload_inline_image(resolve_local_image_path(article_dir, rel))
        url_map[rel] = cdn_url
        print(f"  ↑ 正文图已上传微信图床: {rel} -> {cdn_url}")

    rewritten_html = rewrite_html_image_urls(html_text, url_map)

    # 2. Upload cover to get thumb_media_id
    thumb_id = client.upload_cover_material(cover)
    print(f"  ↑ 封面已上传永久素材: {cover.name} -> {thumb_id}")

    # 3. Create draft
    draft_media_id = client.add_draft(
        title=meta["title"],
        author=author,
        digest=meta["digest"],
        content_html=rewritten_html,
        thumb_media_id=thumb_id,
    )
    return {
        "mode": "live",
        "draft_media_id": draft_media_id,
        "thumb_media_id": thumb_id,
        "uploaded_inline_images": url_map,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="安全推送微信公众号草稿箱（无 --force 绕过）")
    parser.add_argument("--dir", required=True, type=Path, dest="article_dir", help="文章目录")
    parser.add_argument("--dry-run", action="store_true", help="仅验证四道卡口与素材清单，不发网络请求")
    args = parser.parse_args()

    try:
        res = push_article(args.article_dir, dry_run=args.dry_run)
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(res["message"])
        print(f"   标题: {res['title']}")
        print(f"   封面: {res['cover']}")
        print(f"   待上传正文图 ({len(res['inline_images_to_upload'])} 张): {', '.join(res['inline_images_to_upload']) or '无'}")
    else:
        print(f"✅ 草稿推送成功！draft media_id = {res['draft_media_id']}")
        print("   请前往公众号后台草稿箱终审并群发。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

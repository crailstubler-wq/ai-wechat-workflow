#!/usr/bin/env python3
"""Generate storytelling editorial magazine covers via OpenAI's latest GPT Image API.

Design principles:
- Uses OpenAI's latest image model (`gpt-image-2.6-sunburst` by default; `gpt-image-2.6-flare` for fast drafts).
- Locks in the brand's editorial conceptual illustration style (The Economist / WIRED / New Yorker inspired)
  with strict 1:1 + 2.35:1 center safe-zone framing and zero stray text.
- Center-crops and resizes output cleanly to 1280x720 (16:9) PNG (`assets/cover.png`).
- Strictly redacts API keys in all logs and error messages.
- Supports `--prompt-only` (for manual generation in ChatGPT Plus/Pro web subscription) and `--dry-run`.
"""

from __future__ import annotations

import argparse
import base64
import io
import os
import re
import sys
from pathlib import Path
from typing import Any

import requests
import yaml
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CREDENTIALS_LOCAL_PATH, CREDENTIALS_PATH, load_metadata

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_IMAGE_MODEL = "gpt-image-2.6-sunburst"
TARGET_COVER_SIZE = (1280, 720)

EDITORIAL_STYLE_TEMPLATE = """International business and technology magazine editorial conceptual illustration in the vein of The Economist, WIRED, and The New Yorker.

Art Direction:
- Tactile matte gouache texture combined with crisp architectural ink linework and subtle editorial print grain.
- Rich human storytelling, visual metaphor, and emotional clarity. Never glossy plastic 3D renders, never generic neon cyber wireframes, never stock-photo collages.
- Refined color palette anchored by deep midnight slate shadows, warm ivory/paper highlights, brand cobalt blue (#1d4ed8) structural elements, and warm amber/ochre (#f59e0b) focal accents.

Scene & Visual Metaphor:
{scene}

Composition & Safe-Zone Framing (CRITICAL):
- Landscape widescreen composition designed for cropping into both 2.35:1 banner and central 1:1 square thumbnails.
- Place the primary subject and visual storytelling core comfortably inside the central 1:1 square and middle horizontal band, leaving generous calm visual breathing room near all four edges.

Strict Negative Constraints:
- Absolutely NO text, NO letters, NO numbers, NO Chinese characters, NO words, NO logos, NO UI screenshots, and NO watermarks anywhere in the image."""


def redact_openai_secret(text: str, api_key: str = "") -> str:
    """Remove any OpenAI API key or Bearer token from logs/errors."""
    out = str(text)
    if api_key:
        out = out.replace(api_key, "***REDACTED***")
    out = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1***REDACTED***", out, flags=re.IGNORECASE)
    out = re.sub(r"\bsk-[A-Za-z0-9._\-]{8,}\b", "sk-***REDACTED***", out)
    return out


def load_openai_config(cred_path: Path | None = None) -> dict[str, str]:
    """Load OpenAI image credentials from config/credentials.local.yaml or env vars."""
    raw: dict[str, Any] = {}
    candidates = [cred_path] if cred_path else [CREDENTIALS_LOCAL_PATH, CREDENTIALS_PATH]
    for p in candidates:
        if p and p.exists():
            loaded = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            if isinstance(loaded, dict):
                raw = loaded
                break

    openai_cfg = raw.get("openai") or {}
    if not isinstance(openai_cfg, dict):
        openai_cfg = {}

    api_key = str(openai_cfg.get("api_key", "") or os.environ.get("OPENAI_API_KEY", "")).strip()
    if api_key.startswith("<YOUR_"):
        api_key = ""

    base_url = str(
        openai_cfg.get("base_url", "")
        or os.environ.get("OPENAI_BASE_URL", "")
        or DEFAULT_OPENAI_BASE_URL
    ).strip().rstrip("/")
    image_model = str(
        openai_cfg.get("image_model", "")
        or os.environ.get("OPENAI_IMAGE_MODEL", "")
        or DEFAULT_IMAGE_MODEL
    ).strip()
    proxy_url = str(openai_cfg.get("proxy_url", "")).strip()

    return {
        "api_key": api_key,
        "base_url": base_url,
        "image_model": image_model,
        "proxy_url": proxy_url,
    }


def build_editorial_prompt(scene: str, article_title: str = "") -> str:
    """Wrap an article-specific narrative scene into the locked editorial magazine style."""
    clean_scene = scene.strip()
    if article_title.strip():
        clean_scene = f"Editorial visual concept for an article about '{article_title.strip()}' (depict purely through visual metaphor with zero text): {clean_scene}"
    return EDITORIAL_STYLE_TEMPLATE.format(scene=clean_scene)


def fit_cover_16_9(raw_bytes: bytes, target_size: tuple[int, int] = TARGET_COVER_SIZE) -> bytes:
    """Center-crop any landscape image to exact 16:9 and resize cleanly to 1280x720 PNG."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        target_w, target_h = target_size
        target_ratio = target_w / target_h
        src_ratio = w / h

        if src_ratio > target_ratio:
            # Too wide -> crop left/right symmetrically
            new_w = int(round(h * target_ratio))
            left = (w - new_w) // 2
            cropped = rgb.crop((left, 0, left + new_w, h))
        elif src_ratio < target_ratio:
            # Too tall (e.g., 1536x1024 3:2) -> crop top/bottom symmetrically
            new_h = int(round(w / target_ratio))
            top = (h - new_h) // 2
            cropped = rgb.crop((0, top, w, top + new_h))
        else:
            cropped = rgb

        resized = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def request_openai_image(
    prompt: str,
    api_key: str,
    base_url: str = DEFAULT_OPENAI_BASE_URL,
    model: str = DEFAULT_IMAGE_MODEL,
    size: str = "1536x1024",
    quality: str = "high",
    proxy_url: str = "",
    timeout: int = 120,
) -> bytes:
    """Call OpenAI `/v1/images/generations` and return raw image bytes (secret-redacted errors)."""
    if not api_key:
        raise ValueError(
            "未配置 OpenAI API Key。请在 config/credentials.local.yaml 的 openai.api_key 中填入，"
            "或设置环境变量 OPENAI_API_KEY。"
        )

    endpoint = f"{base_url.rstrip('/')}/images/generations"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "n": 1,
        "size": size,
        "quality": quality,
        "output_format": "png",
    }
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

    try:
        resp = requests.post(endpoint, headers=headers, json=payload, proxies=proxies, timeout=timeout)
    except requests.RequestException as exc:
        raise RuntimeError(f"连接生图接口失败: {redact_openai_secret(str(exc), api_key)}") from None

    if resp.status_code >= 400:
        err_preview = redact_openai_secret(resp.content.decode("utf-8", errors="replace")[:500], api_key)
        raise RuntimeError(f"生图接口返回 HTTP {resp.status_code}: {err_preview}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise RuntimeError(f"生图接口响应不是合法 JSON: {exc}") from None

    items = data.get("data") or []
    if not items or not isinstance(items, list):
        raise RuntimeError("生图接口返回空 data 列表。")

    first = items[0]
    if first.get("b64_json"):
        return base64.b64decode(first["b64_json"])
    if first.get("url"):
        try:
            dl = requests.get(first["url"], proxies=proxies, timeout=timeout)
            dl.raise_for_status()
            return dl.content
        except requests.RequestException as exc:
            raise RuntimeError(f"下载生成图片失败: {redact_openai_secret(str(exc), api_key)}") from None

    raise RuntimeError("生图响应中既无 b64_json 也无 url 字段。")


def main() -> int:
    parser = argparse.ArgumentParser(description="使用 OpenAI 最新生图模型生成杂志编辑部风格封面")
    parser.add_argument("--dir", required=True, type=Path, help="文章目录，例如 articles/2026-12-04-enterprise-ai-transformation")
    parser.add_argument("--scene", default="", help="本篇专属故事画面与隐喻描述（建议英文或中英混合，聚焦画面不要写文字）")
    parser.add_argument("--scene-file", type=Path, default=None, help="从文本文件读取画面描述")
    parser.add_argument("--model", default="", help="覆盖默认生图模型（默认读配置，缺省 gpt-image-2.6-sunburst）")
    parser.add_argument("--quality", default="high", choices=["low", "medium", "high", "auto"], help="生图质量档位")
    parser.add_argument("--size", default="1536x1024", help="生图尺寸（默认 1536x1024，生成后居中裁为 1280x720）")
    parser.add_argument("--output", default="cover.png", help="输出文件名（写入 assets/ 下，默认 cover.png）")
    parser.add_argument("--credentials", type=Path, default=None, help="凭证配置文件路径")
    parser.add_argument("--prompt-only", action="store_true", help="仅打印完整编辑部风 Prompt（适合手动复制到 ChatGPT 网页订阅生图）")
    parser.add_argument("--dry-run", action="store_true", help="仅校验配置与 Prompt，不发起网络请求")
    args = parser.parse_args()

    article_dir = args.dir.resolve()
    if not article_dir.exists():
        print(f"❌ 目录不存在: {article_dir}", file=sys.stderr)
        return 2

    scene = args.scene.strip()
    if args.scene_file:
        scene = args.scene_file.read_text(encoding="utf-8").strip()
    if not scene:
        print("❌ 请通过 --scene 或 --scene-file 提供画面叙事描述。", file=sys.stderr)
        return 2

    article_title = ""
    try:
        meta = load_metadata(article_dir)
        article_title = str(meta.get("title", "")).strip()
    except Exception:
        pass

    prompt = build_editorial_prompt(scene, article_title=article_title)

    if args.prompt_only:
        print(prompt)
        return 0

    cfg = load_openai_config(args.credentials)
    model = args.model.strip() or cfg["image_model"]

    if args.dry_run:
        has_key = "已配置" if cfg["api_key"] else "未配置（请填入 config/credentials.local.yaml）"
        print(f"DRY-RUN | model={model} | base_url={cfg['base_url']} | size={args.size} | quality={args.quality} | api_key={has_key}")
        print("-" * 64)
        print(prompt)
        return 0 if cfg["api_key"] else 1

    try:
        raw_bytes = request_openai_image(
            prompt=prompt,
            api_key=cfg["api_key"],
            base_url=cfg["base_url"],
            model=model,
            size=args.size,
            quality=args.quality,
            proxy_url=cfg["proxy_url"],
        )
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1

    cover_bytes = fit_cover_16_9(raw_bytes, TARGET_COVER_SIZE)
    assets_dir = article_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    out_path = assets_dir / args.output
    out_path.write_bytes(cover_bytes)

    if args.output == "cover.png":
        prompt_record = assets_dir / "cover_prompt.txt"
        prompt_record.write_text(
            f"MODEL: {model}\nSIZE: {args.size} -> 1280x720\nQUALITY: {args.quality}\n\n{prompt}\n",
            encoding="utf-8",
        )

    print(f"✅ 编辑部风格封面已生成: {out_path} (1280x720, model={model})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

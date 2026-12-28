#!/usr/bin/env python3
"""Render SVG cover and inline diagrams to crisp 2x PNGs."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image


def render_one_svg(svg_path: Path, png_path: Path, width: int | None = None) -> tuple[int, int]:
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        cmd = [rsvg, "-f", "png", "-o", str(png_path)]
        if width:
            cmd.extend(["-w", str(width)])
        else:
            cmd.extend(["-z", "2"])
        cmd.append(str(svg_path))
        subprocess.run(cmd, check=True)
    else:
        import cairosvg

        kwargs: dict[str, object] = {"url": str(svg_path), "write_to": str(png_path)}
        if width:
            kwargs["output_width"] = width
        else:
            kwargs["scale"] = 2.0
        cairosvg.svg2png(**kwargs)

    with Image.open(png_path) as img:
        return img.size


def render_article_svgs(article_dir: Path) -> list[tuple[Path, tuple[int, int]]]:
    assets_dir = article_dir / "assets"
    if not assets_dir.exists():
        return []
    rendered: list[tuple[Path, tuple[int, int]]] = []
    has_ai_cover = (assets_dir / "cover_prompt.txt").exists() and (assets_dir / "cover.png").exists()
    for svg_path in sorted(assets_dir.glob("*.svg")):
        if svg_path.stem == "cover" and has_ai_cover:
            continue
        png_path = svg_path.with_suffix(".png")
        target_width = 1280 if svg_path.stem == "cover" else 1360
        size = render_one_svg(svg_path, png_path, width=target_width)
        rendered.append((png_path, size))
    return rendered


def main() -> int:
    parser = argparse.ArgumentParser(description="将文章 assets/*.svg 渲染为高清 PNG")
    parser.add_argument("article_dir", type=Path, help="文章目录，例如 articles/2026-12-01-mcp-supply-chain")
    args = parser.parse_args()

    if not args.article_dir.exists():
        print(f"❌ 目录不存在: {args.article_dir}", file=sys.stderr)
        return 2

    results = render_article_svgs(args.article_dir)
    if not results:
        print("未在 assets/ 目录找到任何 .svg 文件。")
        return 0
    for png_path, (w, h) in results:
        print(f"✅ 渲染完成: {png_path} ({w}x{h})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Shared utilities and single-source-of-truth helpers for WeChat v2.0 pipeline."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BRAND_CONFIG_PATH = PROJECT_ROOT / "config" / "brand.yaml"
SOURCES_CONFIG_PATH = PROJECT_ROOT / "config" / "sources.yaml"
CREDENTIALS_LOCAL_PATH = PROJECT_ROOT / "config" / "credentials.local.yaml"
CREDENTIALS_PATH = PROJECT_ROOT / "config" / ".env.credentials.yaml"


def resolve_credentials_path() -> Path:
    """Prefer macOS-Finder-friendly credentials.local.yaml, fallback to .env.credentials.yaml."""
    if CREDENTIALS_LOCAL_PATH.exists():
        return CREDENTIALS_LOCAL_PATH
    if CREDENTIALS_PATH.exists():
        return CREDENTIALS_PATH
    return CREDENTIALS_LOCAL_PATH

EXPECTED_SCHEMA_VERSION = "2.0"

SOURCE_SECTION_RE = re.compile(
    r"(?im)^##\s*(?:参考信源|参考资料|信源|References)\s*$.*\Z",
    re.DOTALL,
)
FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
URL_RE = re.compile(r"https?://[^\s)\]>\"']+")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"配置文件格式非法（应为 YAML 映射）: {path}")
    return data


def load_brand_config(path: Path = BRAND_CONFIG_PATH) -> dict[str, Any]:
    cfg = load_yaml(path)
    version = str(cfg.get("schema_version", "")).strip()
    if version != EXPECTED_SCHEMA_VERSION:
        raise ValueError(
            f"brand.yaml schema_version={version!r} 不受支持，期望 {EXPECTED_SCHEMA_VERSION!r}（Fail-Closed）"
        )
    return cfg


def load_metadata(article_dir: Path) -> dict[str, Any]:
    meta_path = article_dir / "metadata.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"缺少 metadata.json: {meta_path}")
    with meta_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"metadata.json 格式非法: {meta_path}")
    return data


def strip_code_and_sources(md_text: str) -> str:
    """Remove fenced code blocks and reference section for prose-only checks."""
    text = SOURCE_SECTION_RE.sub("", md_text)
    text = FENCED_CODE_RE.sub("", text)
    text = IMAGE_RE.sub("", text)
    # Remove custom directive fences (including optional custom titles) but keep inner text
    text = re.sub(r"(?m)^:::(?:[a-zA-Z0-9_-]+(?:[ \t]+.*)?)?\s*$", "", text)
    return text


def count_prose_chars(md_text: str) -> int:
    """Single unified Chinese prose character counter (excludes code blocks, images, and reference URLs)."""
    prose = strip_code_and_sources(md_text)
    return len(CJK_RE.findall(prose))


def extract_local_images(md_text: str) -> list[str]:
    """Return ordered unique local image paths referenced in Markdown."""
    seen: set[str] = set()
    result: list[str] = []
    for _alt, src in IMAGE_RE.findall(md_text):
        src = src.strip()
        if src.startswith(("http://", "https://", "data:")):
            continue
        if src not in seen:
            seen.add(src)
            result.append(src)
    return result


def extract_source_urls(md_text: str) -> list[str]:
    """Extract primary source URLs from the reference section."""
    m = SOURCE_SECTION_RE.search(md_text)
    if not m:
        return []
    return list(dict.fromkeys(URL_RE.findall(m.group(0))))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def find_cover_path(article_dir: Path) -> Path | None:
    for rel in ("assets/cover.png", "cover.png", "assets/cover.jpg", "cover.jpg"):
        p = article_dir / rel
        if p.exists():
            return p
    return None


def compute_article_fingerprints(article_dir: Path) -> dict[str, str]:
    """Compute SHA-256 fingerprints for all canonical inputs + compiled output + referenced media."""
    fps: dict[str, str] = {}
    for rel in ("metadata.json", "article.md", "article.html"):
        p = article_dir / rel
        if p.exists():
            fps[rel] = sha256_file(p)
    cover = find_cover_path(article_dir)
    if cover is not None:
        fps[cover.relative_to(article_dir).as_posix()] = sha256_file(cover)
    md_path = article_dir / "article.md"
    if md_path.exists():
        md_text = md_path.read_text(encoding="utf-8")
        for img_rel in extract_local_images(md_text):
            img_path = article_dir / img_rel
            if img_path.exists():
                fps[img_rel] = sha256_file(img_path)
    return fps

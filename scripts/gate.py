#!/usr/bin/env python3
"""Fail-Closed Gate & Fingerprint Signer (v2.0).

Design principles:
- Fail-Closed: unknown schema_version, missing files, or stale HTML = HARD FAIL.
- Deterministic SSOT: verifies article.html matches fresh compilation of article.md.
- Rational Anti-AI: hard-blocks AI road-signs & empty jargon; uses frequency threshold
  for contrast pivots; warns on mobile wall-of-text paragraphs.
- Issues SHA-256 fingerprints consumed by wechat_push.py (no --force bypass).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    BRAND_CONFIG_PATH,
    EXPECTED_SCHEMA_VERSION,
    compute_article_fingerprints,
    count_prose_chars,
    extract_local_images,
    extract_source_urls,
    find_cover_path,
    load_brand_config,
    load_metadata,
    strip_code_and_sources,
)
from compile_wechat import compile_markdown_to_wechat_html

HARD_CLICHES = [
    "值得注意的是",
    "需要指出的是",
    "不可否认的是",
    "从某种意义上说",
    "总而言之",
    "综上所述",
    "由此可见",
    "不难发现",
    "毋庸置疑",
    "赋能",
    "抓手",
    "闭环",
    "组合拳",
    "底层逻辑",
    "顶层设计",
    "认知跃迁",
    "降本增效",
    "技术底座",
    "重塑行业格局",
]

PIVOT_PATTERNS = [
    re.compile(r"不是[^，。！？\n]{1,24}[，,]?\s*而是"),
    re.compile(r"并非[^，。！？\n]{1,24}[，,]\s*而是"),
    re.compile(r"与其说[^，。！？\n]{1,24}[，,]?\s*不如说"),
    re.compile(r"你以为[^，。！？\n]{1,24}[，,]?\s*其实"),
]

FORBIDDEN_HTML_TOKENS = [
    ("<div", "包含禁用标签 <div>"),
    ("<style", "包含禁用标签 <style>"),
    ("class=", "包含禁用属性 class="),
    ("<!doctype", "包含禁用声明 DOCTYPE"),
    ("<!--", "包含 HTML 注释"),
    ("<ul", "包含禁用标签 <ul>"),
    ("<li", "包含禁用标签 <li>"),
    ("display:flex", "包含不兼容布局 display:flex"),
    ("display: grid", "包含不兼容布局 display:grid"),
    ("display:grid", "包含不兼容布局 display:grid"),
    ("gradient(", "包含不兼容样式 gradient()"),
]


@dataclass
class CheckResult:
    name: str
    severity: str  # "hard" | "advisory"
    status: str    # "pass" | "fail" | "warn"
    detail: str


def run_gate(
    article_dir: Path,
    brand_path: Path = BRAND_CONFIG_PATH,
    write_outputs: bool = True,
) -> dict[str, Any]:
    article_dir = article_dir.resolve()
    checks: list[CheckResult] = []

    # 1. Load brand config (Fail-Closed on schema_version)
    try:
        brand_cfg = load_brand_config(brand_path)
        checks.append(CheckResult("brand_schema", "hard", "pass", f"schema_version={EXPECTED_SCHEMA_VERSION}"))
    except Exception as exc:
        checks.append(CheckResult("brand_schema", "hard", "fail", str(exc)))
        return _finalize(article_dir, checks, {}, write_outputs)

    rules = brand_cfg["rules"]

    # 2. Metadata validation (Fail-Closed)
    try:
        meta = load_metadata(article_dir)
    except Exception as exc:
        checks.append(CheckResult("metadata_load", "hard", "fail", str(exc)))
        return _finalize(article_dir, checks, {}, write_outputs)

    meta_ver = str(meta.get("schema_version", "")).strip()
    if meta_ver != EXPECTED_SCHEMA_VERSION:
        checks.append(
            CheckResult(
                "metadata_schema",
                "hard",
                "fail",
                f"metadata.schema_version={meta_ver!r} 不合法，必须为 {EXPECTED_SCHEMA_VERSION!r}",
            )
        )
    else:
        checks.append(CheckResult("metadata_schema", "hard", "pass", f"schema_version={meta_ver}"))

    required_fields = ["title", "digest", "column", "status", "date"]
    missing = [k for k in required_fields if not str(meta.get(k, "")).strip()]
    if missing:
        checks.append(CheckResult("metadata_fields", "hard", "fail", f"缺少必填字段: {', '.join(missing)}"))
    else:
        checks.append(CheckResult("metadata_fields", "hard", "pass", "必填字段完整"))

    title = str(meta.get("title", "")).strip()
    digest = str(meta.get("digest", "")).strip()
    col_key = str(meta.get("column", "")).strip()
    columns_cfg = rules["columns"]

    if col_key not in columns_cfg:
        checks.append(
            CheckResult(
                "column_valid",
                "hard",
                "fail",
                f"未知栏目 column={col_key!r}，允许值: {', '.join(columns_cfg.keys())}",
            )
        )
    else:
        checks.append(CheckResult("column_valid", "hard", "pass", f"column={col_key}"))

    # 3. Title & Digest rules
    title_max = int(rules["title_max_chars"])
    deixis_head = int(rules["title_deixis_head"])
    deixis_chars = list(rules["title_deixis"])
    title_errors: list[str] = []
    if len(title) > title_max:
        title_errors.append(f"标题 {len(title)} 字 > 上限 {title_max}")
    head_slice = title[:deixis_head]
    hit_deixis = [ch for ch in deixis_chars if ch in head_slice]
    if hit_deixis:
        title_errors.append(f"前 {deixis_head} 字含光杆指代词: {'/'.join(hit_deixis)}")
    if title_errors:
        checks.append(CheckResult("title_rules", "hard", "fail", "；".join(title_errors)))
    else:
        checks.append(CheckResult("title_rules", "hard", "pass", f"标题 {len(title)}/{title_max} 字，无光杆指代"))

    digest_max = int(rules["digest_max_chars"])
    if len(digest) > digest_max:
        checks.append(CheckResult("digest_length", "hard", "fail", f"摘要 {len(digest)} 字 > 上限 {digest_max}"))
    else:
        checks.append(CheckResult("digest_length", "hard", "pass", f"摘要 {len(digest)}/{digest_max} 字"))

    # 4. Article Markdown checks
    md_path = article_dir / "article.md"
    if not md_path.exists():
        checks.append(CheckResult("article_md_exists", "hard", "fail", "缺少 article.md"))
        return _finalize(article_dir, checks, {}, write_outputs)

    md_text = md_path.read_text(encoding="utf-8")
    char_count = count_prose_chars(md_text)

    if col_key in columns_cfg:
        col_rule = columns_cfg[col_key]
        h_min, h_max = int(col_rule["hard_min"]), int(col_rule["hard_max"])
        s_min, s_max = int(col_rule["soft_min"]), int(col_rule["soft_max"])
        if char_count < h_min or char_count > h_max:
            checks.append(
                CheckResult(
                    "word_count",
                    "hard",
                    "fail",
                    f"纯汉字 {char_count} 超出栏目 {col_key} 硬区间 [{h_min}, {h_max}]",
                )
            )
        elif char_count < s_min or char_count > s_max:
            checks.append(
                CheckResult(
                    "word_count",
                    "advisory",
                    "warn",
                    f"纯汉字 {char_count} 略超出推荐软区间 [{s_min}, {s_max}]（不拦发布，确认信息密度即可）",
                )
            )
        else:
            checks.append(
                CheckResult(
                    "word_count",
                    "hard",
                    "pass",
                    f"纯汉字 {char_count}（栏目 {col_key} 推荐区间 [{s_min}, {s_max}]）",
                )
            )

    # 5. Prose anti-AI quality checks
    prose = strip_code_and_sources(md_text)
    cliche_hits = [w for w in HARD_CLICHES if w in prose]
    if cliche_hits:
        checks.append(
            CheckResult(
                "prose_cliches",
                "hard",
                "fail",
                f"命中零容忍 AI 套话/空洞黑话: {', '.join(cliche_hits)}",
            )
        )
    else:
        checks.append(CheckResult("prose_cliches", "hard", "pass", "套话/空洞黑话 0 命中"))

    pivot_matches: list[str] = []
    for pat in PIVOT_PATTERNS:
        pivot_matches.extend(m.group(0) for m in pat.finditer(prose))
    max_pivots = int(rules["max_pivot_sentences"])
    if len(pivot_matches) > max_pivots:
        checks.append(
            CheckResult(
                "prose_pivots",
                "hard",
                "fail",
                f"翻案句命中 {len(pivot_matches)} 次 > 上限 {max_pivots}（示例: {pivot_matches[0]}）",
            )
        )
    else:
        checks.append(
            CheckResult(
                "prose_pivots",
                "hard",
                "pass",
                f"翻案句 {len(pivot_matches)}/{max_pivots} 次",
            )
        )

    # Paragraph readability advisory (mobile screen friendliness)
    max_para = int(rules["max_paragraph_chars"])
    long_paras = 0
    for block in re.split(r"\n\s*\n", prose):
        b = block.strip()
        if not b or b.startswith(("#", "-", "*", ">", "|")) or re.match(r"^\d+\.", b):
            continue
        cjk_len = len(re.findall(r"[\u4e00-\u9fff]", b))
        if cjk_len > max_para:
            long_paras += 1
    if long_paras > 0:
        checks.append(
            CheckResult(
                "mobile_paragraph_length",
                "advisory",
                "warn",
                f"有 {long_paras} 个正文段落超过 {max_para} 字，建议在手机端拆段增强呼吸感",
            )
        )
    else:
        checks.append(
            CheckResult("mobile_paragraph_length", "advisory", "pass", f"所有正文段落均 ≤ {max_para} 字")
        )

    # 6. Primary sources check
    source_urls = extract_source_urls(md_text)
    min_sources = int(rules["min_primary_sources"])
    if len(source_urls) < min_sources:
        checks.append(
            CheckResult(
                "primary_sources",
                "hard",
                "fail",
                f"## 参考信源 仅检测到 {len(source_urls)} 条 URL，要求至少 {min_sources} 条一手链接",
            )
        )
    else:
        checks.append(CheckResult("primary_sources", "hard", "pass", f"已绑定 {len(source_urls)} 条一手信源 URL"))

    # 7. Cover & inline image integrity
    cover = find_cover_path(article_dir)
    if cover is None:
        checks.append(CheckResult("cover_image", "hard", "fail", "缺少封面图（assets/cover.png 或 cover.png）"))
    else:
        try:
            with Image.open(cover) as im:
                w, h = im.size
            min_w = int(rules["cover_min_width"])
            min_h = int(rules["cover_min_height"])
            if w < min_w or h < min_h:
                checks.append(
                    CheckResult(
                        "cover_image",
                        "hard",
                        "fail",
                        f"封面尺寸 {w}x{h} 小于最小要求 {min_w}x{min_h}",
                    )
                )
            else:
                checks.append(CheckResult("cover_image", "hard", "pass", f"{cover.name} ({w}x{h})"))
        except Exception as exc:
            checks.append(CheckResult("cover_image", "hard", "fail", f"封面图损坏: {exc}"))

    local_imgs = extract_local_images(md_text)
    missing_imgs: list[str] = []
    for rel in local_imgs:
        p = article_dir / rel
        if not p.exists():
            missing_imgs.append(rel)
        else:
            try:
                with Image.open(p) as im:
                    im.verify()
            except Exception:
                missing_imgs.append(f"{rel}(损坏)")
    if missing_imgs:
        checks.append(
            CheckResult("inline_images", "hard", "fail", f"正文图片缺失或损坏: {', '.join(missing_imgs)}")
        )
    else:
        checks.append(
            CheckResult("inline_images", "hard", "pass", f"正文引用 {len(local_imgs)} 张本地图片全部就绪")
        )

    # 8. Red-team review presence (advisory)
    rt_path = article_dir / "redteam_review.md"
    if rt_path.exists() and rt_path.stat().st_size > 80:
        checks.append(CheckResult("redteam_review", "advisory", "pass", "已存在独立红队审校记录"))
    else:
        checks.append(
            CheckResult("redteam_review", "advisory", "warn", "缺少 redteam_review.md，建议完成独立红队审校后再推")
        )

    # 9. Compiled HTML existence, SSOT deterministic match, and WeChat safety check
    html_path = article_dir / "article.html"
    if not html_path.exists():
        checks.append(CheckResult("html_compiled", "hard", "fail", "缺少 article.html，请先运行 compile_wechat.py"))
    else:
        actual_html = html_path.read_text(encoding="utf-8")
        try:
            expected_html = compile_markdown_to_wechat_html(md_text, meta, brand_cfg)
            if actual_html != expected_html:
                checks.append(
                    CheckResult(
                        "html_ssot_match",
                        "hard",
                        "fail",
                        "article.html 与最新编译结果不一致（可能被手工改过或未重新编译），请重跑 compile_wechat.py",
                    )
                )
            else:
                checks.append(CheckResult("html_ssot_match", "hard", "pass", "article.html 与 SSOT 编译结果严格一致"))
        except Exception as exc:
            checks.append(CheckResult("html_ssot_match", "hard", "fail", f"重新编译失败: {exc}"))

        # Strip official WeChat native <mp-common-profile> tag before scanning forbidden class= attributes
        sanitized_for_compat = re.sub(
            r'<mp-common-profile\b[^>]*class="js_uneditable custom_select_card mp_profile_iframe"[^>]*>\s*</mp-common-profile>',
            "",
            actual_html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        lower_html = sanitized_for_compat.lower()
        html_violations = [msg for tok, msg in FORBIDDEN_HTML_TOKENS if tok in lower_html]
        # Catch broken style="..." attributes caused by unescaped double quotes (e.g. font-family: "PingFang SC")
        if re.search(r'style="[^"]*font-family:[^";]*"', actual_html):
            html_violations.append("存在未转义双引号截断 style 属性的语法错误")
        if html_violations:
            checks.append(CheckResult("html_wechat_compat", "hard", "fail", "；".join(html_violations)))
        else:
            checks.append(
                CheckResult("html_wechat_compat", "hard", "pass", "零 div/style/class/flex/grid/ul-li/注释")
            )

    fingerprints = compute_article_fingerprints(article_dir)
    return _finalize(article_dir, checks, fingerprints, write_outputs)


def _finalize(
    article_dir: Path,
    checks: list[CheckResult],
    fingerprints: dict[str, str],
    write_outputs: bool,
) -> dict[str, Any]:
    hard_fails = [c for c in checks if c.severity == "hard" and c.status == "fail"]
    warns = [c for c in checks if c.status == "warn"]
    overall = "fail" if hard_fails else "pass"

    result: dict[str, Any] = {
        "schema_version": EXPECTED_SCHEMA_VERSION,
        "article_slug": article_dir.name,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": overall,
        "hard_fail_count": len(hard_fails),
        "warn_count": len(warns),
        "checks": [asdict(c) for c in checks],
        "fingerprints": fingerprints,
    }

    if write_outputs:
        (article_dir / "gate_result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        log_lines = [
            f"GATE RESULT: {overall.upper()} ({article_dir.name})",
            f"Checked at : {result['checked_at']}",
            f"Summary    : hard_fail={len(hard_fails)}, warn={len(warns)}, total={len(checks)}",
            "-" * 64,
        ]
        for c in checks:
            icon = {"pass": "✅", "fail": "❌", "warn": "⚠️"}[c.status]
            log_lines.append(f"{icon} [{c.severity:8s}] {c.name:24s} | {c.detail}")
        (article_dir / "gate.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Fail-Closed 门禁与指纹签发 (v2.0)")
    parser.add_argument("article_dir", type=Path, help="文章目录")
    parser.add_argument("--no-write", action="store_true", help="只打印结果不写 gate_result.json / gate.log")
    args = parser.parse_args()

    if not args.article_dir.exists():
        print(f"❌ 目录不存在: {args.article_dir}", file=sys.stderr)
        return 2

    res = run_gate(args.article_dir, write_outputs=not args.no_write)
    for c in res["checks"]:
        icon = {"pass": "✅", "fail": "❌", "warn": "⚠️"}[c["status"]]
        print(f"{icon} [{c['severity']:8s}] {c['name']:24s} | {c['detail']}")
    print("-" * 64)
    print(f"门禁结果: {res['status'].upper()} (hard_fail={res['hard_fail_count']}, warn={res['warn_count']})")
    return 0 if res["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())

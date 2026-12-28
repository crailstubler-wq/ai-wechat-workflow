"""Automated tests including negative-injection checks for WeChat v2.0 pipeline."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from common import count_prose_chars
from compile_wechat import compile_article_dir, compile_markdown_to_wechat_html
from gate import run_gate
from preview import build_preview
from wechat_push import WeChatClient, push_article, rewrite_html_image_urls, verify_preflight_gate


def _make_sample_dir(base: Path) -> Path:
    art = base / "2026-12-01-sample-test"
    assets = art / "assets"
    assets.mkdir(parents=True)

    # Create valid cover and inline figure
    Image.new("RGB", (1280, 720), color=(15, 23, 42)).save(assets / "cover.png")
    Image.new("RGB", (1200, 600), color=(248, 250, 252)).save(assets / "fig1.png")

    meta = {
        "schema_version": "2.0",
        "title": "装了 MCP 插件，开发机可能正在裸奔",
        "digest": "从 CVE-2025-6514 拆解 AI Agent 接入外部工具的失控路径与隔离清单。",
        "column": "brief",
        "author": "测试作者",
        "date": "2026-12-01",
        "status": "final",
    }
    (art / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Build >= 1000 CJK chars clean prose without clichés
    para = (
        "你在本地配置文件里复制了五行参数，把外部工具接进智能体客户端。"
        "握手还没结束，服务端返回的恶意地址字段未经清洗就被送进本地命令行解析器，"
        "攻击者立刻继承当前登录用户的全部读写权限，读取密钥与环境配置。"
    )
    body = "\n\n".join(
        [
            ":::tldr\n- **发生了什么**：远程代理包存在命令注入。\n- **怎么防**：立刻升级并套容器沙箱。\n:::",
            "## 第一章 事故现场拆解",
            para,
            para,
            para,
            "![图 1：测试架构图](assets/fig1.png)",
            "## 第二章 最小权限隔离",
            para,
            para,
            para,
            para,
            para,
            para,
            para,
            para,
            ":::checklist\n- **升级版本**：锁定安全版本并校验哈希。\n- **开启确认**：高危发信与写库动作强制二次确认。\n:::",
            "## 参考信源",
            "- [NVD CVE-2025-6514](https://nvd.nist.gov/vuln/detail/CVE-2025-6514)",
        ]
    )
    (art / "article.md").write_text(body, encoding="utf-8")
    (art / "redteam_review.md").write_text("# 红队审校\n\n已对照一手源核验版本号与机制，未发现事实加码与套话，可放行。", encoding="utf-8")
    return art


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wechat_v2_test_"))
        self.art = _make_sample_dir(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_happy_path_compile_gate_preview_and_dry_run(self) -> None:
        html_path = compile_article_dir(self.art)
        html_text = html_path.read_text(encoding="utf-8")
        self.assertNotIn("<div", html_text.lower())
        self.assertNotIn("<ul", html_text.lower())
        self.assertIn("<mp-common-profile", html_text)
        self.assertNotIn('"Liberation Mono"', html_text)
        self.assertNotIn('"PingFang SC"', html_text)

        res = run_gate(self.art, write_outputs=True)
        self.assertEqual(res["status"], "pass", msg=json.dumps(res, ensure_ascii=False))

        preview_path = build_preview(self.art)
        self.assertTrue(preview_path.exists())
        self.assertIn("2.35:1", preview_path.read_text(encoding="utf-8"))

        dry = push_article(self.art, dry_run=True)
        self.assertEqual(dry["mode"], "dry_run")
        self.assertEqual(dry["inline_images_to_upload"], ["assets/fig1.png"])

    def test_fail_closed_on_unknown_schema_version(self) -> None:
        compile_article_dir(self.art)
        meta_path = self.art / "metadata.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["schema_version"] = "v4"
        meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

        res = run_gate(self.art, write_outputs=True)
        self.assertEqual(res["status"], "fail")
        failed = {c["name"] for c in res["checks"] if c["status"] == "fail"}
        self.assertIn("metadata_schema", failed)

    def test_negative_injection_cliche_and_pivot_overflow(self) -> None:
        md_path = self.art / "article.md"
        text = md_path.read_text(encoding="utf-8")
        injected = text.replace(
            "## 第二章 最小权限隔离",
            "## 第二章 最小权限隔离\n\n值得注意的是，这不是能力问题，而是架构问题。这不是偶然，而是必然。这也不是小事，而是大事。",
        )
        md_path.write_text(injected, encoding="utf-8")
        compile_article_dir(self.art)

        res = run_gate(self.art, write_outputs=True)
        self.assertEqual(res["status"], "fail")
        failed = {c["name"] for c in res["checks"] if c["status"] == "fail"}
        self.assertIn("prose_cliches", failed)
        self.assertIn("prose_pivots", failed)

    def test_negative_injection_manual_html_tamper_fails_gate_and_push(self) -> None:
        compile_article_dir(self.art)
        res = run_gate(self.art, write_outputs=True)
        self.assertEqual(res["status"], "pass")

        # Tamper HTML with forbidden <div>
        html_path = self.art / "article.html"
        html_path.write_text(html_path.read_text(encoding="utf-8") + '<div style="color:#ff00ff">hack</div>', encoding="utf-8")

        # Push preflight must reject due to fingerprint mismatch
        with self.assertRaises(RuntimeError):
            verify_preflight_gate(self.art)

        # Re-running gate must also reject due to SSOT drift & forbidden <div>
        res2 = run_gate(self.art, write_outputs=True)
        self.assertEqual(res2["status"], "fail")
        failed = {c["name"] for c in res2["checks"] if c["status"] == "fail"}
        self.assertIn("html_ssot_match", failed)
        self.assertIn("html_wechat_compat", failed)

    def test_push_rejects_draft_status(self) -> None:
        meta_path = self.art / "metadata.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["status"] = "draft"
        meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        compile_article_dir(self.art)
        run_gate(self.art, write_outputs=True)

        with self.assertRaises(RuntimeError):
            verify_preflight_gate(self.art)

    def test_rewrite_inline_image_urls(self) -> None:
        raw = '<p>hi</p><img src="assets/fig1.png" alt="a" /><img src="https://existing/x.png" />'
        rewritten = rewrite_html_image_urls(raw, {"assets/fig1.png": "https://mmbiz.qpic.cn/mmbiz_png/abc/0"})
        self.assertIn('src="https://mmbiz.qpic.cn/mmbiz_png/abc/0"', rewritten)
        self.assertIn('src="https://existing/x.png"', rewritten)

    def test_unified_word_count_excludes_code_and_sources(self) -> None:
        sample = "测试正文十个汉字吧。\n```python\n# 这段代码里的中文不计入正文\n```\n## 参考信源\n- [不计入正文的信源标题](https://example.com)\n"
        self.assertEqual(count_prose_chars(sample), 9)

    def test_dark_code_block_and_v21_layout_invariants(self) -> None:
        md = (
            ":::tldr\n- **发生了什么**：测试摘要。\n:::\n\n"
            "## 第一章 测试\n\n"
            '```json\n{\n  "key": "val"\n}\n```\n\n'
            ":::checklist\n- **第一步**：测试动作。\n:::\n"
        )
        from common import load_brand_config

        cfg = load_brand_config()
        out = compile_markdown_to_wechat_html(md, {"column": "deep"}, cfg)
        self.assertIn("#111827", out)
        self.assertIn("&nbsp;&nbsp;", out)
        self.assertIn("<br />", out)
        self.assertNotIn("深度拆解", out)
        self.assertNotIn("TL;DR", out)
        self.assertNotIn("ACTION CHECKLIST", out)
        self.assertIn("<mp-common-profile", out)

    def test_takeaways_card_default_and_custom_title(self) -> None:
        from common import load_brand_config

        cfg = load_brand_config()
        md_default = ":::takeaways\n- **对开发者**：推理成本下降改变架构选择。\n:::\n"
        out_default = compile_markdown_to_wechat_html(md_default, {"column": "brief"}, cfg)
        self.assertIn("这件事跟你有什么关系", out_default)
        self.assertIn("对开发者", out_default)

        md_custom = ":::takeaways 接下来盯这 3 个信号\n- **开源生态**：观察小模型基准复现。\n:::\n"
        out_custom = compile_markdown_to_wechat_html(md_custom, {"column": "brief"}, cfg)
        self.assertIn("接下来盯这 3 个信号", out_custom)
        self.assertNotIn("这件事跟你有什么关系", out_custom)
        self.assertEqual(count_prose_chars(md_custom), 13)

    def test_redact_secrets_in_error_messages(self) -> None:
        client = object.__new__(WeChatClient)
        leaked = "url: /cgi-bin/token?appid=wx123&secret=supersecret999&access_token=tok_abc_123)"
        cleaned = client._redact(leaked)
        self.assertNotIn("supersecret999", cleaned)
        self.assertNotIn("tok_abc_123", cleaned)
        self.assertIn("secret=***REDACTED***", cleaned)
        self.assertIn("access_token=***REDACTED***", cleaned)

    def test_gen_cover_redaction_and_16_9_crop(self) -> None:
        import io
        from PIL import Image
        from gen_cover import build_editorial_prompt, fit_cover_16_9, redact_openai_secret

        leaked = "Authorization: Bearer sk-proj-abc1234567890xyz failed"
        cleaned = redact_openai_secret(leaked, api_key="sk-proj-abc1234567890xyz")
        self.assertNotIn("sk-proj-abc1234567890xyz", cleaned)
        self.assertIn("***REDACTED***", cleaned)

        prompt = build_editorial_prompt("A manager guiding scattered amber notes into a cobalt track.")
        self.assertIn("The Economist", prompt)
        self.assertIn("NO text", prompt)

        buf = io.BytesIO()
        Image.new("RGB", (1536, 1024), color=(11, 17, 32)).save(buf, format="PNG")
        out_bytes = fit_cover_16_9(buf.getvalue())
        with Image.open(io.BytesIO(out_bytes)) as out_im:
            self.assertEqual(out_im.size, (1280, 720))

    def test_render_svg_preserves_ai_generated_cover(self) -> None:
        from PIL import Image
        from render_svg import render_article_svgs

        with tempfile.TemporaryDirectory() as tmp:
            art = Path(tmp)
            assets = art / "assets"
            assets.mkdir()
            (assets / "cover.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720"></svg>',
                encoding="utf-8",
            )
            ai_cover = assets / "cover.png"
            Image.new("RGB", (1280, 720), color=(29, 78, 216)).save(ai_cover, format="PNG")
            before_bytes = ai_cover.read_bytes()
            (assets / "cover_prompt.txt").write_text("MODEL: gpt-image-2.6-sunburst\n", encoding="utf-8")

            rendered = render_article_svgs(art)
            self.assertEqual(rendered, [])
            self.assertEqual(ai_cover.read_bytes(), before_bytes)


if __name__ == "__main__":
    unittest.main()

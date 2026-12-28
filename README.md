# AI 驱动的公众号运营工作流 · v2.1 可运行工作台

一套**编译型、极简技术专栏风、接入 `blader/humanizer` 去 AI 化、Fail-Closed 强门禁**的微信公众号自动化选题、写作、制图、视频科普与推送系统（以「六一的 AI 人生记录仪」为原型真机实测跑通）。

> **公开脱敏声明**：本仓库**不包含**任何真实 API 凭据、公众号 AppID / 原始 ID、`data-id`、头像 URL、本地绝对路径、真实 `media_id` 或网络出口 IP。所有个人与账号字段均已替换为占位符（见文末脱敏表），配置 `config/credentials.local.yaml` 与 `config/brand.yaml` 后即可直接复用。

---

## v2.1 核心能力（可直接运行）

| 模块 | 文件 | 作用 |
|------|------|------|
| **自动选题雷达 + 一手归档** | `scripts/radar.py`、`scripts/fetch_source.py` | 扫描一手 AI / 网安源并按信号分排序；一键抓原文归档至 `data/sources/` |
| **双骨架写稿 + 去 AI 化** | `AGENTS.md`、`docs/EDITORIAL_PLAYBOOK.md` | 骨架 A（攻防实战 → `:::checklist`）/ 骨架 B（趋势与模型解读 → `:::takeaways`）；接入 `blader/humanizer` v4.0.0 结构级重写 + 独立红队审校 |
| **杂志版画封面 + 极简信息图** | `scripts/render_svg.py`、`scripts/gen_cover.py` | SVG → 2x 高清 PNG（1280×720 封面双安全区 + 1360px 宽极简图形化示意图，2–6 字短标签、手机 2 秒扫懂）；保留 OpenAI 生图脚本作备用 |
| **确定性微信编译器** | `scripts/compile_wechat.py` | 单一真源（`article.md` + `metadata.json` + `config/brand.yaml`）→ 微信兼容内联 HTML（零 `<div>`/`<ul>`、黑底防塌陷终端代码块、`&nbsp;`/`<br />` 锁缩进、原生 `<mp-common-profile>` 名片） |
| **一体化本地验收页** | `scripts/preview.py` | 375px 手机阅读态 + `2.35:1`/`1:1` 封面裁切模拟 + 门禁状态 + 红队报告 |
| **Fail-Closed 门禁与安全推送** | `scripts/gate.py`、`scripts/wechat_push.py`、`scripts/draft_manage.py` | 未知 schema 报错、sha256 指纹锁定（无 `--force`）、自动上传正文图与封面、UTF-8 强制解码、全请求脱敏 `secret`/`access_token` |
| **配套科普视频模板** | `templates/video/` | 瑞士编辑风 1920×1080 30fps 动效渲染器 + 豆包 Seed-TTS 3.0 逐句合成（字幕 100% 逐字对齐）+ NumPy 48kHz 程序化配乐与音效 |

---

## 日常 4 步工作流（2 道人工闸）

```bash
# Step 1. 选题雷达 + 归档一手原文（⛔ 闸口 1：确认选题 + 大纲 + 3 个候选标题）
python3 scripts/radar.py --days 7 --top 5 --save
python3 scripts/fetch_source.py <一手原文URL>

# Step 2. 写稿 + humanizer 去 AI 化 + 红队审校 + 制图（肉眼核验 PNG）
python3 scripts/render_svg.py     articles/<YYYY-MM-DD-slug>

# Step 3. 确定性编译 + Fail-Closed 门禁 + 验收页（⛔ 闸口 2：确认 preview.html）
python3 scripts/compile_wechat.py articles/<YYYY-MM-DD-slug>
python3 scripts/gate.py           articles/<YYYY-MM-DD-slug>
python3 scripts/preview.py        articles/<YYYY-MM-DD-slug>
open articles/<YYYY-MM-DD-slug>/preview.html

# Step 4. 改 metadata.status="final" 后重跑编译与门禁，空跑再真推草稿箱
python3 scripts/compile_wechat.py articles/<YYYY-MM-DD-slug>
python3 scripts/gate.py           articles/<YYYY-MM-DD-slug>
python3 scripts/wechat_push.py --dir articles/<YYYY-MM-DD-slug> --dry-run
python3 scripts/wechat_push.py --dir articles/<YYYY-MM-DD-slug>

# 复核草稿箱 / 定向删除旧草稿（不提供批量清空）
python3 scripts/draft_manage.py list --count 5
python3 scripts/draft_manage.py delete <media_id>
```

### 跑全部自测

```bash
python3 -m unittest discover -s tests -v
```

### 首次使用配置

1. 复制 `config/credentials.example.yaml` 为 `config/credentials.local.yaml`（已在 `.gitignore` 中忽略），填入自己的微信 `app_id` / `app_secret`（如使用 `scripts/gen_cover.py` 再填 `openai.api_key`）。
2. 在 `config/brand.yaml` 中替换 `<WECHAT_ID>`、`<DATA_ID>`、`<HEADIMG_URL>` 为你的公众号信息（注意 `font_sans`/`font_mono` **只能用单引号**，避免截断内联 `style="..."`）。
3. 如使用 `templates/video/build_tts.py`，通过环境变量 `VOLC_API_KEY`（或 `VOLC_ENV_FILE` 指向的 `.env`）注入密钥，不要写入代码库。

---

## 目录结构

```text
ai-wechat-workflow/
├── README.md                          # 本文件
├── AGENTS.md                          # ⭐ v2.1 持续更文总规约（人设 / 双骨架 / 极简示意图 / 视频规范）
├── LICENSE                            # MIT
├── .gitignore
├── config/
│   ├── brand.yaml                     # 品牌人设、极简视觉 Token 与名片占位配置（SSOT）
│   ├── sources.yaml                   # AI / 网安一手源雷达清单
│   └── credentials.example.yaml       # 微信与生图凭证模板
├── scripts/                           # 可运行 v2.1 全链路脚本（10 个）
│   ├── common.py                      # 统一纯汉字口径、sha256 指纹与配置加载
│   ├── radar.py                       # 自动选题雷达
│   ├── fetch_source.py                # 一键抓原文归档
│   ├── render_svg.py                  # SVG → 2x 高清 PNG 渲染器
│   ├── gen_cover.py                   # 可选 OpenAI 编辑部封面生图器
│   ├── compile_wechat.py              # Markdown → 微信兼容 HTML 编译器
│   ├── gate.py                        # Fail-Closed 门禁 + 指纹签发
│   ├── preview.py                     # 手机态 + 双比例封面裁切 + 红队报告验收页
│   ├── wechat_push.py                 # 自动上传图床/封面 + 推草稿箱（全请求脱敏）
│   └── draft_manage.py                # 草稿箱盘点与定向删除
├── tests/
│   └── test_pipeline.py               # 端到端、负向注入与脱敏回归测试（12 项）
├── templates/
│   ├── video/                         # ⭐ 配套科普视频模板（TTS + 程序化音频 + 瑞士风动效）
│   ├── wechat-themes/                 # 历史微信排版主题示例
│   └── *.md                           # 选题/写作模板
├── docs/
│   ├── README.md                      # 文档权威源映射与去敏维护规则
│   ├── WORKFLOW.md                    # v2.1 4 步工作流 + 线上复盘防回归清单
│   ├── EDITORIAL_PLAYBOOK.md          # 一线实战写作、去 AI 化与红队审校手册
│   ├── 01-expert-team-architecture.md # [v8.0 归档] 多 Agent 专家团架构与实战案例
│   └── 02-push-incident-review-2026-08-18.md # [v8.0 归档] 推送事故复盘
├── style-guide.md                     # [v8.0 归档] 早期四类风格桶方法论
├── MULTIAGENT_WORKFLOW.md             # [v8.0 归档] 多 Agent 协作规范
├── ADLR_WORKFLOW_REVIEW.md            # [v8.0 归档] 文档漂移审查方法论
├── REFERENCE_LEARNING.md              # [v8.0 归档] 经验沉淀与参考学习法
└── brand-identity/品牌标识材料.md      # 品牌调性参考
```

---

## v8.0 历史方法论（保留参考）

早期迭代沉淀的多 Agent 协作与审查方法论完整保留在根目录与 `docs/01`、`docs/02` 中（与 **v2.1 可运行工作台** 互补：实际跑更文以 `AGENTS.md` + `docs/WORKFLOW.md` + `scripts/` 为准）：

- `style-guide.md`、`MULTIAGENT_WORKFLOW.md`、`ADLR_WORKFLOW_REVIEW.md`、`REFERENCE_LEARNING.md`
- `docs/01-expert-team-architecture.md`、`docs/02-push-incident-review-2026-08-18.md`

---

## 占位符与脱敏说明

| 占位符 | 含义 |
|--------|------|
| `<WECHAT_ID>` | 你的公众号微信号 / 原始 ID |
| `<WECHAT_APPID>` / `<YOUR_WECHAT_APP_ID>` | 公众号 AppID（填入本地忽略的 `config/credentials.local.yaml`） |
| `<DATA_ID>` | 公众号原生名片 `data-id` |
| `<HEADIMG_URL>` | 公众号原生名片头像 URL |
| `<IP_CIDR>` / `<IP>` | 网络出口 IP 及其网段 |
| `<MEDIA_ID>` | 微信草稿 `media_id` |
| `<PROJECT_DIR>` | 本地项目工作目录 |
| `<VOLC_ENV_FILE>` / `VOLC_API_KEY` | 豆包 Seed-TTS 3.0 环境变量与 `.env` 路径 |

## License

MIT © 2026。可自由使用、修改、分发，但需保留版权声明。

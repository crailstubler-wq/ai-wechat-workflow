# v2.1 极简 4 步工作流（仅 2 道人工闸 · 已纳入线上复盘）

```text
Step 1 选题雷达 + 一手原文归档 ──▶ [闸口 1：确认选题 + 大纲 + 标题]
                                          │
Step 2 写稿 + blader/humanizer 去AI化 + 红队审校 + SVG制图(肉眼核验)
                                          │
Step 3 确定性编译(v2.1) + Fail-Closed 门禁 + 生成 preview.html
                                          │
                                   [闸口 2：看 preview.html 一次验收]
                                          │
Step 4 status=final 刷新指纹 ──▶ --dry-run ──▶ 推送草稿箱 ──▶ 复核 list ──▶ 后台群发
```

---

## 各步骤标准命令与验收标准

### Step 1 · 自动选题雷达 + 一手原文归档
```bash
python3 scripts/radar.py --days 7 --top 5 --save
python3 scripts/fetch_source.py <一手原文URL>
```
- 先把一手原文落盘到 `data/sources/` 作为唯一事实依据，再向用户交付 **闸口 1**（一手要点 + 核心判断 + 逻辑骨架 + 3 个候选标题）。
- 用户拍板后创建 `articles/YYYY-MM-DD-slug/`，写入初始 `metadata.json`（`status: "draft"`）。

### Step 2 · 写稿 + `blader/humanizer` 去 AI 化 + 独立红队审校 + 制图
- **写稿**：按 `docs/EDITORIAL_PLAYBOOK.md` 成稿到 `article.md`（不写「写在最后」）。
- **结构级去 AI 化（必过）**：按 `~/.agents/skills/humanizer/SKILL.md` (v4.0.0) 逐段清理：
  - §1 `不是X而是Y` 翻案句（目标压至 `0` 次）
  - §2 单行口号式复读收尾 & §3 伪深刻警句
  - §5 虚构读者发问与空气辩论（如“看到这里可能有朋友会问…”）
  - §8 万能破折号（`——`）
  - §25 文档自我报幕（如“把两张表摆在一起对比你能瞬间明白…”）
- **制图与肉眼核验**：
  - 封面 `assets/cover.svg`（1280×720，无多余叠字，主体严格位于中央 `1:1` 和横向 `2.35:1` 双安全区）。
  - 正文信息图 `assets/fig*.svg`（680px 基准宽 → 2x 1360px PNG）：统一采用**极简图形化示意图风格**（少文字、重图标/视觉隐喻/仪表盘/分流箭头；短标签 2–6 字、禁长句文字墙与内部坐标，手机端 2 秒扫懂；参考模板：`articles/2026-12-24-deepmind-security-oversight-agent/assets/fig*.svg`）。
  - 运行 `python3 scripts/render_svg.py articles/<slug>` 后，**必须人工/视觉查看每张 PNG**，同时检查三件事：**排版无裁切重叠 + 极简图形化不堆字 + 图中文字绝不加码（不写一手源没说的倍数或结论）**。
- **独立红队审校**：对照 `data/sources/` 原文输出 `redteam_review.md`，记录每一项去 AI 化修改与一手事实核对。

### Step 3 · 确定性编译 + Fail-Closed 门禁 + 预览
```bash
python3 scripts/compile_wechat.py articles/<slug>
python3 scripts/gate.py           articles/<slug>
python3 scripts/preview.py        articles/<slug>
```
- **铁律**：严禁手工修改 `article.html`。改文字改 `article.md`，改样式/名片改 `config/brand.yaml`，改完一律重跑编译和门禁。
- **闸口 2**：打开 `preview.html` 一次性验收 375px 手机排版、黑底代码块、原生名片位置、`2.35:1`/`1:1` 封面裁切、门禁状态与红队报告。

### Step 4 · 定稿推送与定向管理
用户确认后，将 `metadata.json` 的 `status` 改为 `"final"`：
```bash
python3 scripts/compile_wechat.py articles/<slug>
python3 scripts/gate.py           articles/<slug>
python3 scripts/wechat_push.py --dir articles/<slug> --dry-run
python3 scripts/wechat_push.py --dir articles/<slug>
python3 scripts/draft_manage.py list --count 5
```
- 推送脚本自动通过 `media/uploadimg` 上传所有正文 PNG 并替换微信图床 URL、上传封面拿 `thumb_media_id`、保留文末原生 `<mp-common-profile>` 名片并写入草稿箱。
- 清理旧草稿永远只用 `python3 scripts/draft_manage.py delete <media_id>` 定向删除。

---

## 线上实战复盘 · 防回归清单（2026-12-01 实测沉淀）

| # | 实测踩过的坑 | 真实根因 | 已固化的永久防线 |
| :--- | :--- | :--- | :--- |
| 1 | 微信真机里 `TL;DR`、清单、代码块和文末卡字号样式大面积错乱 | `brand.yaml` 字体名用了双引号 `"Liberation Mono"`，拼进内联 `style="..."` 时提前闭合属性 | `brand.yaml` 改单引号 + `compile_wechat.py` 自动转单引号 + `gate.py` 硬检 + 单元测试防回归 |
| 2 | JSON 代码块在微信里缩进塌陷、层次混乱 | 微信编辑器会吞掉 `<pre><code>` 里的空格与换行 | 改为黑底终端代码块，全部缩进显式输出 `&nbsp;`、换行输出 `<br />` 并带语法高亮 |
| 3 | `draft_manage.py list` 中文标题显示乱码 | 微信部分 JSON 接口响应头不带 `charset=utf-8`，`resp.json()` 误按 latin-1 解码 | 全部微信响应统一改为 `json.loads(resp.content.decode("utf-8"))` |
| 4 | 断网报错日志打印出 URL 里的 `secret` / `access_token` | `requests` 异常默认带完整请求 URL | `WeChatClient._request_json()` 统一捕获并正则脱敏 `secret` 与 `access_token` |
| 5 | macOS Finder 禁止创建 `.env.credentials.yaml` | macOS 限制用户重命名以 `.` 开头的隐藏文件 | 改用 `config/credentials.local.yaml`（保留 `.env.credentials.yaml` 兼容回退），均在 `.gitignore` 忽略 |
| 6 | 配图里无意写出原文没有的“快十倍” | 制图时凭感觉压缩概括，容易引入一手源未背书的倍数 | 规定肉眼验收 PNG 时同步做“图内文字事实核查”，严禁加码 |
| 7 | `40164` 出口 IP 不在白名单 | 本地宽带 NAT 出口 IP 未加白或发生轮换 | 以微信报错返回的真实 IP 为准加白；长远可在固定 IP 轻量云挂极简反代填进 `network.api_base_url` |

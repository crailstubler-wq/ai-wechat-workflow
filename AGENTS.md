# AGENTS.md · 公众号「六一的AI人生记录仪」持续更新工作规约 (v2.1)

本仓库用于持续运营微信公众号 **「六一的AI人生记录仪」**（署名：`六一的AI人生记录`，方向：AI 安全 / 网络安全 / Agent 攻防 / AI 趋势 / 世界模型）。

任何在此仓库启动的新对话，在选题、写稿、制图、排版、推送前，必须遵守以下定版规约，无需向用户重复确认已锁定的偏好。

---

## 1. 账号人设与内容基调（已锁定）
- **声音**：做了快十年 AI 安全的老朋友；用从业者的眼睛看 AI，用普通人的话说给从业者听。
- **开篇**：3 秒钩子起手（真实事故、具体版本/CVE、反直觉代价），严禁宏观铺垫。
- **事实底线**：核心数据、漏洞号、影响版本、机构结论必须回一手源（先用 `scripts/fetch_source.py` 归档原文到 `data/sources/`），**正文和配图文字均严禁“加码”或编造倍数**。
- **强制去 AI 化**：每篇正文必须执行 `blader/humanizer` v4.0.0（`~/.agents/skills/humanizer/SKILL.md`）结构级重写——清除 §1 翻案句（目标 0 次）、§2 单行口号收尾、§5 虚构读者发问、§8 万能破折号、§25 报幕式过渡，并将核验过程写入 `redteam_review.md`。
- **双骨架按选题自动匹配（统一视觉，不硬套模板）**：
  - **骨架 A（攻防实战 / 漏洞排查）**：适用于 CVE、供应链事故、Agent 安全防护；结尾落 `:::checklist`（`立刻能做的排查动作`）。
  - **骨架 B（热点 AI 事件 / 趋势与世界模型解读）**：适用于模型发布、开源/商业博弈、世界模型/技术突破；**禁止硬塞排查清单**，开篇 `:::tldr` 可选，结尾改用 `:::takeaways`（默认居中标题 `这件事跟你有什么关系`，或自定义 `:::takeaways 接下来盯这 3 个信号`）。
- **不写「写在最后」**：用户明确要求去掉文末「写在最后」模块。

## 2. 排版与视觉美学（已定版 · 极简技术专栏风 v2.1）
- **单一真源（SSOT）**：所有排版只改 `article.md`、`metadata.json`、`config/brand.yaml`，**严禁手改 `article.html`**。
- **已锁定样式细节**：
  - 顶部只显示 `正文约 XXXX 字 · 预计阅读 X 分钟`（不加“深度拆解”等栏目胶囊）。
  - `:::tldr`（`30 秒速览`）、`:::checklist`（`立刻能做的排查动作`）与 `:::takeaways`（`这件事跟你有什么关系`，支持自定义居中标题）：纯中文居中标题 + 短钴蓝装饰线 + 两层清晰结构 + 细分隔线，不出现英文前缀和小蓝点。
  - 代码块：黑底白字终端风（`#111827` + 顶部三圆点栏 + 语法高亮），必须用 `&nbsp;` 锁缩进、`<br />` 锁换行。
  - 文末卡片：居中标题 + 统一 `14px` 简介 + 直接插入原生微信关注名片 `<mp-common-profile>`（配置已在 `config/brand.yaml` 中验证锁定）。
- **视觉必查（封面杂志叙事版画风 + 正文图表矢量精绘）**：
  - **封面（`assets/cover.svg` → `assets/cover.png`，`1280×720`）**：默认采用**零生图 API、纯本地矢量精绘的「国际杂志编辑部叙事版画风」**（《经济学人》/《金融时报》/《纽约客》质感）。**严禁再画千篇一律的黑底网格流程图/图标**；每篇必须提炼正文核心冲突，绘制独一无二的人物/建筑/物件视觉隐喻 + 暖色或冷灰纸张印刷肌理（细腻 `feTurbulence` 噪点、光影投射、2.5D 立体层次），零杂乱叠字（仅允许 1~2 个雕塑感大数字作视觉锚点，如 `80%` vs `6%`），主体严格落在中央 `1:1` 与 `2.35:1` 双安全区。
  - **按题材自动切换 3 套杂志色调**：
    1. **商业 / 管理 / 行业趋势**：暖米纸底 + 陶土红 + 品牌钴蓝；
    2. **安全漏洞 / 攻防突发**：浅暖灰纸底 + 报刊暗红 + 深墨黑；
    3. **深度技术 / 模型架构 / 世界模型**：瑞士冷灰纸底 + 品牌钴蓝 + 暖琥珀。
  - （可选备用：`scripts/gen_cover.py` 仍保留，支持按需调用 OpenAI 生图 API 或 `--prompt-only` 导出提示词。）
  - **正文信息图（`assets/fig*.svg` → 1360px 宽 2x PNG，极简图形化示意图规范 · 2026-12-24 锁定）**：保持矢量 SVG 渲染，确保锐利与数据零幻觉。**严禁堆砌大段文字卡片或把正文缩印进图里**：架构图优先用直观图形隐喻 + 简洁图标表达（如漏斗、三轨分流闸机、交通灯裁决、外置节点血缘连线、挂锁/钥匙/终端符号）；数据图优先用圆环仪表盘、进度条、前后对比短条与雕塑大数字呈现。图内标签以 **2–6 字短词** 为主、不写完整长句、不露内部排版坐标，确保手机屏 **2 秒扫懂**。
  - 所有封面与正文图渲染后**必须肉眼查看 PNG**，确认无文字裁切、无重叠、无乱码叠字、无大段文字堆砌、无脱离一手源的夸大表述。

## 3. 标准 4 步流程与 2 道人工闸
1. **选题与拉原文**：
   - `python3 scripts/radar.py --days 7 --top 5 --save`
   - 选中后 `python3 scripts/fetch_source.py <一手URL>`
   - **⛔ 闸口 1（动笔前）**：输出「一手要点 + 核心判断 + 逻辑大纲 + 3 个候选标题」，等用户拍板后再写正文。
2. **写稿 + `humanizer` + 红队审校 + 制图**：
   - 写 `articles/YYYY-MM-DD-slug/{metadata.json, article.md, redteam_review.md, assets/cover.svg, assets/fig*.svg}`（此时 `metadata.status` 保持 `"draft"`；`cover.svg` 必须按「国际杂志编辑部叙事版画风」定制专属故事隐喻与对应题材色板）。
   - 用 `python3 scripts/render_svg.py articles/<slug>` 渲染封面与正文信息图，并**实看所有 PNG**。
3. **编译 + Fail-Closed 门禁 + 验收页**：
   - `python3 scripts/compile_wechat.py articles/<slug>`
   - `python3 scripts/gate.py articles/<slug>`（必须 `hard_fail=0`）
   - `python3 scripts/preview.py articles/<slug>`
   - **⛔ 闸口 2（推送前）**：把 `preview.html` 交给用户确认。
4. **定稿推送草稿箱**：
   - 用户确认后将 `metadata.json` 的 `status` 改为 `"final"`，重跑 `compile_wechat.py` + `gate.py` 刷新指纹。
   - 先跑 `python3 scripts/wechat_push.py --dir articles/<slug> --dry-run`，全绿后再真推 `python3 scripts/wechat_push.py --dir articles/<slug>`。
   - 用 `python3 scripts/draft_manage.py list --count 5` 复核草稿已入箱；清旧稿永远用 `draft_manage.py delete <media_id>` 定向删。

## 4. 血泪防回归红线（来自真实线上复盘）
1. **字体配置绝不写双引号**：`config/brand.yaml` 的 `font_sans`/`font_mono` 只许用单引号，否则会截断 HTML 的 `style="..."` 导致微信样式大面积失效。
2. **微信接口响应统一 `resp.content.decode("utf-8")`**：微信部分接口不带 `charset=utf-8`，直接 `resp.json()` 会出现中文乱码。
3. **微信请求统一走 `WeChatClient._request_json()`**：强制脱敏 `secret` 与 `access_token`，绝不在日志或报错里明文暴露密钥。
4. **凭证文件名用 `config/credentials.local.yaml`**（已在 `.gitignore` 忽略），不要用点开头文件名卡住 macOS Finder。
5. **不提供 `--force` 绕过门禁**：改过任何正文、元数据、品牌配置或图片，必须重跑编译 + 门禁刷新 sha256 指纹。
6. **推送到草稿箱即可，不尝试 API 群发**：个人订阅号 `freepublish`/`mass`/`datacube` 为 48001，群发由用户在后台手动点。

## 5. 浏览器调用硬规则
- 凡需智能体调用浏览器（打开网页、截图、表单操作、抓取、页面验收等），**一律使用 ego(lite) 浏览器（`ego-browser` 技能 / CLI）**，禁止使用 Playwright、Chrome DevTools 或其他浏览器。

## 6. 配套科普视频规范（2026-12-25 锁定）
- **参考模板**：`templates/video/{build_tts.py, build_audio.py, render_video.py}`（成品 `1920×1080`, `30fps`, H.264 `yuv420p` + AAC `48kHz` 立体声 `+faststart` MP4）。
- **视觉风格（瑞士编辑风动效）**：沿用冷灰纸底（`#f2f5f9 → #dfe5ee` 微噪点径向渐变）+ 品牌钴蓝（`#1d4ed8`）+ 暖琥珀（`#d97706`）+ 警示暗红（`#b91c1c`）+ 深青（`#0f766e`）；中文 `PingFang SC` + 雕塑数字 `Georgia Bold`（**严禁在 Georgia 中混排中文或 `↑/↓` 等缺字符号，箭头一律用矢量图形**）+ `Menlo`；顶部细进度条 + 左上角 `六一的AI人生记录仪`；三层动效（漂移网格/缓旋弧线/定种粒子环境层 + `expo.out`/`back.out` 主动作层 + 滞后投影/盖章次级层，标题落位即静）。
- **配音与字幕铁律**：默认调用**豆包语音 Seed-TTS 3.0（`doubao-seed-tts-3.0` / `multi_male_m191_v3_uranus_bigtts` 云舟 3.0，语速 `1.06`）**，`VOLC_API_KEY` 运行时从环境变量或 `VOLC_ENV_FILE`（默认 `.env`）读取，**严禁硬编码、复制或打印密钥**；**逐句合成并实测每句音频起止秒数（`captions_exact`），字幕必须与口播 100% 逐字一致，严禁按比例切分概括式字幕**。
- **声音与质检**：`Python + NumPy` 程序化 48kHz 立体声环境配乐（人声自动 Ducking）+ 帧同步音效（`whoosh`/`pop`/`tick`/`impact`/`shimmer`，峰值 `< -0.5 dBFS`）；全片渲染前**必须抽取关键帧与字幕同步帧逐张肉眼审片**，渲染后跑 `ffprobe` 终验并扫描 `video/` 确认零密钥残留。

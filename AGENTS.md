# AGENTS.md — Operational Specification (v2.1)

This repository runs an automated WeChat Official Account publishing workflow focused on **AI security, cybersecurity, agent offense/defense, AI trends, and world models**. (The original prototype brand config uses Chinese UI labels required by WeChat and unit tests; see `config/brand.yaml`.)

Any new agent session started in this repository must follow the locked rules below across topic discovery, drafting, illustration, layout compilation, and pushing—without re-asking the user for already locked preferences.

---

## 1. Editorial Persona & Content Baseline
- **Voice**: A veteran AI security practitioner with nearly a decade of experience—looking at AI through a practitioner's eyes and explaining it plainly to peers.
- **Opening**: 3-second hook (real incident, exact version/CVE, counter-intuitive cost). Never open with broad macro fluff.
- **Factual Grounding**: Core numbers, CVEs, affected versions, and institutional claims must trace back to primary sources archived via `scripts/fetch_source.py` under `data/sources/`. **Never inflate or invent multipliers in prose or diagram labels.**
- **Mandatory De-AI-ification**: Run `blader/humanizer` v4.0.0 (`~/.agents/skills/humanizer/SKILL.md`) structural rewriting on every draft—remove §1 "not X but Y" pivots (target 0), §2 one-line slogan closers, §5 imaginary reader Q&A, §8 universal em/en dashes, and §25 meta-narration—and log the audit in `redteam_review.md`.
- **Dual Skeletons (matched by topic, shared visual theme)**:
  - **Skeleton A (Hands-on security / CVE / supply-chain incident)**: End with `:::checklist` (actionable remediation steps).
  - **Skeleton B (AI news / trend / model release / world models)**: Do **not** force a remediation checklist. `:::tldr` is optional for short pieces; end with `:::takeaways` (default centered title or custom `:::takeaways <Title>`).
- **No boilerplate closing section**: Omit trailing generic "Final Thoughts / 写在最后" blocks.

## 2. Layout & Visual Design (Minimal Tech Column v2.1)
- **Single Source of Truth (SSOT)**: Edit only `article.md`, `metadata.json`, and `config/brand.yaml`. **Never hand-edit `article.html`.**
- **Locked Layout Details**:
  - Top meta line displays only word count and estimated reading time (no category pill).
  - `:::tldr`, `:::checklist`, and `:::takeaways`: centered title, short cobalt accent bar, clean two-layer layout, thin dividers—no English prefixes or noisy dots.
  - Code blocks: dark terminal style (`#111827` with three-dot header bar and syntax highlighting), locking indentation with `&nbsp;` and newlines with `<br />`.
  - Footer card: centered title, uniform `14px` tagline, and native WeChat `<mp-common-profile>` follow card (configured in `config/brand.yaml`).
- **Visual Standards**:
  - **Cover (`assets/cover.svg` → `assets/cover.png`, `1280×720`)**: Local vector **international magazine editorial engraving style** (*The Economist* / *FT* / *New Yorker* feel) with zero image-API dependency. Craft a bespoke visual metaphor from the article's core tension on textured matte paper (`feTurbulence` grain, soft shadows, 2.5D depth). Avoid cluttered overlays (at most 1–2 sculptural anchor numerals like `80%` or `50+`). Keep the subject strictly inside the centered `1:1` and `2.35:1` safe zones.
  - **3 Editorial Color Palettes by Topic**:
    1. Business / management / industry trends: warm cream paper + terracotta red + cobalt blue;
    2. Security incident / breaking breach: light warm-gray paper + editorial crimson + deep ink;
    3. Deep tech / model architecture / world models: Swiss cold-gray paper + cobalt blue + warm amber.
  - (Optional fallback: `scripts/gen_cover.py` supports OpenAI image generation or `--prompt-only` prompt export.)
  - **Inline Infographics (`assets/fig*.svg` → `1360px`-wide 2x PNG, minimal visual schematic standard)**: Render via crisp vector SVG for zero data hallucination. **Never stuff dense paragraphs into cards.** Architecture figures use intuitive visual metaphors and clean icons (funnels, routing gates, shields, lineage links); data figures use ring gauges, progress bars, side-by-side comparison bars, and sculptural numerals. Keep labels short (2–6 words/characters) so mobile readers understand in 2 seconds.
  - **Mandatory Visual QA**: Visually inspect every rendered PNG (cover and inline diagrams) for clipping, overlap, tofu glyphs, text bloat, or claims exceeding primary sources.

## 3. Standard 4-Step Pipeline & 2 Human Gates
1. **Topic Radar & Primary Source Archival**:
   - `python3 scripts/radar.py --days 7 --top 5 --save`
   - `python3 scripts/fetch_source.py <PRIMARY_SOURCE_URL>`
   - **Gate 1 (before drafting)**: Present primary facts + core thesis + outline + 3 candidate titles and wait for approval.
2. **Drafting + `humanizer` + Red-Team Review + Visuals**:
   - Create `articles/YYYY-MM-DD-slug/{metadata.json, article.md, redteam_review.md, assets/cover.svg, assets/fig*.svg}` with `metadata.status: "draft"`.
   - Run `python3 scripts/render_svg.py articles/<slug>` and visually inspect every PNG.
3. **Compile + Fail-Closed Gate + Preview**:
   - `python3 scripts/compile_wechat.py articles/<slug>`
   - `python3 scripts/gate.py articles/<slug>` (must report `hard_fail=0`)
   - `python3 scripts/preview.py articles/<slug>`
   - **Gate 2 (before pushing)**: Share `preview.html` for user sign-off.
4. **Finalize & Push to Draft Box**:
   - Change `metadata.json` `status` to `"final"`, then re-run `compile_wechat.py` and `gate.py` to refresh sha256 fingerprints.
   - Run `python3 scripts/wechat_push.py --dir articles/<slug> --dry-run`; only after green, run `python3 scripts/wechat_push.py --dir articles/<slug>`.
   - Confirm via `python3 scripts/draft_manage.py list --count 5`. Remove old drafts only by explicit `draft_manage.py delete <media_id>`.

## 4. Production Regression Guardrails
1. **Never put double quotes in font configs**: `font_sans` and `font_mono` in `config/brand.yaml` must use single quotes only; double quotes break inline `style="..."` attributes in WeChat.
2. **Decode WeChat API responses with `resp.content.decode("utf-8")`**: Some endpoints omit `charset=utf-8`, causing mojibake with `resp.json()`.
3. **Route all WeChat API calls through `WeChatClient._request_json()`**: Automatically redacts `secret` and `access_token` in logs and errors.
4. **Use `config/credentials.local.yaml`** (gitignored) instead of dot-prefixed filenames that break macOS Finder editing.
5. **No `--force` gate bypass**: Any edit to prose, metadata, brand config, or images requires recompiling and re-running `gate.py`.
6. **Draft box only**: Personal subscription accounts return `48001` on `freepublish`/`mass`/`datacube`. Publish manually in the WeChat backend.

## 5. Companion Explainer Video Spec
- **Reference Templates**: `templates/video/{build_tts.py, build_audio.py, render_video.py}` (output: `1920×1080`, `30fps`, H.264 `yuv420p` + AAC `48kHz` stereo `+faststart` MP4).
- **Visual Style (Swiss Editorial Motion)**: Cold-gray paper radial gradient (`#f2f5f9 → #dde3ec` with subtle grain) + cobalt (`#1d4ed8`) + amber (`#d97706`) + crimson (`#b91c1c`) + teal (`#0f766e`). Never mix CJK characters or missing arrow glyphs (`↑/↓`) inside `Georgia Bold`; draw arrows with vector shapes. Include thin top progress bar, subtle brand mark, and 3-layer motion (ambient drifting grid/arcs/motes + `expo.out`/`back.out` primary actions + settled secondary badges).
- **Narration & Verbatim Subtitles**: Defaults to Doubao Seed-TTS 3.0 (`doubao-seed-tts-3.0`, speed `1.06`), reading `VOLC_API_KEY` at runtime from env or `VOLC_ENV_FILE` (defaults to `.env`). **Never hardcode, copy, or print secrets.** Synthesize segment-by-segment with measured timestamps (`captions_exact`) for 100% verbatim subtitle lock.
- **Audio & QA**: Procedural 48kHz stereo NumPy music bed with voice ducking + frame-synced SFX (`whoosh`/`pop`/`tick`/`impact`/`shimmer`, peak `< -0.5 dBFS`). Visually inspect exported keyframes before full render, then run `ffprobe` and a secret scan across `video/`.
- **Social Copy Delivery**: Alongside each finished video, output ready-to-paste Xiaohongshu title (≤ 20 chars), description (≤ 1000 chars, strictly grounded in primary sources), and 6–8 `#topic` tags, archived to `video/xhs_copy.md`.

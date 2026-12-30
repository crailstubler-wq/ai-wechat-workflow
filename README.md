# AI-Powered WeChat Official Account Publishing Workbench (v2.1)

A **compiled, minimal-tech-column, `blader/humanizer` de-AI-ified, fail-closed** automation pipeline for researching, writing, illustrating, producing explainer videos, and pushing articles to WeChat Official Accounts. Battle-tested in production on an AI security newsletter (prototype persona: a decade-long AI security practitioner).

> **Sanitization Notice**: This public repository contains **no** real API credentials, WeChat AppIDs, account IDs, `data-id` tokens, avatar URLs, local absolute paths, real `media_id` values, or egress IPs. All account-specific values are replaced with placeholders (see table below). Populate `config/credentials.local.yaml` and `config/brand.yaml` locally before running.

---

## Core Capabilities (v2.1 Runnable Workbench)

| Module | Files | Description |
| --- | --- | --- |
| **Source Radar & Archival** | `scripts/radar.py`, `scripts/fetch_source.py` | Scans primary AI / cybersecurity sources ranked by signal score and archives full primary text to `data/sources/` |
| **Dual-Skeleton Writing & De-AI-ification** | `AGENTS.md`, `docs/EDITORIAL_PLAYBOOK.md` | Skeleton A (incident / vulnerability → `:::checklist`) and Skeleton B (AI trends / model releases → `:::takeaways`); enforces `blader/humanizer` v4.0.0 structural cleanup + red-team review |
| **Editorial Engraving Covers & Minimal Diagrams** | `scripts/render_svg.py`, `scripts/gen_cover.py` | Renders vector SVG to crisp 2x PNG (`1280×720` cover with dual `2.35:1` / `1:1` safe zones + `1360px`-wide minimal-text visual schematics readable in 2 seconds on mobile); optional OpenAI cover generator included |
| **Deterministic WeChat HTML Compiler** | `scripts/compile_wechat.py` | Single Source of Truth (`article.md` + `metadata.json` + `config/brand.yaml`) → WeChat-safe inline HTML (zero `<div>`/`<ul>`, dark terminal code blocks locked with `&nbsp;` and `<br />`, native `<mp-common-profile>` card) |
| **All-in-One Local Preview** | `scripts/preview.py` | 375px mobile reading simulation + `2.35:1` & `1:1` cover crop preview + gate status + red-team review report |
| **Fail-Closed Gate & Safe Push** | `scripts/gate.py`, `scripts/wechat_push.py`, `scripts/draft_manage.py` | Rejects unknown schemas, enforces sha256 fingerprint locking (no `--force` bypass), auto-uploads inline images and covers, forces UTF-8 decoding, and redacts `secret`/`access_token` in all logs and errors |
| **Companion Explainer Video Templates** | `templates/video/` | Swiss-editorial `1920×1080` `30fps` motion-graphics renderer + sentence-by-sentence Doubao Seed-TTS 3.0 alignment + procedural NumPy 48kHz stereo soundtrack & SFX |

---

## Daily 4-Step Workflow (2 Human Gates)

```bash
# Step 1. Run source radar & archive primary sources (Gate 1: confirm topic, outline & 3 candidate titles)
python3 scripts/radar.py --days 7 --top 5 --save
python3 scripts/fetch_source.py <PRIMARY_SOURCE_URL>

# Step 2. Draft article, run humanizer + red-team review, draw SVGs & render PNGs (visually inspect every PNG)
python3 scripts/render_svg.py     articles/<YYYY-MM-DD-slug>

# Step 3. Compile HTML, run fail-closed gate & generate preview (Gate 2: inspect preview.html)
python3 scripts/compile_wechat.py articles/<YYYY-MM-DD-slug>
python3 scripts/gate.py           articles/<YYYY-MM-DD-slug>
python3 scripts/preview.py        articles/<YYYY-MM-DD-slug>
open articles/<YYYY-MM-DD-slug>/preview.html

# Step 4. Set metadata.status="final", recompile + re-gate, dry-run, then push to WeChat draft box
python3 scripts/compile_wechat.py articles/<YYYY-MM-DD-slug>
python3 scripts/gate.py           articles/<YYYY-MM-DD-slug>
python3 scripts/wechat_push.py --dir articles/<YYYY-MM-DD-slug> --dry-run
python3 scripts/wechat_push.py --dir articles/<YYYY-MM-DD-slug>

# Inspect drafts or delete a specific draft by media_id (no bulk delete provided)
python3 scripts/draft_manage.py list --count 5
python3 scripts/draft_manage.py delete <media_id>
```

### Run Unit & Regression Tests

```bash
python3 -m unittest discover -s tests -v
```

### Initial Setup

1. Copy `config/credentials.example.yaml` to `config/credentials.local.yaml` (gitignored) and fill in your WeChat `app_id` and `app_secret` (plus `openai.api_key` if using `scripts/gen_cover.py`).
2. Update `<WECHAT_ID>`, `<DATA_ID>`, and `<HEADIMG_URL>` in `config/brand.yaml`. **Keep single quotes only** inside `font_sans` and `font_mono` so inline `style="..."` attributes are never truncated in WeChat.
3. If using `templates/video/build_tts.py`, provide `VOLC_API_KEY` via environment variable or a `.env` file referenced by `VOLC_ENV_FILE`. Never commit keys to the repository.

---

## Repository Structure

```text
ai-wechat-workflow/
├── README.md                          # Project overview (this file)
├── AGENTS.md                          # v2.1 operational rules (persona, dual skeletons, visuals, video spec)
├── LICENSE                            # MIT License
├── .gitignore
├── config/
│   ├── brand.yaml                     # Brand persona, visual design tokens & profile card placeholders (SSOT)
│   ├── sources.yaml                   # Primary AI / cybersecurity RSS & source radar list
│   └── credentials.example.yaml       # WeChat & optional OpenAI image API template
├── scripts/                           # Runnable v2.1 pipeline (10 Python scripts)
│   ├── common.py                      # Unified prose CJK counting, sha256 fingerprinting & config loader
│   ├── radar.py                       # Automated topic radar
│   ├── fetch_source.py                # One-command primary source archiver
│   ├── render_svg.py                  # SVG to 2x PNG renderer
│   ├── gen_cover.py                   # Optional OpenAI editorial cover generator
│   ├── compile_wechat.py              # Markdown to WeChat-safe inline HTML compiler
│   ├── gate.py                        # Fail-closed quality gate & fingerprint signer
│   ├── preview.py                     # Mobile reading + dual cover crop + red-team report viewer
│   ├── wechat_push.py                 # Auto image upload + draft box pusher (secret-redacted)
│   └── draft_manage.py                # Draft box listing & targeted deletion
├── tests/
│   └── test_pipeline.py               # 12 end-to-end, negative-injection & redaction tests
├── templates/
│   ├── video/                         # Companion explainer video templates (TTS + audio + motion renderer)
│   ├── wechat-themes/                 # Legacy WeChat HTML theme examples
│   └── *.md                           # Legacy topic & article templates
├── docs/
│   ├── README.md                      # Authority map & sanitization rules
│   ├── WORKFLOW.md                    # v2.1 4-step workflow & production post-mortem guardrails
│   ├── EDITORIAL_PLAYBOOK.md          # Writing structure, semantic blocks, humanizer & red-team guide
│   ├── 01-expert-team-architecture.md # [v8.0 archive, Chinese] Multi-agent team case study
│   └── 02-push-incident-review-2026-08-18.md # [v8.0 archive, Chinese] Push incident post-mortem
├── style-guide.md                     # [v8.0 archive, Chinese] Earlier style bucket methodology
├── MULTIAGENT_WORKFLOW.md             # [v8.0 archive, Chinese] Multi-agent collaboration spec
├── ADLR_WORKFLOW_REVIEW.md            # [v8.0 archive, Chinese] ADLR doc-drift review method
├── REFERENCE_LEARNING.md              # [v8.0 archive, Chinese] Reference learning workflow
├── references/README.md               # External reference sample storage policy
└── brand-identity/品牌标识材料.md      # [Archive, Chinese] Brand identity notes
```

---

## Archived v8.0 Methodology Docs

Earlier multi-agent collaboration specs and incident retrospectives are preserved in their original Chinese for reference (`style-guide.md`, `MULTIAGENT_WORKFLOW.md`, `ADLR_WORKFLOW_REVIEW.md`, `REFERENCE_LEARNING.md`, `docs/01-*`, `docs/02-*`). For running the live pipeline, follow **`AGENTS.md`**, **`docs/WORKFLOW.md`**, and **`scripts/`**.

---

## Placeholders & Sanitization

| Placeholder | Meaning |
| --- | --- |
| `<WECHAT_ID>` | Your WeChat Official Account handle / raw ID |
| `<WECHAT_APPID>` / `<YOUR_WECHAT_APP_ID>` | Your WeChat AppID (store in gitignored `config/credentials.local.yaml`) |
| `<DATA_ID>` | Native `<mp-common-profile>` card `data-id` |
| `<HEADIMG_URL>` | Profile card avatar image URL |
| `<IP_CIDR>` / `<IP>` | Egress IP or CIDR block for WeChat API whitelist |
| `<MEDIA_ID>` | WeChat draft `media_id` |
| `<PROJECT_DIR>` | Local workspace path |
| `<VOLC_ENV_FILE>` / `VOLC_API_KEY` | Doubao Seed-TTS 3.0 API key env var and `.env` path |

## License

MIT © 2026. Free to use, modify, and distribute with copyright notice preserved.

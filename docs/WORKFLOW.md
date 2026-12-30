# v2.1 Minimal 4-Step Workflow (2 Human Gates + Production Guardrails)

```text
Step 1 Source radar + primary archival ──▶ [Gate 1: Approve topic, outline & 3 titles]
                                                │
Step 2 Draft + blader/humanizer + red-team review + SVG diagrams (visual PNG QA)
                                                │
Step 3 Deterministic compile (v2.1) + fail-closed gate + preview.html
                                                │
                                       [Gate 2: Review preview.html once]
                                                │
Step 4 status=final (refresh hash) ──▶ --dry-run ──▶ push draft box ──▶ verify list
```

---

## Step-by-Step Commands & Acceptance Criteria

### Step 1 — Automated Source Radar & Primary Source Archival
```bash
python3 scripts/radar.py --days 7 --top 5 --save
python3 scripts/fetch_source.py <PRIMARY_SOURCE_URL>
```
- Archive the primary source to `data/sources/` before presenting **Gate 1** (key verified facts, core thesis, outline, and 3 candidate titles).
- After user sign-off, create `articles/YYYY-MM-DD-slug/` with an initial `metadata.json` (`status: "draft"`).

### Step 2 — Drafting, `blader/humanizer`, Red-Team Review & Visuals
- **Drafting**: Write `article.md` following `docs/EDITORIAL_PLAYBOOK.md` (omit boilerplate closing sections).
- **Structural De-AI-ification**: Apply `~/.agents/skills/humanizer/SKILL.md` (v4.0.0) across every paragraph:
  - §1 Remove "not X but Y" pivot contrasts (target `0`)
  - §2 Remove one-line slogan closers & §3 faux-deep aphorisms
  - §5 Remove imaginary reader Q&A
  - §8 Remove em/en dashes (`——` / `–`)
  - §25 Remove document meta-narration
- **SVG Visuals & Manual PNG QA**:
  - Cover `assets/cover.svg` (`1280×720`, centered in both `1:1` and `2.35:1` safe zones, minimal overlays).
  - Inline diagrams `assets/fig*.svg` (`680px` base width → `1360px` 2x PNG): minimal visual schematics with intuitive icons, routing gates, gauges, and short labels (2–6 words/chars, readable in 2 seconds on mobile).
  - Run `python3 scripts/render_svg.py articles/<slug>`, then visually inspect every PNG for three things: **no clipping or overlap, minimal text density, and zero unverified claims beyond the primary source**.
- **Independent Red-Team Review**: Record fact checks against `data/sources/` and all de-AI-ification edits in `redteam_review.md`.

### Step 3 — Deterministic Compilation, Fail-Closed Gate & Preview
```bash
python3 scripts/compile_wechat.py articles/<slug>
python3 scripts/gate.py           articles/<slug>
python3 scripts/preview.py        articles/<slug>
```
- **Rule**: Never edit `article.html` directly. Change prose in `article.md` or design tokens in `config/brand.yaml`, then recompile and re-run `gate.py`.
- **Gate 2**: Open `preview.html` to verify 375px mobile layout, dark code blocks, native profile card placement, `2.35:1`/`1:1` cover crops, gate status, and red-team report.

### Step 4 — Finalize, Push & Targeted Draft Management
After approval, set `metadata.json` `"status": "final"`:
```bash
python3 scripts/compile_wechat.py articles/<slug>
python3 scripts/gate.py           articles/<slug>
python3 scripts/wechat_push.py --dir articles/<slug> --dry-run
python3 scripts/wechat_push.py --dir articles/<slug>
python3 scripts/draft_manage.py list --count 5
```
- `wechat_push.py` uploads all inline PNGs via `media/uploadimg`, replaces image URLs with WeChat CDN URLs, uploads the cover for `thumb_media_id`, preserves the native `<mp-common-profile>` card, and writes the draft.
- Always remove old drafts individually using `python3 scripts/draft_manage.py delete <media_id>`.

---

## Production Post-Mortem & Regression Guardrails

| # | Incident | Root Cause | Permanent Safeguard |
| --- | --- | --- | --- |
| 1 | Inline styles broke across WeChat mobile (`TL;DR`, checklists, code blocks, footer card) | Double quotes in `brand.yaml` font family (`"Liberation Mono"`) prematurely closed HTML `style="..."` | Single quotes enforced in `brand.yaml`, normalized in `compile_wechat.py`, checked in `gate.py` & unit tests |
| 2 | JSON code blocks collapsed indentation in WeChat | WeChat editor strips raw whitespace and newlines inside `<pre><code>` | Dark terminal blocks explicitly encode indentation with `&nbsp;` and newlines with `<br />`, plus syntax highlighting |
| 3 | `draft_manage.py list` showed garbled Chinese titles | Some WeChat JSON responses omit `charset=utf-8`, causing `resp.json()` to mis-decode as latin-1 | Unified `json.loads(resp.content.decode("utf-8"))` across all WeChat API responses |
| 4 | Network error logs leaked `secret` / `access_token` query params | `requests` exceptions include full URLs by default | Centralized regex redaction inside `WeChatClient._request_json()` |
| 5 | macOS Finder blocked creating `.env.credentials.yaml` | macOS prevents users from naming hidden dot-files via Finder | Switched to `config/credentials.local.yaml` (with `.env.credentials.yaml` fallback), both gitignored |
| 6 | Diagram label accidentally exaggerated a speed multiplier | Informal compression while drawing SVGs introduced an unsupported claim | Mandatory PNG visual QA explicitly includes fact-checking text inside diagrams against primary sources |
| 7 | `40164` egress IP not in whitelist | Dynamic residential broadband NAT IP rotated | Whitelist the exact IP reported by WeChat, or deploy a fixed-IP lightweight reverse proxy via `network.api_base_url` |

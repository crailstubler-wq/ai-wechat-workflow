# docs/ — Documentation Map & Maintenance Rules

> This directory holds operational guides and standalone topic docs for the public repository. Core principle: **Single Source of Truth (SSOT) — define each rule in one place and link to it elsewhere.**

---

## 1. Authority Map (Where to Edit Rules)

### v2.1 Runnable Workbench (Active Mainline)

| Topic | Authority Source |
| --- | --- |
| Overall publishing spec (persona, dual skeletons, engraving covers, minimal diagrams, regression guardrails, video spec) | **`AGENTS.md`** |
| 4-step workflow commands, human gates & production post-mortem table | **`docs/WORKFLOW.md`** |
| Writing structure, semantic blocks, `blader/humanizer` checklist & red-team audit | **`docs/EDITORIAL_PLAYBOOK.md`** |
| Visual design tokens, fonts, thresholds & profile card placeholders | **`config/brand.yaml`** |
| Compiler, gate, preview, SVG renderer, push client & unit tests | **`scripts/*.py`**, `tests/test_pipeline.py` |
| Companion explainer video templates | **`templates/video/`** |

### v8.0 Legacy Methodology (Archived in Original Chinese)

| Topic | Authority Source | Duplicate in `docs/`? |
| --- | --- | --- |
| Earlier writing buckets, layout rules & 8-step process | **`style-guide.md`** | Removed (previously 06 / 01) |
| Multi-agent collaboration & dispatch templates | **`MULTIAGENT_WORKFLOW.md`** | Removed (previously 02) |
| ADLR document-drift review methodology | **`ADLR_WORKFLOW_REVIEW.md`** | Removed (previously 04) |
| Reference learning & feedback distillation | **`REFERENCE_LEARNING.md`** | Removed (previously 05) |
| Expert team architecture case study | `docs/01-expert-team-architecture.md` | Single source |
| Push incident post-mortem (2026-08-18) | `docs/02-push-incident-review-2026-08-18.md` | Single source |

---

## 2. Why Root Doc Duplicates Were Removed

On 2026-09-22, five duplicate copies in `docs/` were removed after drift occurred (the root `style-guide.md` had upgraded to four style buckets while its copy in `docs/` still listed three). Three rules prevent this from happening again:

1. **One home per spec.** Link to the authority source (e.g., "see `AGENTS.md` §2") instead of copying rules.
2. **Fix drift immediately.** When two documents disagree, treat the authority source as truth and patch the other right away.
3. **Standalone topics only.** Do not add mirrors of root-level docs to `docs/`.

---

## 3. Sanitization Rules

This is a **public repository**. Before committing any doc, config, or script, verify it contains **no** real API credentials, WeChat AppIDs, account IDs, `data-id` tokens, avatar URLs, real egress IPs, real `media_id` values, or local absolute paths.

Use these standard placeholders:

| Placeholder | Meaning |
| --- | --- |
| `<WECHAT_ID>` | Official Account handle / raw ID |
| `<WECHAT_APPID>` | Official Account AppID |
| `<DATA_ID>` | Profile card `data-id` |
| `<HEADIMG_URL>` | Profile card avatar URL |
| `<IP_CIDR>` / `<IP>` | Egress IP or CIDR block |
| `<MEDIA_ID>` | Draft `media_id` |
| `<PROJECT_DIR>` | Local project directory |
| `<your-github-username>` | GitHub username |

> Pre-commit leak check (run from repo root):
> ```bash
> grep -rEn "wx[0-9a-f]{16}|sk-[A-Za-z0-9]{20,}|/Users/|/home/" --exclude-dir=.git --exclude-dir=archive .
> ```
> Note: macOS ships BSD `grep`, which requires `-E` for `|` alternation; omitting `-E` can produce false negatives.

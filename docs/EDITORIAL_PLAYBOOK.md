# Editorial Playbook — De-AI-ified Writing & Red-Team Review

> **Core Thesis**: AI-sounding prose isn't fixed by banning colons or quotes. Articles feel AI-generated for three structural reasons: **slow macro openings, abstract nouns without evidence, and zero practitioner stance.**

---

## 1. Four Structural Rules for High-Retention Technical Writing

### 1.1 Open With a 3-Second Hook (No Macro Warm-Up)
- Avoid: "With the rapid development of artificial intelligence, AI agents are reshaping every industry, yet security challenges are also emerging..."
- Do: Lead immediately with a **specific incident, CVE ID, attack action, or surprising cost**.
  > Example: "You pasted three lines of JSON into a local config to connect a remote MCP tool—and before the model generated a single token, the attacker already had shell access."

### 1.2 Start With `:::tldr` (30-Second Summary Card)
- Use 3 tight bullets under ~100 characters to state: **(1) what happened, (2) who is affected, and (3) what the reader takes away**.
- Helps busy engineers and security leaders decide in 10 seconds to read through.

### 1.3 Ground Every ~200 Characters in a Hard Anchor
- Hard anchors = **CVE IDs, exact affected versions, config keys, attack steps, log/JSON snippets, or named primary research teams**.
- Replace vague warnings ("may cause severe impact") with exact mechanics (e.g., "a static API key sits plaintext in `mcp.json`, and the STDIO process runs as the current OS user").
- For complex attack chains or isolation boundaries, **replace 500 words of dense prose with 1 minimal visual SVG schematic** (short labels, icons/gates/gauges, readable in 2 seconds on mobile).

### 1.4 Mobile Breathing Room & Dual Skeletons
- **Keep paragraphs to 4 lines or fewer on mobile** (~60–140 CJK characters). Isolate key takeaways in bold where readers scan.
- **Match structure to topic** (identical visual styling, natural endings):
  - **Skeleton A (Incidents / CVEs / hands-on security)**: Hook → `:::tldr` → Attack mechanics (diagram + dark code block) → Why old defenses failed → **`:::checklist` (actionable remediation steps)**.
  - **Skeleton B (AI news / trends / model releases / world models)**: Counter-intuitive hook → optional `:::tldr` → Primary facts → Practitioner analysis (timeline / comparison schematic) → **`:::takeaways` (why it matters / signals to watch—never force a checklist)**.

---

## 2. Markdown Semantic Blocks

`scripts/compile_wechat.py` natively compiles these minimal blocks (all support optional custom centered titles after `:::`):

```markdown
:::tldr
- **What happened**: One-line summary of the verified event and scope
- **Why it matters**: The exact security boundary that broke
- **What to do**: Immediate concrete check or takeaway
:::

## Section Title (compiler auto-adds 01 numbering & cobalt accent line)

Short, sharp prose with `inline code` and **key claims in bold**.

:::alert
**Critical caveat**: Use sparingly (1–2 per article max) for key traps or turning points.
:::

![Fig 1: Attack chain or architecture comparison](assets/fig1.png)

> Single concise quote anchoring the core judgment.

<!-- Skeleton A ending -->
:::checklist
- **Step 1 (Action)**: Exact command, version, or setting
- **Step 2 (Verify)**: How to confirm mitigation worked
:::

<!-- Skeleton B ending (custom title supported) -->
:::takeaways 3 Signals to Watch Next
- **For developers**: What workflow or cost boundary actually shifted
- **For security teams**: Which new risk or opportunity lands in 3–6 months
:::

## 参考信源
- [Organization: Original Title](https://...)
```

---

## 3. Structural De-AI-ification (`blader/humanizer` v4.0.0)

Before pushing, run a full structural rewrite following `~/.agents/skills/humanizer/SKILL.md`:

1. **Eliminate "not X but Y" pivots (§1)**: State claims directly unless refuting a belief readers genuinely hold.
2. **Cut one-line slogan closers (§2) & faux-deep aphorisms (§3)**: Every sentence must add a new fact or consequence.
3. **Cut imaginary reader Q&A (§5) & stagey transitions (§4 / §25)**: Delete self-referential lead-ins ("Now let's break this down...", "As the table below shows...").
4. **Drop universal dashes (§8) & forced triads (§6)**: Use periods, commas, colons, or parentheses instead of `——` / `–`.
5. **Automated Gate Hard Limits**:
   - **Zero-tolerance clichés**: Blocked stock phrases are enforced strictly in `scripts/gate.py` (0 hits allowed).
   - **Pivot sentence cap**: `<= 2` occurrences per article (target `0`).

---

## 4. Independent Red-Team Review (`redteam_review.md`)

Audit every draft against `data/sources/` from the perspective of a skeptical senior security engineer and log findings in `redteam_review.md`:

1. **10-Second Bounce Test**: Do the title and opening two paragraphs earn continued reading without textbook throat-clearing?
2. **Inflation / Exaggeration Test**: Did any sentence turn "sandbox off by default" into "critical backdoor," or add multipliers not present in the primary source?
3. **Logic Gap Test**: Are cause → mechanism → defense links tight, with diagrams complementing rather than repeating prose?
4. **Filler Cut Test**: Which two paragraphs could be deleted without losing information? Cut them.
5. **Actionability Test**: Can an engineer execute every command, version pin, and control listed in `:::checklist` tomorrow morning?

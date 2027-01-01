---
name: xkickoff
description: >
  Synthesize end-of-session progress, verify doc sync, present next-step options, and generate a pristine kickoff prompt for a fresh chat (/xkickoff, /kickoff).
  Use when wrapping up a session, starting a fresh chat, transitioning after compaction, or running /xkickoff.
  Do NOT use for context health (/xcontext), mid-session doc sync (/xsync), or skill authoring (/xcreate-skill).
---

# `/xkickoff` (Session Transition & Kickoff Prompt Synthesizer)

Prepare a seamless, zero-loss transition from a compacted or ending conversation into a **pristine fresh conversation**.

This skill performs a three-way bridge:
1. **Doc Sync Verification**: Ensures decisions made in this session are committed to documentation before exiting.
2. **Strategic Options Formulation**: Analyzes active roadmaps to offer orthogonal, roadmap-grounded next-step paths.
3. **Pristine Kickoff Prompt Generation**: Assembles a self-contained prompt block containing locked invariants, active file paths, falsified dead ends, and task-matched `/x*` slash commands ([`/xbrief`](../xbrief/SKILL.md), [`/xplan`](../xplan/SKILL.md), [`/xdeep-research`](../xdeep-research/SKILL.md), [`/xsieve`](../xsieve/SKILL.md), [`/xobsidian`](../xobsidian/SKILL.md), [`/xboost`](../xboost/SKILL.md), [`/xsync`](../xsync/SKILL.md), [`/xlearn`](../xlearn/SKILL.md), [`/xcreate-skill`](../xcreate-skill/SKILL.md), [`/xpublish`](../xpublish/SKILL.md), [`/xultra`](../xultra/SKILL.md), [`/xrelay`](../xrelay/SKILL.md), `/swarm`, `/goal`) for the new chat.

Portable across any AI coding agent (cloud, IDE, CLI, or local LLM) across Windows, macOS, and Linux.

Red failure modes to prevent:
1. Leaving uncommitted, unsynchronized facts behind when starting a fresh chat.
2. Giving a vague or underspecified prompt to the new agent, forcing it to guess the context or hallucinate previously resolved decisions.
3. Losing hard-won negative constraints or locked invariants (e.g. structural cardinalities, frozen sections, styling protocols) across the chat boundary.
4. **Accidental In-Chat Execution Trap**: Treating a user's option selection (`"Option A"`, `"Option B"`, `"1"`, etc.) after `/xkickoff` as a command to *execute* that task inside the current exhausted chat, instead of generating/updating the Kickoff Prompt for the new chat.
5. **Provenance Loss & Command Over-Engineering**: Dropping upstream main/side (`/btw`) `USER_INPUT` decisions or `.user_uploaded/` visual references across chat hops, stacking `10+` end-of-session skills on Turn 0, or applying `/xrelay`/`/swarm` to iterative visual layout work.

---

## Strict Terminal-Session Guardrail (Anti-Execution Invariant)

> [!CAUTION]
> **ONCE `/xkickoff` IS INVOKED, THIS CHAT IS IN TERMINAL HANDOFF MODE.**
> - When the user replies to a `/xkickoff` turn with an option choice (e.g., `"Option A"`, `"Option B"`, `"2"`) or a refinement (e.g., `"also mention X"`, `"don't lock Y yet"`), you **MUST NEVER** start executing that task in the current chat.
> - Your **ONLY** action upon receiving the user's selection or refinement is to **write (or rewrite) the Pristine Kickoff Prompt** tailored to that selection so the user can copy-paste it into a fresh conversation.

---

## When Not to Use

Context health → [`/xcontext`](../xcontext/SKILL.md) • Mid-session doc sync → [`/xsync`](../xsync/SKILL.md) • Active-session planning → [`/xplan`](../xplan/SKILL.md) • Deep research → [`/xdeep-research`](../xdeep-research/SKILL.md) • Skill authoring → [`/xcreate-skill`](../xcreate-skill/SKILL.md) • Playbook ratchet → [`/xlearn`](../xlearn/SKILL.md) • Active-chat briefing → [`/xbrief`](../xbrief/SKILL.md) • Two-stage warm → cold-start relay → [`/xrelay`](../xrelay/SKILL.md).

---

## Standard Operating Procedure (Smart Hybrid 2A Routing)

### Step 1: Pre-Handoff Sync Gate (Zero Stale State)

Before formulating the next session's work, verify that the current conversation's outputs are safely recorded on disk:

1. Check `git status --short` (or recent file edits) to identify modified, untracked, or staged files.
2. **Active `/swarm` Settlement Check**: If a `/swarm` is active, inspect `swarm{action:"status"}` to confirm any `workspace:"share"` / `"branch"` worker changes are landed/merged (coordinator `git status` alone misses unlanded worker workspaces), settle/clean up helpers, and verify an unaddressed `[done] <summary>` (no `@`) is posted before ending the session ([`/xultra`](../xultra/SKILL.md)). Likewise check any isolated team project directory (e.g., from `/teamwork`) for outputs not yet landed back into the repo.
3. Verify that active documentation accurately reflects the latest decisions made in this session (and check for any forked duplicate `RESEARCH_*.md` files in `docs/`).
4. **State & Vault Parity (`xboost_state.md`)**: If documents or quantitative metrics/schemas changed, confirm [`/xsync`](../xsync/SKILL.md) (or [`/xlearn`](../xlearn/SKILL.md) for Playbooks) completed. If `<artifactDir>/scratch/xboost_state.md` exists, read it to (a) confirm any `DIRTY_IN_SESSION` [`/xobsidian`](../xobsidian/SKILL.md) vault notes are synced (`BROKEN=0, ORPHANS=0, DUP_NEIGHBOR_GROUPS=0`), and (b) carry forward active `Goal Contract`, canonical `RESEARCH_<TOPIC>.md`, pinned `Ratchet_Suite(1..t)`, and **falsified dead ends** into Step 3 so the fresh session never repeats disproven hypotheses.
5. **Upstream Session & Visual Provenance Harvest (`≤ 3` Hops, Pointer-Not-Payload)**: Collect read-only pointers (never raw transcript dumps) for the current and relevant upstream main or side (`/btw`) chats (`≤ 3` hops): conversation link, chat role, `transcript.jsonl` path (`transcript_full.jsonl` only on `truncated_fields`), exact key `USER_INPUT` `step_index` turns, and any `.user_uploaded/<file>` visual reference screenshots/mockups/annotations the next chat must inspect.
6. *Sync Guard (Strictly Read-Only)*: Advise the user if uncommitted, unlanded `/swarm`, unlanded team-directory, or unsynced state exists (e.g., recommend running [`/xsync`](../xsync/SKILL.md) or landing worker workspaces)—**never edit workspace files inside `/xkickoff`**.

---

### Step 2: Smart Hybrid 2A Routing (Explicit Topic vs. Bare `/xkickoff`)

Determine which path applies based on how the user invoked `/xkickoff` (or `/kickoff`):

#### Path A — Explicit Topic Provided (e.g. `/xkickoff <task>` or `"write /xkickoff so I can discuss X"`)
- **Zero Redundant Option Prompting**: Because the user has already stated what they want to do in the next chat, do **NOT** stop to ask them to pick an option, and do **NOT** clutter the response with competing options that distract from their chosen focus.
- Proceed **directly to Step 3** and output the **Pristine Kickoff Prompt** for their specified topic in the **same turn** (1-turn completion).
- If the user replies afterward with adjustments or scope tweaks, **rewrite the Kickoff Prompt** with those adjustments (never execute the task in the current chat).

#### Path B — Bare `/xkickoff` Invoked Without a Specific Topic (`Select Option First → Write Kickoff Later`)
1. **Turn 1 (Formulate & Ask Options ONLY — Do NOT Write the Kickoff Prompt Yet)**:
   - Analyze the active workspace roadmap, master plan, or presentation deck to formulate **orthogonal, high-impact next-step options** (sized to genuine roadmap branches, e.g. Options A/B/C) for the next conversation:
     * **Option A (Recommended — Direct Continuation)**: The immediate next logical subsection, slide, module, or task on the active roadmap.
     * **Option B (Technical Deep Dive / Parallel Scope)**: Evidence modeling, script execution, simulation, or multi-module pairing.
     * **Option C (Bookmark Polish / Synthesis)**: Returning to deferred modules/views, visualization polish, or executive review.
   - Present the options concisely (using the `ask_question` tool if available, or a clean numbered/lettered list in chat) and ask: *"Which focus would you like me to write the `/xkickoff` prompt for?"*
   - **STOP and end the turn without generating the long Kickoff Prompt block yet** (saves context tokens and avoids writing the wrong prompt).
2. **Turn 2 (User Selects Option → Write the Pristine Kickoff Prompt)**:
   - Once the user selects `Option A`, `Option B`, `Option C`, or states a custom focus, proceed immediately to **Step 3** and generate the **Pristine Kickoff Prompt** for that exact choice.
   - **Strictly obey the Terminal-Session Guardrail**: Do **NOT** execute the selected option in this chat; only output the Kickoff Prompt for the new chat!

---

### Step 3: Pristine Kickoff Prompt Synthesis & Smart Command Selector

#### A. Task-Smart Recommended Execution Command Selector
Select the exact `/x*` slash command pipeline for the bottom of the Kickoff Prompt based on the next session's workload (keeping pinned-file builds lean, while activating [`/xsieve`](../xsieve/SKILL.md) when unpinned corpora exceed the single-read or 8-file briefing window or need semantic contradiction sweeps):

| Next Session Task Archetype | Recommended Command Line to Generate |
| :--- | :--- |
| **Standard Build / Debug / Solver / UI** *(Target files already pinned)* | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xboost`](../xboost/SKILL.md) `/goal` |
| **Architecture & Design Decision First** *(Needs architecture & decision plan)* | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xplan`](../xplan/SKILL.md) |
| **Primary-Source API / Formula / DB Lookup → Implementation** | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xdeep-research`](../xdeep-research/SKILL.md) [`/xboost`](../xboost/SKILL.md) `/goal` |
| **Multi-File Doc Sync / Semantic Conflict Audit** | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xsync`](../xsync/SKILL.md) [`/xsieve`](../xsieve/SKILL.md) |
| **Post-Session Compound Learning / Playbook Ratchet** | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xlearn`](../xlearn/SKILL.md) [`/xsieve`](../xsieve/SKILL.md) |
| **Large Unpinned Corpus / Deep Research / Dataset Triage** | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xdeep-research`](../xdeep-research/SKILL.md) [`/xsieve`](../xsieve/SKILL.md) [`/xboost`](../xboost/SKILL.md) `/goal` *(or `/xbrief "[2-3 Word Title]" /xsieve`)* |
| **Release Pre-Flight / Upstream PR / Global Skill Landing** | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` [`/xpublish`](../xpublish/SKILL.md) *(or [`/xcreate-skill`](../xcreate-skill/SKILL.md) for Tier B / Mode A–B)* |
| **Multi-Vector / Sharded / Ratchet Compute Strategy** *(Tiers 2–3)* | Append [`/xultra`](../xultra/SKILL.md) (e.g., `/xbrief "[2-3 Word Title]" /xboost /xultra /goal` or `/xdeep-research /xboost /xultra /goal`) |
| **Collaborative Multi-Area Build / Parallel Workstreams** *(Tier 4 peer handoffs & isolated workspaces)* | Lead with `/swarm` (e.g., `/swarm /xbrief "[2-3 Word Title]" /xboost /xultra /goal`) |
| **Any Task Reading or Ratcheting Second Brain Knowledge** | Append [`/xobsidian`](../xobsidian/SKILL.md) (e.g., `/xbrief "[2-3 Word Title]" /xboost /xobsidian /goal`) |
| **Visual / Figma / Presentation Layout** *(Slides, boards, iterative visual design)* | [`/xbrief`](../xbrief/SKILL.md) `"[2-3 Word Title]"` `/figma-use` `/figma-generate-design` *(+ domain skill e.g. `/qgis`, `/illustrator` if maps/plates apply; **forbid** `/xrelay`, `/swarm`, `/run-workflow` on visual layout work)* |
| **Multi-Milestone Long-Horizon Campaign** *(Tier 5, hours–days)* | `/teamwork <goal>` + the **Portable Team Contract** below (never combined with `/swarm` or `/goal`; prefix `[skip-interview]` only when every decision is locked) |
| **Two-Stage Warm → Cold-Start Relay / Pre-Audit then Debunk** *(Needs human gate + fresh-context refute-first execution)* | [`/xrelay`](../xrelay/SKILL.md) `(low\|mid\|full) <task>` *(default **`mid`** for single-chat `run_workflow` relays; reserve **`full`** strictly for real `/teamwork` campaigns; orthogonal `/codex` outside parens; `full` emits `/teamwork [skip-interview]` at Gate 2.5, never Turn 0; extends Portable Team Contract clauses below)* |

- **Anti-Kitchen-Sink Rule (Lean Turn-0 Selection)**: Emit only **`2–4` phase-matched skills** on Turn 0 — never stack `10+` end-of-session skills (`/xlearn`, `/xcreate-skill`, `/xsync`, `/xcontext`) up front; invoke wrap-up skills only when entering that phase. Default `/xrelay` to `(mid)` for single-chat `run_workflow` execution and reserve `(full)` strictly for real `/teamwork` multi-milestone campaigns.
- **Tier-1 User Provenance vs. Cold-Start Fence (Shared Seam with [`/xrelay`](../xrelay/SKILL.md))**: Upstream `USER_INPUT` turns (`step_index` pointers) and `.user_uploaded/` visual/mockup assets from main or side (`/btw`) chats (`≤ 3` hops) are **Tier-1 User Requirements** readable by Main Agent and Stage 1. Upstream AI reasoning, tool logs, and swarm boards remain strictly off-limits to Stage 2A/3A cold runners.

**Portable Team Contract** *(Tier 5 only — team agents load no global skills, so every rule must live in the prompt)*: (1) **Workspace & Land-Back**: target path and how outputs return to the repo; (2) **Shared Seam Header**: frozen interfaces, schemas, unit bridges, `[FROZEN]`/`[DEFERRED]` zones; (3) **Allowed Dependencies**: permitted libraries/datasets (the strictest integrity mode bans third-party libraries); (4) **Verification Gates**: Red → Green on the live entrypoint, `ΔX → ΔY ≠ 0`, `N_processed == N_expected`, no silent fallbacks, no weakened tests, no hardcoded user paths; (5) **Fences**: live GUI/CAD/GIS apps offline-only by default (scripts/assets; the main agent applies live edits after landing; a scoped reversible live override is available only via [`/xrelay`](../xrelay/SKILL.md)), no incidental Obsidian vault writes or global skill edits unless explicitly contract-targeted with consent via [`/xrelay`](../xrelay/SKILL.md), and no external posts. When Tier 5 is selected, the kickoff prompt's *Locked Invariants* section carries clauses (2)–(5) and *Recommended Execution Command* is `/teamwork <goal>` alone (no `/xbrief`, `/goal`, or `/swarm`).

#### B. Sidebar Title Rule (`2–3 Short Words, ≤ 22 Chars`) & Kickoff Prompt Architecture

To prevent IDE conversation sidebars from truncating titles at ~24 characters (`Phase 5 Architecture Plannin...`, `Phase 0 PR Sweep And Bottl...`):
1. **Line 1 (`# [2–3 Short Word Title]`, `≤ 22 chars`)**: Put the **distinguishing subject/module noun first** in **2–3 short words** (`≤ 22 characters`). **NEVER** start Line 1 or `/xbrief "..."` with generic filler prefixes (`Objective:`, `Phase X`, `Architecture Planning`, `Forensic Audit`, `Comprehensive Study`). Good examples: `# Auth Token Refresh`, `# Query Cache Fix`, `# Solver Grid Audit`, `# API Schema Sync`.
2. **Line 2 (`**Objective**: ...`)**: Place the full 1-sentence task objective on Line 2 right below the short `#` title.
3. **Bottom Command Sync**: Pass the **exact same 2–3 word title** inside `/xbrief "[2-3 Word Title]"` at the bottom of the prompt so the IDE's title generator locks onto the short name.
4. **Pointer-Not-Payload Provenance Block**: Include `## Upstream Session & Visual Provenance (Read-Only Pointers)` whenever upstream main/side chats (`≤ 3` hops) or `.user_uploaded/` visual references exist (omit only on true greenfield chats). Pin exact `USER_INPUT` `step_index` turns and visual files so the fresh chat reads only targeted requirements on demand via `read_file` without ingesting full transcripts or breaching `/xrelay`'s cold-start fence.

Generate a self-contained, copy-pasteable prompt block formatted inside a fenced markdown code block:

````markdown
```markdown
# [2–3 Short Word Title]
**Objective**: [Detailed 1-sentence task objective]

## Role & Operating Protocol
Operate as a Principal [Domain / Systems] Architect & Lead Engineer.
- Language Mode: [Primary Language or Bilingual Mode] (Maintain throughout this entire chat, zero language drift).
- Formatting & Visuals: Match host rendering surface (Mermaid/KaTeX/GFM tables where supported; plain GFM/Unicode on CLI).

## Upstream Session & Visual Provenance (Read-Only Pointers)
*(Omit on greenfield chats. Strictly `≤ 3` hops, Pointer-Not-Payload: `USER_INPUT` turns & `.user_uploaded/` assets are Tier-1 User Requirements for Main Agent / Stage 1; upstream AI reasoning & swarm boards remain off-limits to `/xrelay` Stage 2A/3A cold runners.)*
- `[<Chat Label>](conversation://<id>)` (`main` | `/btw` side · `<Role>`): `transcript.jsonl` (`<path>`; read `transcript_full.jsonl` ONLY on `truncated_fields`) · Key `USER_INPUT` `step_index`: `<s1>, <s2>`.
- **Visual Asset Pins (`.user_uploaded/<file>`)**: `<path/.user_uploaded/file>` — `<1-line description of layout/annotation>` *(inspect via `read_file` before designing or editing layouts)*.

## Scope & Target Files
- `[Primary File]` (Active document or module to edit or review)
- `[Reference Spec]` (SSOT / Master Roadmap)

## Locked Invariants & Session Decisions (DO NOT RE-ARGUE OR DRIFT)
1. [Locked Architecture, Schema & Cardinality Invariants: exact structural counts, API/UI/module contracts, or conservation totals where applicable]
2. [Locked Domain & Boundary Guardrails: frozen/deferred zones, design tokens, or mathematical/solver bounds where applicable]
3. [Locked Verification, Preflight & Regression Ratchets: live verification commands, pinned `Ratchet_Suite`, and — for multi-root/`/xrelay` runs — effective Codex `-m`/`--effort` + call cap, `--stage-map` validator topology, and post-promotion test command]
4. [Active Research SSOT & Falsified Dead Ends: canonical `RESEARCH_<TOPIC>.md` path and disproven hypotheses from `xboost_state.md` not to repeat]

## Immediate Next Task
[Detailed, actionable instructions for what the agent should accomplish first in this new session].

## Recommended Execution Command
[Selected Task-Smart Command from Table 3.A using the exact same 2–3 word title, e.g.: /xbrief "[2-3 Word Title]" /xboost /goal]
```
````

### Step 4: Exit Checklist & User Guidance

Direct the user to copy the Kickoff Prompt into a fresh chat, paste and run, and note: *"Reply here with any tweaks and I will rewrite the prompt block."*

---

## Exit Gate

- [ ] Read-only pre-handoff gate checked: `git status`, active `/swarm` workspace landing + `[done]` settlement, isolated team-directory land-back, docs/vault parity, and `xboost_state.md` (`RESEARCH_*.md`, `Ratchet_Suite`, falsified dead ends).
- [ ] **Terminal-Session Guardrail + Smart Hybrid 2A enforced**: Never executed options inside the current chat; explicit topic → 1-turn Kickoff Prompt, bare `/xkickoff` → options first then prompt.
- [ ] **Title, Provenance & Command Selector matched**: Line 1 & `/xbrief "[2-3 Word Title]"` obey `≤ 22` chars with domain noun first; `## Upstream Session & Visual Provenance` pins `≤ 3` hops (`USER_INPUT` `step_index` + `.user_uploaded/` visual assets) under the Tier-1 vs Cold-Start fence; command line obeys Anti-Kitchen-Sink (`2–4` phase-matched skills, `(mid)` default vs `(full)` for `/teamwork`, and forbids `/xrelay`/`/swarm`/`/run-workflow` on visual layout work).

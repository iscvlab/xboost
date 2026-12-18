---
name: xrelay
description: >
  Two-stage relay: warm exploration or sandboxed build, human checkpoint, cold-start fresh-context runner that refutes the handoff before executing, and main-agent land-back (/xrelay).
  Use when asked for a two-stage run, pre-audit then cold-start debunk, or to hand off to a fresh team.
  Do NOT use for single-stage fan-out (/xultra), 1-seam work (/xboost), or plain chat handoff (/xkickoff).
---

# XRelay Two-Stage Relay (`/xrelay`)

Run work as a staged relay: a **warm** Stage 1 explores or builds in isolation, a human approves, a **cold-start** Stage 2 runner (fresh context, no upstream reasoning) attacks the Stage-1 output before executing, and the main agent lands and independently verifies the result in Stage 3. The failure this prevents: a downstream runner inheriting upstream mistakes because it trusted the handoff.

Owners stay authoritative — fan-out sizing, Shared Seam Header, `Maker ≠ Checker`, and host swarm plumbing → [`/xultra`](../xultra/SKILL.md); base Portable Team Contract → [`/xkickoff`](../xkickoff/SKILL.md); runtime probes `UL-01..UL-08` → [`/xboost`](../xboost/SKILL.md); distillation → [`/xlearn`](../xlearn/SKILL.md).

```mermaid
flowchart LR
    FP{"Fast-Path?"} -->|"no relay needed"| Owner["Owner skill"]
    FP -->|"relay"| S0["Stage 0: Pin"] --> S1["Stage 1: Warm"] --> G1["Gate 1: Settle"] --> G2{"Gate 2: Human"}
    G2 -->|"re-scope"| S1
    G2 -->|"approve"| S2["Stage 2: Cold-Start"] --> S3["Stage 3: Land and Verify"]
    S3 -->|"defect or new scope"| H{"Human"} -->|"re-enter"| S0
```

---

## 0. Fast-Path Exit

Run the relay only when the work needs **both** a human checkpoint between stages **and** an execution context that has not seen the upstream reasoning. Otherwise exit: one seam or solo depth → [`/xboost`](../xboost/SKILL.md); single-stage parallel work → [`/xultra`](../xultra/SKILL.md); architecture decision only → [`/xplan`](../xplan/SKILL.md); carrying a session into a fresh chat or writing a team prompt → [`/xkickoff`](../xkickoff/SKILL.md).

## 1. Stage 0 — Pin

1. **Snapshot pin**: In Git, record `HEAD` plus short status, noting pre-existing uncommitted changes so later diffs isolate the relay's own edits. Outside Git, record a SHA-256 + mtime manifest of protected files, or the cloud revision ID. Stamp every later receipt with this pin.
2. **Verbatim paths**: copy every handoff path and ID from tool output and confirm it exists; never retype IDs from memory.
3. **Fences & tool parity**: list writable roots, read-only roots, consent gates, and the tools/auth each stage needs. If a downstream runner lacks a tool, export read-only snapshots to disk or reserve that step for Stage 3. If parallel chats or tracks run concurrently, assign disjoint writable surfaces and freeze each pinned surface until it lands.

## 2. Stage 1 — Warm Stage

Pick by risk: **read-only forensic** (zero writes; diagnose and gather evidence) or **sandboxed maker** (first build only inside a sandbox copy, worktree, or scratch dir). Size any fan-out via [`/xultra`](../xultra/SKILL.md). Prove the fence: a pin-vs-now diff shows zero writes outside the sandbox.

Output `STAGE1_PREAUDIT.md`: pin, verbatim paths, fence receipt, findings with evidence (executed probes where code applies, primary-source citations otherwise), and **falsifiable hypotheses sized to the work** — each with a refutation probe and a falsification criterion.

### Gate 1 — Settlement

Settle per the host's own protocol before anything downstream starts:
1. Land required outputs from worker workspaces to the agreed paths.
2. Signal completion the way the host expects *(Antigravity binding: the `[done]` signal in [`/xultra`](../xultra/SKILL.md))*.
3. Stop the workers this coordinator owns, plus orphaned helpers. Leave host-managed monitors alone unless the user asks.
4. **Verify live status before claiming settlement** *(Antigravity binding: `swarm{action:"status"}`)* and report what you observe, including any member still alive. No Stage-1 worker may keep write access to a Stage-2 surface.

## 3. Gate 2 — Human Checkpoint & Handoff

Stop and present: pin, settlement receipt, findings + hypotheses, and the proposed contract with its live-surface policy. Wait for explicit approval; the human may refute Stage-1 premises, re-scope (back to Stage 1), or abort.

**Two-tier handoff** (the anti-anchoring core):
- **Tier 1 — Locked (DO NOT RE-ARGUE)**: human decisions, fences, consent gates, pin, verbatim paths, budgets. Decisions only, never Stage-1 reasoning. The runner builds within them and may record a strong concern.
- **Tier 2 — Attackable ("UNVERIFIED HYPOTHESIS TO REFUTE")**: pointers to `STAGE1_PREAUDIT.md`, designs, and raw data — zero authority until re-derived from primary sources.
- **Leak control**: pass no Stage-1 transcript or board, and tell the runner not to open Stage-1 conversation or board logs even when reachable. Keep Stage-1 advocacy out of what the runner auto-loads or reads incidentally (workspace instruction files, code comments, commit messages). Where the harness cannot exclude instruction files, disclose reduced isolation.

**Contract** = the five base clauses of the [`/xkickoff`](../xkickoff/SKILL.md) Portable Team Contract (by link, never copied) + these deltas:
1. Two-tier authority with verbatim paths.
2. Refute first → persist spec → execute → self-check (§4).
3. Live-surface policy: offline by default, or the named override with all its guards (§4).
4. Knowledge-store fence and partial-state receipt (§4).
5. Deliverables and an explicit stop condition.

**Harness ladder** (same stages; isolation weakens going down):
- *Native team runtime*: Stage 2 is a fresh team started from the contract only *(Antigravity binding: `/teamwork` with the contract; interview-skip rule per [`/xkickoff`](../xkickoff/SKILL.md))*.
- *Multi-chat IDE*: Stage 2 is a fresh chat given only the contract.
- *CLI agent*: Stage 2 is a new process or session pointed at the contract file; turn off instruction-file auto-load where supported.
- *Single agent*: Stage 2 is a cleared context holding only the contract; disclose non-independence.

## 4. Stage 2 — Cold-Start Execution

1. **Refute first**: before building, try to break every Tier-2 hypothesis with independent probes (executed code where code applies, per the [`/xboost`](../xboost/SKILL.md) probes; cold-reader consistency checks for prose). Record `STAGE2_DEBUNK_REPORT.md` as `| ID | Claim | Independent Probe | Observed Evidence | Verdict (REFUTED / UPGRADED / CONFIRMED / UNVERIFIED) | Spec Delta |`.
2. **Persist the spec**: write the hardened spec to disk before executing, with milestones naming exclusive write ownership and forbidden paths.
3. **Execute & self-check** against the contract gates.

**Live-surface policy**:
- *Offline by default* for live external surfaces (desktop GUI/CAD/GIS/3D apps, cloud canvases, remote runtimes, staging services/DBs): emit scripts, migrations, assets, or diffs; the main agent applies them in Stage 3.
- *Scoped reversible override* only when the approved contract names the surface, and only behind every guard:
  1. **Reversible, scoped target** — a named document, page, staging service, schema, or isolated runtime; never an irreversible production write.
  2. **Pre-edit backup or rollback point** scoped to what the edit touches (element or page copy, revision, DB snapshot or down-migration, disposable runtime).
  3. **Human halt** for auth, 2FA, or CAPTCHA with zero bypass; one live writer per surface (Single-Writer GUI Lock in [`/xultra`](../xultra/SKILL.md)).
  4. **Surface-matched proof** after each edit — rendered check for visual surfaces; state/query check for APIs, DBs, and runtimes.
  5. **Teardown** of billed or external resources (runtimes, sessions, temporary services) before reporting done.

**Knowledge-store fence**: no incidental writes to playbooks, knowledge vaults, or global skill roots — list candidate lessons in a distillation checklist for Stage 3. Files the contract explicitly targets are in scope, with the consent the contract records.

**Crash or quota death**: never report silent success. Leave an `[UNVERIFIED]` partial-state receipt listing what was written, which gates ran, and which did not. The main agent resumes from the persisted spec plus a pin-vs-now diff.

## 5. Stage 3 — Land-Back & Verify (Main Agent)

1. **Land**: promote deliverables to permanent paths; diff against the pin so only the relay's edits move and pre-existing changes stay intact, and flag any in-flight pin drift before promoting; zero leaked scratch paths or hardcoded user paths in landed files.
2. **Verify independently**: re-run every gate yourself and never accept Stage-2 self-reports; read full logs, not summaries; give every touched surface its surface-matched proof.
3. **Live bridge**: apply offline-emitted scripts or assets to desktop apps under the single-writer lock.
4. **Re-entry**: Before re-entering, check context health via [`/xcontext`](../xcontext/SKILL.md) and rotate via [`/xkickoff`](../xkickoff/SKILL.md) when `action` is `PREPARE_TRANSITION` or `START_NEW_CHAT` (`Round 2+` or `Round 1` at `≥75%` fill; on `PIN_BEFORE_COMPACT` at Round-0 `≥90%` fill, pin verbal rules to disk first rather than rotating). Any return (defect, new scope, follow-up audit) is a fresh `/xrelay` run from Stage 0 behind the human gate. Keep `Pass_Set(r+1) ⊇ Pass_Set(r) \ Falsified_Retired`; retiring a prior check requires primary-source refutation recorded in the debunk report. When two tracks keep breaking each other, the next contract holds both checks as one **Joint Regression Gate** that every track passes together; if both cannot pass, report a spec conflict at the human gate instead of patching again.
5. **Distill selectively**: process the checklist via [`/xlearn`](../xlearn/SKILL.md) (playbooks), [`/xsync`](../xsync/SKILL.md) (docs), [`/xobsidian`](../xobsidian/SKILL.md) (opt-in only), and [`/xcreate-skill`](../xcreate-skill/SKILL.md) (global skills, with consent).

## 6. Completion Rubric

- [ ] **Fast-Path & Pin**: relay justified; pin and verbatim paths recorded.
- [ ] **Stage 1**: fence proven; hypotheses falsifiable and sized to the work.
- [ ] **Settlement**: live status verified and reported as observed.
- [ ] **Handoff**: human approved; two-tier contract; no Stage-1 transcript passed.
- [ ] **Stage 2**: debunk report precedes the spec; live edits only under a named override with all guards.
- [ ] **Stage 3**: gates re-run independently; unproven items marked `[UNVERIFIED]`; re-entry honors monotonicity and the joint gate; distillation routed to owners.

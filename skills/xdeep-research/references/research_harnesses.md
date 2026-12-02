# XDeep-Research Domain Proof Harnesses & Deliverable Blueprints (`Reference`)

Read this reference on demand during **Wave 1 (Domain Harness Lock)** and **Wave 5 (Master Deliverable Persistence)** of [`/xdeep-research`](../SKILL.md).

---

## 1. The 5 Universal Domain Proof Harnesses (Wave 1)

Cross the active Research Intent in [`/xdeep-research`](../SKILL.md) §4 with the matching Knowledge Domain Harness below to lock primary-source authorities and hard rejection gates:

### 1. Software, Systems & Computational Engineering
*(Code, APIs, Distributed Systems, Databases, Cloud, ML)*
* **Primary Sources**: Pinned workspace manifests (`package.json`, `pnpm-lock.yaml`, `pyproject.toml`, `Cargo.toml`, `*.csproj`, `metadata.txt`), local package/binary/DB probes (`sqlite3`, `xml.etree.ElementTree`, `inspect`, `ast`), version-matched official specs, and upstream source + test suites.
* **Hard Proof Criteria**:
  1. Exact pinned-version parity (never cite docs for a different major version).
  2. Verified type/method signatures with enclosing function boundaries (`def`/`fn` `#L<start>-L<end>`) or deep-link citations.
  3. Explicit `O(N)` runtime/memory bounds and verified failure modes.

### 2. Physical Sciences, Simulation & Quantitative Modeling
*(Physics, Numerical Solvers, Signal Processing, Optimization)*
* **Primary Sources**: International/national standards (ISO, EN, IEEE, ASTM, ASHRAE), peer-reviewed literature, and authoritative technical manuals.
* **Hard Proof Criteria**:
  1. Dimensional homogeneity (SI unit balance across every equation term, plus explicit source-unit ↔ SI bridge table).
  2. Discretization step-measure invariance (`Δμ`, `UL-03` in [`deep_audit_protocol.md`](../../xboost/references/deep_audit_protocol.md)) and numerical stability limits (`dt`, CFL, convergence `ε`).
  3. Closed-form **1D Analytical Toy Benchmark** suitable as a downstream [`/xboost`](../../xboost/SKILL.md) Phase 1 Red → Green gate.

### 3. Case Studies, Precedents & System Benchmarks
*(Engineering, Design, Product, & Operational Precedents)*
* **Primary Sources**: Official creator/organization records, institutional portals, accredited archives, and primary publications.
* **Hard Proof Criteria**:
  1. **Temporal & Lifecycle Disambiguation**: Strictly distinguish `Actual Release / Completion Year` from `Proposal / Announcement Year`, `Specification Draft Year`, or `Ongoing Maintenance Year`.
  2. **Attribution Lock**: Verify the actual `Primary Author / Maintainer / Organization of Record` directly on the primary source page.
  3. **Narrative & Outcome Completeness**: Capture `Overview`, `Problem / Goal`, `Systemic Solution / Approach`, `Core Architecture / Elements`, and `Verified Quantitative / Qualitative Impacts` (zero invented percentages).

### 4. Natural Sciences & Empirical Datasets
*(Empirical Sciences, Environmental, Biomedical, Geodata)*
* **Primary Sources**: Canonical scientific registries, peer-reviewed empirical studies, and official institutional datasets.
* **Hard Proof Criteria**:
  1. Taxonomic, chemical, or nomenclatural accuracy matched to the canonical registry.
  2. Explicit SI measurement units, geographic/temporal domain bounds, and primary study citations.

### 5. Policy, Strategy, Market & Regulatory Research
*(Economics, Law, Governance, Standards)*
* **Primary Sources**: Official regulatory filings, primary institutional reports, first-party documentation, and audited datasets.
* **Hard Proof Criteria**:
  1. Publication date currency and explicit jurisdiction/scope alignment.
  2. Multi-source primary corroboration for quantitative claims and economic metrics.

---

## 2. Wave 5 Master Deliverable Blueprint & Dual-Output Schema

Never drop loose research `.md` files into a repository root. Persist to the user-specified path, existing `docs/research/` convention, `docs/RESEARCH_<TOPIC_SLUG>.md`, or `<artifactDir>/RESEARCH_<TOPIC_SLUG>.md` when no repository is open.

### A. 5-Section Master Markdown Study Template
Structure `RESEARCH_<TOPIC_SLUG>.md` so downstream [`/xbrief`](../../xbrief/SKILL.md), [`/xplan`](../../xplan/SKILL.md), and [`/xboost`](../../xboost/SKILL.md) sessions consume it in seconds:

```markdown
# Research Study: <Topic Title>

## 1. Header & Wave 3 Audit Scorecard
- **2D Research Contract**: `[Research Intent]` × `[Knowledge Domain]` (`Tier 1|2|3`)
- **Target Stack / Pinned Version**: `<Exact version from manifest or standard>`
- **Primary Sources Inspected**: `<Count and authority tiers>`
- **Wave 3 Verification Score**: `<N/N Verified, M Pruned & Replaced, 0 Blocking Errors in verify_evidence.py>`

## 2. Executive Verdict & Decision Matrix
- Concise verdict binding `[VERIFIED FACT]` receipts to actionable choices.
- High-density comparison table (matched `S_A == S_B` and `Agg_A == Agg_B` regimes) + `mermaid` architecture/system diagram where helpful.

## 3. Deep-Dive Evidence by Orthogonal Axis
- Findings organized by Wave 1 axes with inline Evidence Receipts:
  `<Claim / Metric> — Proven by: "<Verbatim quote/parameter>" ([Primary Source, Year/Version](https://deep-link))`
- *(For `FORMULATE / MODEL` studies)*: Governing Equations, SI Unit / Scale Bridge Table, Empirical Coefficients, Stability Bounds, and Closed-Form 1D Analytical Toy Benchmark.

## 4. Wave 3 Discrepancy & Pruning Log
| Candidate / Claim | Wave 2 Claim | Wave 3 Primary Truth | Action Taken |
| :--- | :--- | :--- | :--- |
| `<ID>` | `<Draft claim>` | `<Verified primary fact + deep link>` | `Corrected In-Bounds` \| `Pruned & Replaced` |

## 5. Actionable Blueprint (`[VERIFIED FACTS]` → `[RECOMMENDED SYNTHESIS]`)
- **`[VERIFIED FACT]` Lock-Ins**: Exact signatures, constants, equations, and constraints.
- **`[RECOMMENDED SYNTHESIS]`**: Engineering recommendations ready for `/xplan` `Section 1 Decision Log` or `/xboost` Phase 1.
```

### B. Structured Dataset Payload & Pointer-First Chat Digest
1. **Structured Dataset (`.json` / `.sqlite` / `.csv`)**: For `HARVEST / CURATE` or `VERIFY / AUDIT` dataset jobs, write 100% verified records to the target payload file, rebuild any paired SQLite database, and run:
   ```bash
   python "<SKILL_DIR>/scripts/verify_evidence.py" "<target_dataset>" --check-http
   ```
2. **Pointer-First Main Chat Digest**: Never dump the full multi-page study into chat. Return only:
   * Concise Executive Digest (key verified verdicts)
   * Wave 3 Verification Scorecard (`N/N Verified`, `M Pruned & Replaced`, `verify_evidence.py` exit status)
   * Clickable `file://` links to the saved study and dataset artifacts.

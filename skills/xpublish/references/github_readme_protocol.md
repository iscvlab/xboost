# GitHub Repository Publishing, Visual README & Upstream PR Protocol (`v1.5`)

> **Scope**: Canonical specification for authoring open-source GitHub repositories, research/benchmark visuals, Release Notes, and Upstream Pull Requests (`PRs`) across **Agent Skills (`Archetype A`)**, **MCP Server Bridges (`Archetype B`)**, **Desktop GIS/CAD Plugins (`Archetype C`)**, and **CLI / Compute / Solver Engines (`Archetype D`)**.  
> **Governing Invariants**: **Executive Scannability (`< 5 s`)** • **Zero-Iframe `20-Block` Bar Tables (`0 ms` Render)** • **White-Mode Minimalist Mermaid (`< 30 KB` SVG, `0` Lexer Hazards)** • **Publication-Grade Vector-First Static Figures & Pre-Rendered Release Embeds (`§3.D`)** • **Viewport-Safe Table Geometry (`≤ 4` Prose Columns in `840px` PR Boxes)** • **Tri-OS Zero-Mojibake Clipboard (`CF_UNICODETEXT` `UTF-16LE` / `pbcopy` / `wl-copy`)** • **Diff-Scoped Review-Bot Convergence (`--platform pr`)**.  
> **Active Enforcement Engines**: `skills/xpublish/scripts/audit_engine.py` • `skills/xpublish/scripts/package_qgis.py` • `skills/xpublish/scripts/check_qt6.py` • `skills/xsync/scripts/audit_workspace_docs.py`

**Contents (`StartLine`/`EndLine` Slice Guide — README Visuals `§1–§5` vs. Upstream PR `§6–§8`)**:
- `§1–§2` (`#L16–L65`): Document Hierarchy, Archetype `TL;DR` & `0 ms` `20-Block` Horizontal Bar Charts
- `§3.A–C` (`#L66–L160`): White-Mode Minimalist Mermaid (`< 30 KB` SVG) & 4 GitHub Lexer Guardrails
- `§3.D` (`#L161–L175`): Publication-Grade Vector-First Static Figures & Release Diagram Embeds
- `§4–§5` (`#L176–L196`): Viewport-Safe Table Width (`≤ 4` Prose Cols) & `<details>` / `booktabs` Disclosure
- `§6–§8` (`#L197–L333`): Upstream PR (`§6.A–C` `#L197–L277`, `§6.D` Etiquette/Ancestry/Bot Cap `#L278–L310`), Profile Sync (`#L311–L318`) & Checklist (`#L319–L333`)

---

## 1. Document Hierarchy & Archetype-Adaptive Top-of-Repo Design

Every public `README.md` follows a 6-layer hierarchy, adapting its `TL;DR` and metrics to the repo's domain (**never force ML/VRAM metrics onto a plugin, MCP bridge, or skill repo**):

1. **Header & Badges**: Concise `# Title — 1-Line Value Proposition`, status badges (`Version`, `License`, `Platform / Host Compatibility`, `Test / Audit Status`), and a 1-paragraph bold summary (what it does, audience, primary gain over baseline).
2. **`## ⚡ TL;DR — Capabilities & Performance at a Glance`**:
   - **`3–5` Executive Highlights**: Core capabilities and empirical impact.
   - **One-Prompt Universal Agent Install (Mandatory for Archetypes A & B)**: Copy-pasteable `text` prompt block in `TL;DR` (and `Universal Installation`) so **Any AI Agent (Cloud • IDE • CLI • Local LLM)** auto-detects OS/skill root, installs, and verifies without vendor lock-in.
   - **Archetype-Adaptive Focus & Routing Guide** *(include a mode/profile guide only if multiple modes exist)*:

| Repository Archetype | What to Highlight in `TL;DR` Bullets | What to Compare in the Horizontal Bar Table |
| :--- | :--- | :--- |
| **A. Agent Skills & Workflow Suites**<br>*(e.g., `xboost`)* | Composable slash commands, context-window noise reduction, and deterministic verification gates. | `Defect Catch Rate (%)`, `Context Token Compression (%)`, `Triage / Gate Latency (ms)` |
| **B. MCP Bridges & Host Integrations**<br>*(e.g., `mcp-bridges`)* | Connected desktop/cloud hosts, zero-UI-freeze execution safety, and bidirectional sync speed. | `Automated vs. Manual Steps`, `Round-Trip Tool Latency (ms)`, `API / Component Coverage (%)` |
| **C. Desktop GIS / CAD Plugins**<br>*(e.g., QGIS / Rhino / GH plugins)* | Core geometric/spatial transformation, cross-version compatibility (`QGIS 3/4`, `Qt5/Qt6`, `Rhino 7/8`), and 1-click workflow. | `Processing Speed vs. Manual CAD/GIS`, `Feature / Layer Preservation (%)`, `Zero-Dependency Portability` |
| **D. CLI Tools, Solvers & AI Engines**<br>*(e.g., data pipelines, solvers, OCR)* | Speedup vs. baseline, accuracy/fidelity delta, and *when multiple modes/models exist*, which flag to pick for speed vs. accuracy vs. memory. | `End-to-End Speedup (×)`, `Benchmark Accuracy (%)`, `Memory / Resource Footprint` |

3. **`## 1. Architecture & Usage Workflow`**: Max **`1–2` White-Mode Mermaid `flowchart` diagrams** (`< 30 KB` SVG each): **Diagram A** (System Architecture marking `(LIVE)` vs. `(coming soon)`) and **Diagram B** (`1. Trigger` → `2. Processing` → `3. Output`). For static/publication figures (`docs/figures/*.svg|png`), follow `§3.D`.
4. **`## 2. Quick Start & Installation`**: Copy-pasteable install and minimal working example (CLI, slash command, MCP JSON, or plugin UI).
5. **`## 3. Benchmarks, Verification & Deep Reference`**: Concise surface GFM tables + collapsible `<details>` for deep specs (JSON-RPC schemas, parameter matrices, or **LaTeX `booktabs`** tables).
6. **`## 4. Citation, License & Contributing`**: Citation block (if applicable) and license link.

---

## 2. Instant-Render Native Markdown Horizontal Bar Charts (`0 ms` Load)

### 2.1 Structural Failure Modes of Mermaid `xychart-beta` (Banned on GitHub)
Prohibited in all repo and PR Markdown due to 3 deterministic defects:
1. **Coordinate Transpose**: Combining `horizontal` with `bar [...]` + `line [...]` plots `bar` in `(y, x)` and `line` in `(x, y)`, throwing lines off-canvas.
2. **Quote Literals & Missing Legend DOM**: Axis labels render literal `"..."` with `0` legend nodes (`Bar 1`, `Line 1`).
3. **Sandboxed Iframe Penalty (`~2 MB` JS/block)**: `> 2` Mermaid blocks per page trigger `viewscreen.githubusercontent.com` hydration stalls and `Unable to render rich display` timeouts.

### 2.2 Canonical `20-Block` Unicode Bar Formulation (`█` + `░`)
Use a **20-character Native Markdown Horizontal Bar Table** (`0 ms` paint, `0` iframe overhead):
- **Glyphs**: Filled `█` (`U+2588`) + light track `░` (`U+2591`), `N_filled + N_empty == 20`.
- **Normalization**: Higher-is-Better → `N_filled = round(20 · x / x_max)`. Lower-is-Better → plot Reduction Ratio (`-97.5%`) or `N_filled = max(1, round(20 · x / x_baseline))` annotated `(Lower = Better)`.

#### Universal Reusable Template
```markdown
### Horizontal Bar Comparison

| Evaluation Dimension | Workflow / Configuration | Visual Comparison Bar | Measured Result & Delta vs. Baseline |
| :--- | :--- | :--- | :--- |
| **1. Workflow Speed / Throughput ↑** | **Automated Engine / Plugin**<br>Manual / Legacy Baseline | `████████████████████` **`15.0× Faster`**<br>`█░░░░░░░░░░░░░░░░░░░` `1.0×` | **`1.2 s`** (`-93%` execution time)<br>`18.0 s` (Baseline) |
| **2. Quality / Verification Recall ↑** | **Full Pipeline (With Guards)**<br>Standard Mode<br>Unchecked Baseline | `████████████████████` **`100.0%`**<br>`████████████████░░░░` `80.0%`<br>`████░░░░░░░░░░░░░░░░` `20.0%` | **`0` Regressions / Errors**<br>Standard Coverage<br>Baseline Reference |
| **3. Context / Overhead Reduction ↓**<br>*(Lower = Better)* | **Bounded / Optimized Mode**<br>Unbounded Baseline | `█░░░░░░░░░░░░░░░░░░░` **`2.5% Overhead`**<br>`████████████████████` `100.0% Overhead` | **`-97.5%` Bloat Removed**<br>Full Unfiltered Load |
```

---

## 3. White-Mode Minimalist Mermaid Diagrams & The 4 Lexer Guardrails

### A. Enforcing Crisp White Mode Across Both Light & Dark GitHub Themes
When a viewer opens GitHub in Dark Mode, default Mermaid diagrams often render with low-contrast dark-gray boxes and invisible arrows between subgraphs. Furthermore, using `theme: 'base'` bloats the SVG payload from `~26 KB` to `> 113 KB`. To guarantee **100% crisp White-Mode diagrams (`< 30 KB` SVG)** on every device and theme:
1. Prepend the **`theme: 'neutral'` Lightweight Init Directive**:
   ```text
   %%{init: {'theme': 'neutral'}}%%
   ```
2. Wrap the entire diagram inside an outer **`subgraph Canvas [" "]`** styled with a pure `#ffffff` fill and explicit `classDef default`:
   ```text
   classDef default fill:#ffffff,stroke:#475569,color:#0f172a,stroke-width:1px
   style Canvas fill:#ffffff,stroke:#cbd5e1,stroke-width:1.5px,color:#0f172a
   style SubGroup fill:#f8fafc,stroke:#94a3b8,color:#0f172a
   ```
   This creates a self-contained **White Card Canvas (`~23-29 KB` SVG)** so arrows connecting inner subgraphs never sit on GitHub Dark Mode's `#0d1117` background.
3. Style roadmap / future-extension nodes (`coming soon`) with dashed slate borders:
   ```text
   style FutureNode fill:#ffffff,stroke:#94a3b8,stroke-dasharray: 5 5,color:#64748b
   ```

### B. The 4 Hard GitHub Mermaid Lexer Guardrails (Mandatory)
To prevent GitHub's `Unable to render rich display` error and keep SVG payloads under `30 KB`:

| # | Forbidden Pattern inside ` ```mermaid ` | Why It Breaks GitHub's Renderer | Mandatory Clean Replacement |
| :---: | :--- | :--- | :--- |
| **1** | **Double-hyphens `--` inside node/edge labels**<br>*(e.g., `Node["--mode auto"]` or `Node["--platform skill"]`)* | Mermaid's lexer parses `--` as an edge token even inside quotes on several GitHub `viewscreen` versions, throwing a fatal parse error. | Use colon or key-value syntax: `Node["mode: auto"]` or `Node["platform: skill"]`. |
| **2** | **HTML tags `<br>`, `<br/>`, `<b>`, `<i>`**<br>*(e.g., `Node["Line 1<br/>Line 2"]`)* | Causes XHTML vs. HTML5 sanitizer mismatches and vertical label clipping inside SVG `<foreignObject>` boxes. | Keep node labels concise on a single line (`≤ 45` chars): `Node["Primary Name (Concise Subtitle)"]`. |
| **3** | **Chained ampersand `&` edges**<br>*(e.g., `A & B --> C & D`)* | Fails when combined with styled subgraphs or edge labels in GitHub's bundled Mermaid version. | Declare one explicit `1-to-1` edge per line (`A --> C`, `B --> C`). |
| **4** | **Multi-codepoint emojis & regional flags**<br>*(e.g., `🇹🇭`, `🇬🇧`, `🏎️`, `⚡`)* | Surrogate-pair and ZWJ emojis inflate Mermaid SVG font-metric calculations (`>110 KB` SVG) and break text centering. | Use clean ASCII text badges inside diagrams: `(LIVE)`, `(Default)`, `(coming soon)`. |

### C. Canonical White-Mode Diagram Templates (Adapt to Repo Archetype)

#### Template 1: Modular System / Bridge / Plugin Architecture (`flowchart LR`)
```mermaid
%%{init: {'theme': 'neutral'}}%%
flowchart LR
    subgraph Canvas [" "]
        In["User / Host Trigger"] --> Core{"Core Engine / Router"}

        subgraph Modules ["Supported Modules / Integrations"]
            M1["Integration A (LIVE)"]
            M2["Integration B (LIVE)"]
            M3["Integration C (coming soon)"]
            M4["Integration D (coming soon)"]
        end

        Core --> M1
        Core --> M2
        Core -.-> M3
        Core -.-> M4

        M1 --> Verify["Validation & Output Formatter"]
        M2 --> Verify
        Verify --> Out["Verified Deliverable / Host State"]
    end
    classDef default fill:#ffffff,stroke:#475569,color:#0f172a,stroke-width:1px
    style Canvas fill:#ffffff,stroke:#cbd5e1,stroke-width:1.5px,color:#0f172a
    style Modules fill:#f8fafc,stroke:#94a3b8,color:#0f172a
    style M3 fill:#ffffff,stroke:#94a3b8,stroke-dasharray: 5 5,color:#64748b
    style M4 fill:#ffffff,stroke:#94a3b8,stroke-dasharray: 5 5,color:#64748b
```

#### Template 2: 3-Step Usage Workflow (`flowchart LR`)
```mermaid
%%{init: {'theme': 'neutral'}}%%
flowchart LR
    subgraph Canvas [" "]
        subgraph Step1 ["1. Entry Point"]
            UI["Host UI / Plugin Action"]
            CLI["CLI / Agent Command"]
        end

        subgraph Step2 ["2. Execution & Guards"]
            Run["Core Processor / Bridge"]
            Gate["Automated Quality / Safety Gate"]
        end

        subgraph Step3 ["3. Outputs"]
            Out1["Updated Canvas / Layer / Repo"]
            Out2["Structured Report / Manifest"]
        end

        UI --> Run
        CLI --> Run
        Run --> Gate
        Gate --> Out1
        Gate --> Out2
    end
    classDef default fill:#ffffff,stroke:#475569,color:#0f172a,stroke-width:1px
    style Canvas fill:#ffffff,stroke:#cbd5e1,stroke-width:1.5px,color:#0f172a
    style Step1 fill:#f8fafc,stroke:#94a3b8,color:#0f172a
    style Step2 fill:#f8fafc,stroke:#94a3b8,color:#0f172a
    style Step3 fill:#f8fafc,stroke:#94a3b8,color:#0f172a
```

### D. Publication-Grade Vector-First Static Figures & Release Diagrams (`Anti-"AI Dashboard"` Standard)

> **Context-Conditioned Scope**: Governs static conceptual architecture plates, quantitative benchmark charts, academic paper/writeup figures (`docs/figures/`), and visual embeds inside GitHub Release Notes. *(Live host UI screenshots, desktop CAD/GIS viewport captures, and interactive web app previews remain exempt from 2-ink constraints.)*

| Trap ID & Anti-Pattern | Defect Signature | Visual / Rendering Failure Mode | Mandatory Publication Invariant & Fix |
| :--- | :--- | :--- | :--- |
| **`FIG-01` — Hybrid Flowchart + KPI Card Poster** | Bolting SaaS-style metric tiles, summary cards, or prize/track pill badges underneath an architecture diagram | Conflates system topology (`inputs → pipeline → outputs`) with promotional scorecards; signals auto-generated infographic styling to academic/technical reviewers | Separate topology from telemetry: keep `Figure 1` strictly to structural data/control flow; report scalar metrics in XY plots, `20-block` bars (`§2`), or `booktabs` tables (`§5`). |
| **`FIG-02` — Multi-Hue Neon Palette, Shadows & Blanket Monospace** | `> 2` saturated accent hues, drop shadows, glossy gradients, `rounded-2xl` pill badges, or `JetBrains Mono` / `Consolas` on all prose labels | Reduces luminance contrast on print/PDF, creates visual clutter, and obscures typographic hierarchy between prose headers and code tokens | Enforce a pure `#ffffff` canvas, editorial Serif or Neo-Grotesque titles + sans-serif annotations (monospace strictly for code/CLI/path identifiers), hairline `0.5–0.75pt` (`1px`) strokes (`#1f2937` / `#334155`), `0` shadows/pills, and **`≤ 2` muted accent inks** (e.g., Oxford Navy `#1e3a5f` + Crimson/Rust `#b91c1c`). |
| **`FIG-03` — 4-Spine Boxed Plots & Unchecked Label Collisions** | Default 4-sided plot frames, internal legend boxes overlapping trajectories, or uninspected raster exports | Top/right spines add non-data ink (Tufte); dense error bars or pareto frontiers collide with text annotations at target column width | Set `spines['top'].set_visible(False)` and `spines['right'].set_visible(False)`, place direct series/endpoint labels outside dense clusters, and visually inspect the rasterized output at `100%` scale to verify `0` text overlaps. |
| **`FIG-04` — Raw Fenced ` ```mermaid ` in GitHub Release Notes** | Pasting raw ` ```mermaid ` blocks into a GitHub Release description (`releases/tag/v*`) | GitHub Release views, email notification digests, and Atom/RSS feeds frequently fail to hydrate the `viewscreen` Mermaid JS runtime, exposing raw source text | Author figures vector-first (`SVG`/`PDF` via `Matplotlib` or `/diagram-design` `§4`, with optional `/illustrator` finish), export `300 DPI` / `2×` PNG rasters when required, and embed pre-rendered raw `PNG`/`SVG` URLs in Release Notes. |

- **Vector-First Tool Routing**: Use `iscv-chart-studio` (`iscv_plot_inline` / `iscv_open_studio`) alongside `/diagram-design` and `/illustrator` for publication-grade offline statistical SVG/PNG figures.

---

## 4. Viewport-Safe Table Column Geometry (`README.md` vs. Pull Request Box)

GitHub constrains Markdown tables to fixed-width DOM containers (`~890px` in repository `README.md` views and **`~820–840px` inside Pull Request / Issue comment boxes**). Exceeding column or token-width bounds forces horizontal scrollbars or truncates rightmost verification columns.

| Table Context & Type | Max Columns | Column Merging & Token Width Rules |
| :--- | :---: | :--- |
| **1. Explanatory / Bug-Fix / Feature Tables**<br>*(Inside PR Descriptions or `README.md`)* | **`≤ 4` Columns** | • Merge index `#` and `Component / Target` into a single first column: **`# & Target`** (e.g., `**1. func_name** (module.py)`).<br>• Use the 4-column layout: `# & Target` \| `Problem / Baseline` \| `Solution / Mechanism` \| `Impact / Verification`.<br>• Keep individual inline code tokens `≤ 28` characters so the browser can wrap text naturally between words. |
| **2. Numeric Comparison Matrices**<br>*(Compact numbers in columns `3..N`)* | **`≤ 6` Columns** | • Allowed up to `6` columns **only** when columns `3..6` hold compact numeric values (`10.1 ms`, `100.0%`, `25 / 25`).<br>• Keep column headers `≤ 22` characters and use `-` (ASCII hyphen) for empty cells. |

---

## 5. Progressive Disclosure (`<details>` for Deep Specs & Academic `booktabs`)

To preserve top-level scannability (`< 5 s`) while retaining 100% technical and mathematical completeness:
1. **Surface Summary Layer**: Restrict visible tables to `≤ 8` rows with explicit physical/computational units (`ms`, `s`, `%`, `LOC`, `MiB`) and **bolded Pareto-optimal / best results**.
2. **Collapsible Reference Layer (`<details>`)**: Encapsulate exhaustive specification tables inside collapsible `<details>` blocks immediately below the surface table:
   - *For Agent Skills, MCP Bridges & Plugins*: Full JSON-RPC tool schemas, CLI flag matrices, or `Qt5`/`Qt6` enum migration tables.
   - *For Research, Solver & Benchmark Repos*: Complete **LaTeX (`booktabs`)** source tables (`\toprule`, `\midrule`, `\bottomrule`) for direct inclusion in academic manuscripts.

---

## 6. Upstream Pull Request (`PR`), Dual-Credit & Review-Bot Convergence Protocol

### A. Quantitative PR Title Formulation (`55–78` Characters)
- **Viewport Truncation Constraint**: GitHub truncates PR titles exceeding `~80` characters (`...`) across PR index views, email headers, and `git log --oneline`, whereas generic titles (`fix bugs & update code`) omit empirical signal.
- **Canonical Formula (`55–78` chars)**:
  ```text
  <type>(<scope>): <quantified improvement / capability> & <headline feature>
  ```
- **Examples Across Domains**:
  - *Plugin / CAD / GIS*: `feat(qgis): add Qt6 compatibility & 12x faster batch geometry transform` (`71` chars)
  - *MCP / Agent Tooling*: `feat(mcp): add non-blocking socket bridge & 14 deterministic verification gates` (`79` chars)
  - *Compute / AI Pipeline*: `feat(ocr): 1.3x-15x faster pipeline (-35.9% token bloat) & offline local VLM` (`76` chars)

### B. Dual-Credit Fork Strategy (Organization Fork + Personal Author Commit)
To maximize credibility for both the research lab/organization and the individual engineer's career portfolio (CV / graduate applications):
1. **Fork under the Organization**: Create the upstream fork under the lab organization (`https://github.com/<org>/<upstream-repo>`).
2. **Commit with Personal Git Identity**: Author the commits using the engineer's personal GitHub email (`git config user.email "<personal-email>"`).
3. **Resulting Public Header on Upstream Repo**:
   `<personal-username> wants to merge N commits into <upstream>:<base_branch> from <org>:<branch-name>`
   This permanently records **both** the personal account (as commit author & PR opener) and the organization fork on the upstream repository.

### C. Zero-Mojibake Clipboard & Browser Pre-Fill Automation (Windows / macOS / Linux Tri-OS)
> [!CAUTION]
> **Never Use PowerShell 5.1 `Get-Content | Set-Clipboard` or `clip.exe` for Unicode / Multilingual Markdown**:
> In Windows PowerShell 5.1, pipeline strings default to legacy ANSI codepages (`cp1252` / `cp874`), which silently corrupts non-ASCII characters—turning Unicode arrows/bars (`→`, `█`), Thai tone marks (`่ ้ ๊ ๋`), decomposed vowels (`นํ้า`), bullets (`•`), and em-dashes (`—`) into `` replacement diamonds when pasted into GitHub's editor.

Always use these two rules when automating PR or README pasting:
1. **ASCII Punctuation Hygiene in PR Bodies**: Use standard ASCII hyphens `-` instead of `•` or `—` in section headers and empty table cells.
2. **Tri-OS Zero-Mojibake Clipboard Loader (`CF_UNICODETEXT` / `pbcopy` / `wl-copy`) + Pre-Filled Browser Launch**:
   Since isolated agent browser profiles are not logged into the user's personal GitHub session, pre-fill the PR Title via URL query parameters (`?expand=1&title=...`) in the user's default logged-in browser and load the PR Description directly into the system clipboard with zero encoding loss across Windows (`UTF-16LE` `CF_UNICODETEXT`), macOS (`UTF-8` `pbcopy`), and Linux (`wl-copy` / `xclip`):

```python
import os, sys, ctypes, shutil, urllib.parse, subprocess
sys.dont_write_bytecode = True

def copy_utf16_clipboard(text: str) -> None:
    """Copy Unicode text (bars, symbols, multilingual text) to clipboard with zero mojibake across Windows/macOS/Linux."""
    if sys.platform == "win32":
        CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]

        encoded = text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16le") + b"\x00\x00"
        user32.OpenClipboard(0)
        user32.EmptyClipboard()
        h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
        ptr = kernel32.GlobalLock(h_mem)
        ctypes.memmove(ptr, encoded, len(encoded))
        kernel32.GlobalUnlock(h_mem)
        user32.SetClipboardData(CF_UNICODETEXT, h_mem)
        user32.CloseClipboard()
    elif sys.platform == "darwin":
        subprocess.run(
            ["pbcopy"],
            input=text.encode("utf-8"),
            env={**os.environ, "LANG": "en_US.UTF-8"},
            check=True,
        )
    else:
        cmd = ["wl-copy"] if shutil.which("wl-copy") else ["xclip", "-selection", "clipboard"]
        subprocess.run(cmd, input=text.encode("utf-8"), check=True)

def launch_prefilled_github_pr(
    upstream_repo: str, org_fork: str, branch: str, title: str, body: str, base_branch: str = "main"
) -> None:
    copy_utf16_clipboard(body)
    q_title = urllib.parse.quote(title)
    url = f"https://github.com/{upstream_repo}/compare/{base_branch}...{org_fork}:{branch}?expand=1&title={q_title}"
    if sys.platform == "win32":
        os.startfile(url)
    elif sys.platform == "darwin":
        subprocess.run(["open", url], check=True)
    else:
        subprocess.run(["xdg-open", url], check=True)
```

### D. Upstream PR Etiquette, Owner PR Template Precedence, Closing-Keyword Parity & Review-Bot Convergence (`--platform pr`)

Enforce these 6 rules before and after opening an upstream PR:

1. **Issue-Claim Etiquette, Live `HEAD` / Feature-Branch Repro & Maintainer Reply Package**:
   - Inspect `.github/pull_request_template.md` (and `.github/PULL_REQUEST_TEMPLATE/*.md`, `pull_request_template.md`, `docs/pull_request_template.md`), `CONTRIBUTING.md`, `.github/workflows/*`, `.releaserc*`, `AI_POLICY.md`, assignees, and open PRs via GitHub API/CLI (`Law 1`).
   - **Live `HEAD`, Active Feature-Branch & Test-Data Pre-Gate**: Verify on a fresh clone of the real default/integration branch (`gh api repos/<owner>/<repo> --jq .default_branch` or `CONTRIBUTING.md` target such as `develop` vs. `main`) **and** active `feature/*` branches (`git log --all -S "<symbol>"`) that the issue is unresolved. Check `Makefile`, `conftest.py`, and CI workflows for pinned external test-data archives, **DCO sign-off (`git commit -s` / `Signed-off-by:`)**, **Conventional Commits**, and `CHANGELOG.md` / `docs/changelog.rst` gates.
   - **Direct-PR vs. Discussion-First Repos**: If unassigned, reproducible at `HEAD`, no competing PR, and no prior-approval rule, implement fix + regression test on a feature branch and prepare the PR. For discussion-first repos or maintainer replies, verify locally first and draft comments in first-person singular (**`I` / `my`**, never `"we"` / `"our"`) with scannable top-level prose (`Summary Table` → `Key Takeaway` → `Summary of Options` → `Unit Test`) plus collapsible `<details>` in **Draft 1** holding `100%` of `git diff` and the complete repro/benchmark script.
   - **Human-Consent Gate**: Always obtain explicit user approval before running `git push`, opening PRs, or posting/editing/deleting external comments.
2. **Owner PR Format Precedence (`PULL_REQUEST_TEMPLATE.md` > Merged PR Exemplars > `CONTRIBUTING.md` Prose)**:
   - **1. Template File (`.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/*.md`, `pull_request_template.md`, `docs/pull_request_template.md`)**: Preserve **100% of non-comment Markdown headings (`^#{1,4}\s+`) and checkboxes (`- [x]` / `- [ ]`) verbatim**; nest diagnostic tables (`≤ 4` cols) and `<details>` verification inside the owner's `## Description` section.
   - **2. Merged PR Exemplars (`gh pr list --state merged -L 5`)**: Match core maintainer title prefix and body layout when no template exists.
   - **3. `CONTRIBUTING.md` Prose**: Satisfy all content rules inside the structure above.
   - Extract a starter via `audit_engine.py <repo> --init-pr-body <draft_pr_body.md>` and validate parity via `--platform pr --pr-body <draft_pr_body.md>`.
3. **Closing Keyword Parity (`Fixes #N` vs. `Part of #N` / `Addresses #N`) & Bare `#N` Guard (`BG-6`)**:
   - Use auto-closing keywords (`Fixes #N`, `Closes #N`, `Resolves #N`) **only** when satisfying `100%` of issue requirements, checkboxes, and platforms; use `Part of #N` / `Addresses #N` for partial scope and state remaining items explicitly.
   - Never leave bare ordinal tokens (`#1`, `#2`, `#3`) outside backticks in upstream PR prose (GitHub/GitLab auto-link them to unrelated issues); write `1st`/`2nd`/`3rd` or `` `#1` `` and verify with `audit_engine.py --platform pr --pr-body <draft.md>` (`BG-6`).
4. **Diff-Scoped Hygiene, Timestamp Freshness & Author Parity (`audit_engine.py --platform pr`)**:
   - Run `audit_engine.py --platform pr --pr-body <draft.md>` before requesting consent for `git push`; format/lint (`ruff`, `flake8`, `black`, `prettier`, `docformatter`) **strictly on touched lines/files**.
   - **Rebased Branch Timestamp Reset**: After rebasing an older local branch onto live `origin/main`, run `git commit --amend --reset-author --no-edit` (unless preserving external co-author provenance) so `AuthorDate` and `CommitDate` reflect live verification, and confirm `git config user.name` matches prior repo commits under the same `user.email`.
5. **Public-Push Commit Ancestry & Clean Lineage Gate (`R_pub/<base>..HEAD`, `--platform pr` & `--platform github`)**:
   - `git push` transfers every commit in `<base>..HEAD`—a secret, `.env`/key file, hardcoded user path, or embargoed artifact added in `HEAD~2` and deleted in `HEAD~1` remains recoverable in Git history.
   - Run `audit_engine.py <repo> --platform <pr|github>` (optional `--base-ref <ref>`; otherwise auto-resolves `<ancestry_base>` via `git merge-base HEAD` across `@{upstream}`, `upstream/main`, `upstream/master`, `origin/main`, `origin/master`, `origin/develop`, `main`, `master`, `develop`, auditing up to `200` commits / `5 MiB` patch) to block:
     1. **Deleted Sensitive Files (`git log --diff-filter=D`)**: `.env`, `.env.*` (except templates like `.env.example`), `*.pem`, `*.key`, `id_rsa`, `id_ed25519`, `credentials.json`, secret/token configs.
     2. **Ancestor-Commit Secret & Dual-OS Path Leaks (`git log -p`)**: Secret signatures or hardcoded user paths (`C:\Users\<user>`, `/Users/<user>/`, `/home/<user>`) on any added (`+`) line of unpushed ancestors.
   - **Clean Public-Base Re-Branching (`R_pub/<base>`)**: When `> 1` unpushed commits emit the ancestry advisory, verify zero private/embargoed ancestry; if contaminated, branch cleanly off `<public-remote>/<base>` (`git checkout -b <public-branch> <public-remote>/<base>`) and port only audited public commits.
6. **Automated Review-Bot & Outside-Diff Convergence (`@coderabbitai`, etc.)**:
   - Fetch **both** inline comments (`/repos/<owner>/<repo>/pulls/<id>/comments`) and top-level review bodies (`/repos/<owner>/<repo>/pulls/<id>/reviews`), expanding `<details>` for **`Outside diff range comments`** and **`Nitpick comments`**.
   - Fix correctness, lifecycle, security, or coverage findings in-scope; politely defer pre-existing out-of-scope refactors to keep the PR atomic.
   - **Bounded Convergence Cap (`≤ 2–3` Rounds)**: Once `0` correctness, lifecycle, security, or coverage blockers remain, cap review-bot iteration at `≤ 2–3` rounds and decline pure nitpick churn so PRs converge cleanly.

---

## 7. Cross-Account Profile & Mirror Synchronization Hygiene

When syncing badges or metrics across org (`<org>/.github/profile/README.md`) and personal (`<user>/<user>/README.md`) profiles:
1. **Rebase & Consent Before Push**: Run `git pull --rebase origin main` locally, then obtain explicit user approval before running `git push`.
2. **Post-Merge Index Deduplication**: Verify `1:1` primary-key uniqueness (`0` duplicate rows such as two `01 //` entries) after resolving conflicts.

---

## 8. Pre-Publish Verification Checklist (Automated Gate)

Run these 11 deterministic checks before requesting consent to push any `README.md`, benchmark report, Release body, or Upstream PR:

- [ ] **Owner PR Template & Identity Parity (`--platform pr --pr-body`)**: 100% of `.github/pull_request_template.md` headings/checkboxes preserved (`PULL_REQUEST_TEMPLATE > CONTRIBUTING.md`), fresh `AuthorDate`/`CommitDate` (`--reset-author`), consistent `user.name`.
- [ ] **Public-Push Commit Ancestry Gate (`R_pub/<base>..HEAD`)**: `audit_engine.py --platform <github|pr>` confirms `0` deleted credential/key files, `0` ancestor secrets or Dual-OS user paths in `<base>..HEAD`, and clean branching off `R_pub/<base>`.
- [ ] **Iframe Budget (`≤ 2` Mermaid Blocks)**: At most `2` `flowchart` blocks and **`0` `xychart-beta` blocks**.
- [ ] **White-Mode Canvas Wrapper**: Every Mermaid block has `%%{init: {'theme': 'neutral'}}%%` + `subgraph Canvas [" "]` (`fill:#ffffff`).
- [ ] **4-Guardrail Lexer Scan (`0` Hazards)**: `0` `<br>`/`<br/>`, `0` `--` inside quoted `["..."]`, `0` chained `&` edges, `0` multi-byte emojis inside ` ```mermaid `.
- [ ] **Live `mermaid.ink` Check**: Every Mermaid block compiles via `https://mermaid.ink/svg/pako:...` (`HTTP 200`, `role="flowchart-v2"`, `SyntaxError=False`, `< 30 KB` SVG).
- [ ] **Publication-Grade Static Figures (`§3.D`)**: Separated from KPI cards/pills, `#ffffff` + `≤ 2` muted inks (`0` shadows), hidden top/right plot spines, `0` overlapping labels at `100%` scale.
- [ ] **Release Notes Diagram Embed**: GitHub Release Notes embed pre-rendered `PNG`/`SVG` URLs (`§3.D, FIG-04`), zero raw ` ```mermaid ` blocks.
- [ ] **Viewport-Safe Table Width (`≤ 4` Prose Columns)**: Explanatory/fix tables use `≤ 4` cols (`# & Target` merged) for `840px` PR boxes.
- [ ] **Zero-Mojibake Encoding**: UTF-8 file writes (`encoding="utf-8"`) and Win32 `CF_UNICODETEXT` (`UTF-16LE`) clipboard with `0` `\ufffd` chars.
- [ ] **Link, Diff & Mirror Integrity**: `audit_workspace_docs.py` (keep default raw-LaTeX enforcement) and `audit_engine.py --platform <github|pr>` exit `0` (`0` blocking, `0` advisory).

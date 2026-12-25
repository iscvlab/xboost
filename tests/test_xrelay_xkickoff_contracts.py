"""Executable contract & runtime template tests for /xrelay and /xkickoff (stdlib + pytest only)."""
import sys

sys.dont_write_bytecode = True

import asyncio  # noqa: E402
import re  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
XRELAY_SKILL = ROOT / "skills" / "xrelay" / "SKILL.md"
XRELAY_REF = ROOT / "skills" / "xrelay" / "references" / "contracts_and_templates.md"
XKICKOFF_SKILL = ROOT / "skills" / "xkickoff" / "SKILL.md"

UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
PRIVATE_LEAK_RE = re.compile(
    r"(?:napattan|korat|shma|c:/users/|c:\\users\\|/users/(?!<)[a-z0-9_.-]+|/home/(?!<)[a-z0-9_.-]+)",
    re.I,
)


def _extract_python_blocks(md_path: Path) -> list[str]:
    text = md_path.read_bytes().decode("utf-8")
    return re.findall(r"```python\n(.*?)\n```", text, re.S)


def _load_stage3a_namespace() -> dict:
    """Load §1B prelude + §2B Stage 3A standalone template (verifying zero §2A dependency)."""
    blocks = _extract_python_blocks(XRELAY_REF)
    assert len(blocks) >= 5, f"expected >= 5 python blocks in {XRELAY_REF.name}, got {len(blocks)}"
    ns: dict = {}
    exec(blocks[0], ns)  # §1B prelude
    exec(blocks[3], ns)  # §2B Stage 3A standalone
    return ns


def _load_stage2a_namespace() -> dict:
    blocks = _extract_python_blocks(XRELAY_REF)
    ns: dict = {}
    exec(blocks[0], ns)  # §1B prelude
    exec(blocks[1], ns)  # §2A Stage 2A
    return ns


def _inject_workflow_stubs(ns: dict, agent_fn):
    class _BudgetExceeded(Exception):
        pass

    async def _parallel(items, fn):
        return await asyncio.gather(*(fn(x) for x in items))

    async def _with_budget(fn, **kwargs):
        return await fn("scope")

    ns["BudgetExceeded"] = _BudgetExceeded
    ns["parallel"] = _parallel
    ns["with_budget"] = _with_budget
    ns["agent"] = agent_fn
    ns["phase"] = lambda *a: None
    ns["log"] = lambda *a: None
    ns["tokens_used"] = lambda *a: {"total_tokens": 0}


def test_size_and_lf_budgets():
    xrelay_raw = XRELAY_SKILL.read_bytes()
    ref_raw = XRELAY_REF.read_bytes()
    kickoff_raw = XKICKOFF_SKILL.read_bytes()

    for name, raw in (
        ("xrelay/SKILL.md", xrelay_raw),
        ("contracts_and_templates.md", ref_raw),
        ("xkickoff/SKILL.md", kickoff_raw),
    ):
        assert b"\r\n" not in raw, f"{name} contains CRLF"

    assert len(xrelay_raw) <= 20_480, f"xrelay/SKILL.md is {len(xrelay_raw):,} B (> 20,480 B advisory ceiling)"
    assert len(ref_raw) < 35_000, f"contracts_and_templates.md is {len(ref_raw):,} B (>= 35,000 B target cap)"
    assert len(kickoff_raw) <= 19_500, f"xkickoff/SKILL.md is {len(kickoff_raw):,} B (> 19,500 B target cap)"


def test_zero_private_or_uuid_leaks():
    for path in (XRELAY_SKILL, XRELAY_REF, XKICKOFF_SKILL, Path(__file__)):
        text = path.read_bytes().decode("utf-8")
        assert not UUID_RE.search(text), f"UUID leaked in {path.name}"
        if path != Path(__file__):
            assert not PRIVATE_LEAK_RE.search(text), f"Private/machine marker leaked in {path.name}"


def test_shared_seam_alignment_between_xrelay_and_xkickoff():
    xr = XRELAY_SKILL.read_bytes().decode("utf-8")
    xk = XKICKOFF_SKILL.read_bytes().decode("utf-8")

    # Shared Seam: Tier-1 User Provenance vs Cold-Start Fence
    for txt, label in ((xr, "xrelay"), (xk, "xkickoff")):
        assert "USER_INPUT" in txt, f"{label} missing USER_INPUT provenance seam"
        assert ".user_uploaded/" in txt, f"{label} missing .user_uploaded/ provenance seam"
        assert "Stage 2A/3A" in txt, f"{label} missing Stage 2A/3A cold-start fence"

    # xrelay Stage 3A convergence, delta, rubric & bloat circuit breaker
    assert "≤ 2–3" in xr
    assert "Delta" in xr
    assert "Known Boundary" in xr
    assert "2×" in xr

    # xkickoff Provenance block, Visual/Layout no-relay rule & Anti-Kitchen-Sink
    assert "## Upstream Session & Visual Provenance (Read-Only Pointers)" in xk
    assert "Visual / Figma / Presentation Layout" in xk
    assert "Anti-Kitchen-Sink" in xk


def test_reconcile_stage3a_p2_non_blocking_vs_p0_p1_blocking():
    ns = _load_stage3a_namespace()
    reconcile = ns["reconcile_stage3a"]
    manifest = {"app.py": "abc123"}

    # A_pos: PASS with P2 Known Boundary defect is allowed and preserved
    p2_cards = [
        {
            "shard": "Domain-Core",
            "status": "PASS",
            "checks_run": ["unit_tests"],
            "defects": [
                {
                    "severity": "P2",
                    "location": "app.py:10",
                    "evidence": "Out-of-scope fuzzing edge",
                    "fix_required": "Document boundary",
                }
            ],
            "unverified_gaps": [],
        },
        {
            "shard": "Completeness Critic",
            "status": "PASS",
            "checks_run": ["spec_check"],
            "defects": [],
            "unverified_gaps": [],
        },
    ]
    res_p2 = reconcile(
        ["Domain-Core", "Completeness Critic"],
        p2_cards,
        manifest,
        dict(manifest),
        required_checks={"Domain-Core": ["unit_tests"]},
    )
    assert res_p2["promotion_allowed"] is True
    assert res_p2["vacuous_rejections"] == []
    assert len(res_p2["defects"]) == 1 and res_p2["defects"][0]["severity"] == "P2"
    assert res_p2["human_escalation_required"] is False

    # A_neg: PASS with P1 defect is rejected as vacuous/UNVERIFIED
    p1_cards = [
        {
            "shard": "Domain-Core",
            "status": "PASS",
            "checks_run": ["unit_tests"],
            "defects": [{"severity": "P1", "location": "app.py:20", "evidence": "Real bug", "fix_required": "Fix bug"}],
            "unverified_gaps": [],
        },
        {
            "shard": "Completeness Critic",
            "status": "PASS",
            "checks_run": ["spec_check"],
            "defects": [],
            "unverified_gaps": [],
        },
    ]
    res_p1 = reconcile(["Domain-Core", "Completeness Critic"], p1_cards, manifest, dict(manifest))
    assert res_p1["promotion_allowed"] is False
    assert "Domain-Core" in res_p1["vacuous_rejections"]

    # A_neg: malformed defect entry fails closed
    bad_cards = [
        {
            "shard": "Domain-Core",
            "status": "PASS",
            "checks_run": ["unit_tests"],
            "defects": [{"severity": "P2", "location": ""}],
            "unverified_gaps": [],
        },
        {
            "shard": "Completeness Critic",
            "status": "PASS",
            "checks_run": ["spec_check"],
            "defects": [],
            "unverified_gaps": [],
        },
    ]
    res_bad = reconcile(["Domain-Core", "Completeness Critic"], bad_cards, manifest, dict(manifest))
    assert res_bad["promotion_allowed"] is False
    assert "Domain-Core" in res_bad["vacuous_rejections"]


def test_reconcile_stage3a_round_cap_and_escalation():
    ns = _load_stage3a_namespace()
    reconcile = ns["reconcile_stage3a"]
    manifest = {"app.py": "abc123"}
    fail_cards = [
        {
            "shard": "Domain-Core",
            "status": "FAIL",
            "checks_run": ["unit_tests"],
            "defects": [
                {
                    "severity": "P0",
                    "location": "app.py:1",
                    "evidence": "Broken invariant",
                    "fix_required": "Fix",
                }
            ],
            "unverified_gaps": [],
        },
        {
            "shard": "Completeness Critic",
            "status": "PASS",
            "checks_run": ["spec_check"],
            "defects": [],
            "unverified_gaps": [],
        },
    ]

    r1 = reconcile(
        ["Domain-Core", "Completeness Critic"],
        fail_cards,
        manifest,
        dict(manifest),
        round_num=1,
        max_rounds=3,
    )
    assert r1["mode"] == "full" and r1["human_escalation_required"] is False and r1["promotion_allowed"] is False

    r2 = reconcile(
        ["Domain-Core", "Completeness Critic"],
        fail_cards,
        manifest,
        dict(manifest),
        round_num=2,
        max_rounds=3,
    )
    assert r2["mode"] == "delta" and r2["human_escalation_required"] is False and r2["promotion_allowed"] is False

    r3 = reconcile(
        ["Domain-Core", "Completeness Critic"],
        fail_cards,
        manifest,
        dict(manifest),
        round_num=3,
        max_rounds=3,
    )
    assert r3["mode"] == "delta" and r3["human_escalation_required"] is True and r3["promotion_allowed"] is False

    with pytest.raises(ValueError):
        reconcile(
            ["Domain-Core", "Completeness Critic"],
            fail_cards,
            manifest,
            dict(manifest),
            round_num=1,
            max_rounds=4,
        )


def test_execute_stage3a_blocks_round4_injects_delta_and_catches_2x_bloat(tmp_path):
    ns = _load_stage3a_namespace()
    exec_3a = ns["execute_stage3a"]
    target_file = tmp_path / "module.py"
    target_file.write_text("x = 1\n" * 500, encoding="utf-8")  # 3,000 B

    seen_prompts: list[str] = []

    async def fake_agent(prompt, **kwargs):
        seen_prompts.append(prompt)
        m = re.search(r"Shard: `([^`]+)`", prompt)
        sname = m.group(1) if m else "Unknown"
        return {"shard": sname, "status": "PASS", "checks_run": ["chk"], "defects": [], "unverified_gaps": []}

    _inject_workflow_stubs(ns, fake_agent)

    # 1. Round 4 refuses to spawn any agent and mandates human escalation
    res_r4 = asyncio.run(exec_3a({
        "audit_root": str(tmp_path),
        "verify_shards": [{"name": "Domain-Core", "prompt": "Check module.py"}],
        "round_num": 4,
        "max_rounds": 3,
        "budget_tokens": 1000,
        "budget_agents": 4,
        "budget_seconds": 60,
    }))
    assert seen_prompts == [], "Round 4 must not spawn any verifier agents"
    assert res_r4["promotion_allowed"] is False
    assert res_r4["human_escalation_required"] is True

    # 2. Round 2 injects DELTA_AUDIT_PREFIX + prior_defects and triggers 2x bloat breaker
    res_r2 = asyncio.run(exec_3a({
        "audit_root": str(tmp_path),
        "verify_shards": [{"name": "Domain-Core", "prompt": "Check module.py", "required_checks": ["chk"]}],
        "round_num": 2,
        "max_rounds": 3,
        "prior_defects": [{"severity": "P0", "location": "module.py:1"}],
        "touched_files": ["module.py"],
        "size_budgets": {"module.py": 1000},  # 3000 > 2 * 1000 => bloat alert
        "budget_tokens": 1000,
        "budget_agents": 4,
        "budget_seconds": 60,
    }))
    assert len(seen_prompts) == 2
    assert all("DELTA RE-VERIFICATION MODE" in p and "module.py:1" in p for p in seen_prompts)
    assert res_r2["mode"] == "delta"
    assert len(res_r2["bloat_alerts"]) == 1 and res_r2["bloat_alerts"][0]["path"] == "module.py"
    assert res_r2["human_escalation_required"] is True
    assert res_r2["promotion_allowed"] is False


def test_stage2a_template_parity_preserved():
    ns = _load_stage2a_namespace()
    doc = {
        "schema_version": "xrelay.claims.v2",
        "stage0_pin": {
            "repo_or_root": "/repo",
            "commit_or_manifest": "deadbeef",
            "profile": "mid",
            "codex_enabled": False,
        },
        "bucket_exclusions": {"hostile_world": "N/A — static test", "tradeoff_sacrifice": "N/A — static test"},
        "claims": [
            {
                "id": "L-01",
                "tier": "LOCKED",
                "bucket": "conservation_invariant",
                "claim": "No external writes",
                "probe_hint": "git status",
                "compliance_rule": "Zero writes",
                "blocking_if_unverified": True,
            },
            {
                "id": "H-CON-01",
                "tier": "HYPOTHESIS",
                "bucket": "conservation_invariant",
                "claim": "Invariant holds",
                "probe_hint": "pytest",
                "falsification_rule": "Test fails",
                "blocking_if_unverified": True,
            },
        ],
    }
    ns["validate_claims_doc"](doc)
    res = ns["reconcile_stage2a"](
        doc,
        [
            {
                "shard": "LOCKED:conservation_invariant",
                "hypothesis_verdicts": [],
                "compliance_verdicts": [
                    {
                        "id": "L-01",
                        "verdict": "COMPLIANT",
                        "severity": "NONE",
                        "probe": "git status",
                        "evidence": "clean",
                        "remediation_or_concern": "none",
                    }
                ],
            },
            {
                "shard": "HYPOTHESIS:conservation_invariant",
                "hypothesis_verdicts": [
                    {
                        "id": "H-CON-01",
                        "verdict": "CONFIRMED",
                        "severity": "NONE",
                        "probe": "pytest",
                        "evidence": "pass",
                        "spec_delta": "none",
                    }
                ],
                "compliance_verdicts": [],
            },
        ],
    )
    assert res["gate25_mid_halt"] is False


def test_codex_cmd_explicit_model_effort_prompt_and_r2_reuse(tmp_path):
    ns = _load_stage3a_namespace()
    cmd_default = ns["_codex_cmd"]("/bridge.py", "/repo", 200)
    assert "--timeout 195 -f <prompt>" in cmd_default
    assert "-m " not in cmd_default and "--effort " not in cmd_default

    cmd_pinned = ns["_codex_cmd"](
        "/bridge.py", "/repo", 300, model="gpt-6.3-astra", effort="low", prompt_file="/tmp/p.md", timeout=180
    )
    assert '-m "gpt-6.3-astra"' in cmd_pinned
    assert '--effort "low"' in cmd_pinned
    assert '--timeout 180 -f "/tmp/p.md"' in cmd_pinned

    # Stage 3A Round 2 Delta Mode with reuse_r1_codex_pass=True must NOT spawn CODEX-FINAL-DIFF
    (tmp_path / "doc.md").write_text("# Doc\n", encoding="utf-8")
    seen_roles: list[str] = []

    async def fake_agent(prompt, **kwargs):
        seen_roles.append(kwargs.get("role", ""))
        m = re.search(r"Shard: `([^`]+)`", prompt)
        sname = m.group(1) if m else "Unknown"
        return {"shard": sname, "status": "PASS", "checks_run": ["chk"], "defects": [], "unverified_gaps": []}

    _inject_workflow_stubs(ns, fake_agent)
    res_r2 = asyncio.run(ns["execute_stage3a"]({
        "audit_root": str(tmp_path),
        "verify_shards": [{"name": "Domain-Docs", "prompt": "Check doc.md", "required_checks": ["chk"]}],
        "expected_pin": {"codex_enabled": True},
        "codex_enabled": True,
        "codex_bridge_path": "/bridge.py",
        "repo_root": str(tmp_path),
        "round_num": 2,
        "max_rounds": 3,
        "reuse_r1_codex_pass": True,
        "budget_tokens": 1000,
        "budget_agents": 4,
        "budget_seconds": 60,
    }))
    assert res_r2["promotion_allowed"] is True
    assert all("CODEX-FINAL-DIFF" not in r for r in seen_roles)

    # xkickoff carries the preflight pin
    xk = XKICKOFF_SKILL.read_bytes().decode("utf-8")
    assert "Preflight" in xk and "--stage-map" in xk

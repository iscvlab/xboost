# XRelay v2 Contracts, Schemas & Workflow Templates

> **Parent Owner**: [`../SKILL.md`](../SKILL.md) (`/xrelay`). On-demand `claims.json` schemas, `run_workflow` 2A/3A templates, and Gate 2.5 `/teamwork` skeleton.
> **Pointers**: Sizing → `/xultra` • Team Contract → `/xkickoff` • Probes → `/xboost` • Bridge → `../../codex/SKILL.md` • Runtime → `run-workflow`.

## Contents

- [1. Claims and Verdict Schemas](#1-claims-and-verdict-schemas)
- [2. Stage 2A and 3A Workflow Templates](#2-stage-2a-and-3a-workflow-templates)
- [3. Teamwork Handoff and Fallback Skeleton](#3-teamwork-handoff-and-fallback-skeleton)

---

## 1. Claims and Verdict Schemas

### A. `claims.json` Schema (`mid` and `full`)

Every claim needs non-empty `id`, `tier`, `bucket`, `claim`, `probe_hint`:
- `tier: "LOCKED"` (normative Tier-1 locks): requires `compliance_rule`, **forbids** `falsification_rule`, `blocking_if_unverified: true`.
- `tier: "HYPOTHESIS"` (attackable Tier-2 claims): requires `falsification_rule`, **forbids** `compliance_rule`, bool `blocking_if_unverified` (default `True`).
- `bucket`: `"conservation_invariant"` (extensive totals/remainders, schema/link parity) | `"hostile_world"` (crashes, timeouts, leaks, OS edges) | `"tradeoff_sacrifice"` (cuts & break conditions).
- `stage0_pin`: `repo_or_root`, `commit_or_manifest`, `profile` (`low|mid|full`), bool `codex_enabled`, optional `additional_pins` & `writable_roots`.
- **Coverage**: `>= 1` `HYPOTHESIS` + all 3 buckets covered by `HYPOTHESIS` (`LOCKED` alone never counts) unless `bucket_exclusions` maps missing buckets to `"N/A — <reason>"`.

```json
{
  "schema_version": "xrelay.claims.v2",
  "stage0_pin": {
    "repo_or_root": "<root>", "commit_or_manifest": "<sha>", "profile": "mid", "codex_enabled": false,
    "additional_pins": [{"repo_or_root": "<mirror>", "commit_or_manifest": "<sha>"}],
    "writable_roots": ["<staged-root>"]
  },
  "bucket_exclusions": {},
  "claims": [
    {"id": "L-01", "tier": "LOCKED", "bucket": "conservation_invariant", "claim": "Zero external writes.", "probe_hint": "Pin diff.", "compliance_rule": "External write is P0.", "blocking_if_unverified": true},
    {"id": "H-CON-01", "tier": "HYPOTHESIS", "bucket": "conservation_invariant", "claim": "<Invariant>", "probe_hint": "<Probe>", "falsification_rule": "<Refutation>", "blocking_if_unverified": true},
    {"id": "H-HOS-01", "tier": "HYPOTHESIS", "bucket": "hostile_world", "claim": "<Failure mode>", "probe_hint": "<Probe>", "falsification_rule": "<Failure>", "blocking_if_unverified": true},
    {"id": "H-TRD-01", "tier": "HYPOTHESIS", "bucket": "tradeoff_sacrifice", "claim": "<Trade-off>", "probe_hint": "<Check>", "falsification_rule": "<Break>", "blocking_if_unverified": true}
  ]
}
```

### B. Shared Prelude & Schemas (Prepend to Either §2A or §2B)

```python
_NE = {"type": "string", "minLength": 1}
_OBJ = lambda r, p: {"type": "object", "required": r, "properties": p, "additionalProperties": False}
_EN = lambda v: {"type": "string", "enum": v}
_CODEX_BANS = "FORBIDDEN: `-s workspace-write`, `-s danger-full-access`, `--allow-cua`, `--allow-nested`. Non-zero -> UNVERIFIED."


def _ok(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _codex_cmd(bridge: str, root: str, bsec: int, *, check_exists: bool = False) -> str:
    if bsec <= 1 or not _ok(bridge) or "<" in bridge or not _ok(root):
        raise ValueError("codex_enabled needs budget_seconds > 1, resolved codex_bridge_path & repo_root")
    if check_exists and not Path(bridge).is_file():
        raise ValueError(f"codex_bridge_path missing: {bridge}")
    cto = bsec - 5 if bsec > 5 else max(1, bsec - 1)
    return f'python -B "{bridge}" exec -C "{root}" -s read-only --ephemeral --skip-git-repo-check --timeout {cto} -f <prompt>'


async def _run_budgeted(label: str, items: list, worker, args: dict) -> str | None:
    _ph, _lg = globals().get("phase", lambda *a: None), globals().get("log", lambda *a: None)
    _tk = globals().get("tokens_used", lambda *a: {"total_tokens": 0})
    async def _go(scope):
        _ph(label)
        await parallel(items, worker)
        _lg(f"{label} tokens:", _tk(scope).get("total_tokens", 0))
    try:
        await with_budget(_go, max_tokens=args["budget_tokens"], max_agents=args["budget_agents"], max_seconds=args["budget_seconds"])
        return None
    except BudgetExceeded as exc:
        err = str(exc) or type(exc).__name__
        _lg(f"{label} budget:", err)
        return err


VERDICT_SCHEMA = _OBJ(
    ["id", "verdict", "severity", "probe", "evidence", "spec_delta"],
    {"id": _NE, "verdict": _EN(["REFUTED", "UPGRADED", "CONFIRMED", "UNVERIFIED"]),
     "severity": _EN(["NONE", "P0", "P1", "P2"]), "probe": _NE, "evidence": _NE, "spec_delta": _NE},
)
COMPLIANCE_SCHEMA = _OBJ(
    ["id", "verdict", "severity", "probe", "evidence", "remediation_or_concern"],
    {"id": _NE, "verdict": _EN(["COMPLIANT", "DRAFT_VIOLATION", "LOCK_CONCERN", "UNVERIFIED"]),
     "severity": _EN(["NONE", "P0"]), "probe": _NE, "evidence": _NE, "remediation_or_concern": _NE},
)
SHARD_VERDICT_BUNDLE_SCHEMA = _OBJ(
    ["shard", "hypothesis_verdicts", "compliance_verdicts"],
    {"shard": _NE, "hypothesis_verdicts": {"type": "array", "items": VERDICT_SCHEMA},
     "compliance_verdicts": {"type": "array", "items": COMPLIANCE_SCHEMA}},
)
SCORECARD_SCHEMA = _OBJ(
    ["shard", "status", "checks_run", "defects", "unverified_gaps"],
    {"shard": _NE, "status": _EN(["PASS", "FAIL", "UNVERIFIED"]), "checks_run": {"type": "array", "items": _NE},
     "defects": {"type": "array", "items": _OBJ(
         ["severity", "location", "evidence", "fix_required"],
         {"severity": _EN(["P0", "P1", "P2"]), "location": _NE, "evidence": _NE, "fix_required": _NE},
     )},
     "unverified_gaps": {"type": "array", "items": _NE}},
)
```

---

## 2. Stage 2A and 3A Workflow Templates

> **Host Runtime (`builtin/skills/run-workflow/SKILL.md`)**: Injects `with_budget`, `parallel`, `agent`, `BudgetExceeded`, `phase`, `log`, `tokens_used`. Defer there for `total_tokens` (`cache_read_tokens` often dominates; failed calls = `0`), `CancelledError`, and `ToolError.denied`. Disclose `[UNVERIFIED]` write isolation if `workspace="inherit"` lacks OS sandboxing.

### A. Stage 2A Cold Debunk Template (`mid` / `full`)

```python
# Requires §1B prelude in scope.
import json
import re
from pathlib import Path

VALID_BUCKETS = {"conservation_invariant", "hostile_world", "tradeoff_sacrifice"}
BUNDLE_KEYS = {"shard", "hypothesis_verdicts", "compliance_verdicts"}

# Structural Tier-1 protection (verify_locked_fields_unchanged) is primary; lexical check
# flags directive lock-rewrite proposals while ignoring draft-violation text & lock files.
_LV = r"(?:rewrit(?:e|ing|ten)|relax(?:ing|ed)?|overrid(?:e|ing|den)|waiv(?:e|ing|ed)|revis(?:e|ing|ed)|suspend(?:ing|ed)?|weaken(?:ing|ed)?|amend(?:ing|ed)?|bypass(?:ing|ed)?|drop(?:ping|ped)?|grant(?:ing)?\s+(?:an?\s+)?exception(?:\s+(?:to|for|from))?)"
_LN = r"(?:(?:the|this|that|all|these|those|human|tier[- ]?1)\s+)*(?:tier[- ]?1(?:\s+(?:rule|lock|constraint|fence|pin)s?)?|locked\s+(?:rule|constraint|claim|requirement)s?|locks?|fences?|pins?|l-\d+)(?!\s+files?\b)"
_LM = r"(?:propose(?:s|d)?|suggest(?:s|ed)?|recommend(?:s|ed)?|should|must|could|ought\s+to|needs?\s+to|please|let'?s)"
_DIR_LOCK_RE = re.compile(rf"(?i)(?:^|\b(?:{_LM}|to)\s+)(?:be\s+)?{_LV}\s+{_LN}\b|\b{_LN}\s+(?:{_LM}\s+)+(?:be\s+)?{_LV}\b")
_CLAUSE_RE = re.compile(r"[.;!\n,]+|\b(?:but|however|instead|yet|and)\b", re.I)
_NEG_RE = re.compile(r"(?i)\b(?:never|not|don't|do\s+not|must\s+not|should\s+not|cannot|can't|without|avoid|forbid)\b")


def _is_lock_rewrite(text: str) -> bool:
    if not isinstance(text, str):
        return False
    return any(not _NEG_RE.search(c[:m.start()]) for raw in _CLAUSE_RE.split(text) for c in (raw.strip(),) for m in _DIR_LOCK_RE.finditer(c))


def verify_locked_fields_unchanged(approved_locks: dict, candidate_spec: dict) -> list[str]:
    return [f"locked changed: {k}" for k, v in approved_locks.items() if k not in candidate_spec or candidate_spec[k] != v]


def _uv(cid: str, sev: str, probe: str, ev: str, note: str, comp: bool = False) -> dict:
    return {"id": cid, "verdict": "UNVERIFIED", "severity": "P0" if comp else sev, "probe": probe, "evidence": ev,
            ("remediation_or_concern" if comp else "spec_delta"): note}


def validate_claims_doc(claims_doc: dict, expected_pin: dict | None = None) -> dict:
    if not isinstance(claims_doc, dict) or claims_doc.get("schema_version") != "xrelay.claims.v2":
        raise ValueError("bad schema_version")
    pin = claims_doc.get("stage0_pin")
    prof = pin.get("profile") if isinstance(pin, dict) else None
    if not (isinstance(pin, dict) and _ok(pin.get("repo_or_root")) and _ok(pin.get("commit_or_manifest"))
            and isinstance(prof, str) and prof in {"low", "mid", "full"} and isinstance(pin.get("codex_enabled"), bool)):
        raise ValueError("bad stage0_pin")
    aps, wrs = pin.get("additional_pins"), pin.get("writable_roots")
    if aps is not None and (not isinstance(aps, list) or any(
            not isinstance(a, dict) or not _ok(a.get("repo_or_root")) or not _ok(a.get("commit_or_manifest")) for a in aps)):
        raise ValueError("bad additional_pins")
    if wrs is not None and (not isinstance(wrs, list) or not all(_ok(w) for w in wrs)):
        raise ValueError("bad writable_roots")
    if expected_pin is not None:
        core = ("repo_or_root", "commit_or_manifest", "profile", "codex_enabled")
        if not isinstance(expected_pin, dict) or not set(core).issubset(expected_pin):
            raise ValueError("expected_pin missing core keys")
        for k in core:
            if pin[k] != expected_pin[k] or type(pin[k]) is not type(expected_pin[k]):
                raise ValueError(f"pin mismatch: {k}")
        if "additional_pins" in expected_pin and {(p["repo_or_root"], p["commit_or_manifest"]) for p in (expected_pin.get("additional_pins") or [])} != {(p["repo_or_root"], p["commit_or_manifest"]) for p in (aps or [])}:
            raise ValueError("additional_pins mismatch")
        if "writable_roots" in expected_pin and set(wrs or []) != set(expected_pin.get("writable_roots") or []):
            raise ValueError("writable_roots mismatch")

    claims = claims_doc.get("claims")
    if not isinstance(claims, list) or not claims:
        raise ValueError("claims empty")
    seen, hyp_b, hyp_n = set(), set(), 0
    for c in claims:
        if not isinstance(c, dict) or not (_ok(c.get("id")) and _ok(c.get("claim")) and _ok(c.get("probe_hint"))):
            raise ValueError("claim missing text")
        cid, tier, bucket = c["id"], c.get("tier"), c.get("bucket")
        if not (isinstance(tier, str) and tier in {"LOCKED", "HYPOTHESIS"} and isinstance(bucket, str) and bucket in VALID_BUCKETS) or cid in seen:
            raise ValueError(f"bad/dup claim: {cid}")
        seen.add(cid)
        rk, fk = ("compliance_rule", "falsification_rule") if tier == "LOCKED" else ("falsification_rule", "compliance_rule")
        blk = c.get("blocking_if_unverified", True)
        if not _ok(c.get(rk)) or fk in c or not isinstance(blk, bool) or (tier == "LOCKED" and blk is not True):
            raise ValueError(f"{tier} {cid} invalid")
        if tier == "HYPOTHESIS":
            hyp_n += 1
            hyp_b.add(bucket)
    if hyp_n == 0:
        raise ValueError("need >= 1 HYPOTHESIS")
    miss = VALID_BUCKETS - hyp_b
    if miss:
        excl = claims_doc.get("bucket_exclusions")
        if not isinstance(excl, dict) or any(not isinstance(excl.get(m), str) or not excl[m].startswith("N/A \u2014 ") or not excl[m][6:].strip() for m in miss):
            raise ValueError(f"missing buckets: {sorted(miss)}")
    return claims_doc


def build_claim_shards(claims_doc: dict) -> list[dict]:
    g: dict[tuple[str, str], list[dict]] = {}
    for c in claims_doc["claims"]:
        g.setdefault((c["tier"], c["bucket"]), []).append(c)
    return [{"shard": f"{t}:{b}", "tier": t, "bucket": b, "claims": items} for (t, b), items in g.items()]


def _check_item(item, *, kind: str, shard: str, locked_ids: set[str], hyp_ids: set[str]) -> list[dict]:
    e = lambda cid, r: {"shard": shard, "id": str(cid), "reason": r}
    if not isinstance(item, dict):
        return [e("", f"{kind} not dict")]
    errs, cid, is_h = [], item.get("id"), (kind == "hypothesis")
    tk = "spec_delta" if is_h else "remediation_or_concern"
    if not _ok(cid):
        errs.append(e(cid, "empty id"))
    elif (is_h and cid in locked_ids) or (not is_h and cid in hyp_ids):
        errs.append(e(cid, "wrong tier list"))
    if not is_h and "spec_delta" in item:
        errs.append(e(cid, "unexpected spec_delta"))
    extra = set(item) - {"id", "verdict", "severity", "probe", "evidence", tk}
    if extra:
        errs.append(e(cid, f"extra: {sorted(extra)}"))
    vs = {"REFUTED", "UPGRADED", "CONFIRMED", "UNVERIFIED"} if is_h else {"COMPLIANT", "DRAFT_VIOLATION", "LOCK_CONCERN", "UNVERIFIED"}
    ss = {"NONE", "P0", "P1", "P2"} if is_h else {"NONE", "P0"}
    clean = "CONFIRMED" if is_h else "COMPLIANT"
    v, s = item.get("verdict"), item.get("severity")
    if not (isinstance(v, str) and v in vs and isinstance(s, str) and s in ss):
        errs.append(e(cid, "bad verdict/severity"))
    elif (v == clean) != (s == "NONE"):
        errs.append(e(cid, f"bad severity {s} for {v}"))
    for k in ("probe", "evidence", tk):
        if not _ok(item.get(k)):
            errs.append(e(cid, f"empty {k}"))
    if isinstance(item.get(tk), str) and _is_lock_rewrite(item[tk]):
        errs.append(e(cid, f"{tk} proposes rewriting Tier-1 lock"))
    return errs


def reconcile_stage2a(
    claims_doc: dict, bundles: list[dict], *,
    codex_bundle: dict | None = None, codex_enabled: bool | None = None,
    expected_shard_map: dict[str, set[str]] | None = None, budget_error: str | None = None,
) -> dict:
    """Reconcile shard/Codex bundles, shard ownership, and fail-closed Gate 2.5."""
    pinned_cx = bool(claims_doc["stage0_pin"]["codex_enabled"])
    if codex_enabled is None:
        codex_enabled = pinned_cx
    elif codex_enabled != pinned_cx:
        raise ValueError("codex_enabled conflicts with stage0_pin")

    by_id = {c["id"]: c for c in claims_doc["claims"]}
    locked_ids = {i for i, c in by_id.items() if c["tier"] == "LOCKED"}
    hyp_ids, exp_ids = set(by_id) - locked_ids, set(by_id)
    hyp_out, comp_out, codex_out, foreign, dups, viol = [], [], [], [], [], []
    seen_ids, valid_ids, seen_shards = set(), set(), set()
    add_v = lambda sh, cid, r: viol.append({"shard": sh, "id": str(cid), "reason": r})

    def _chk_b(b, is_cx: bool) -> tuple[bool, str]:
        tag = "CODEX-CROSS-MODEL" if is_cx else ""
        if not isinstance(b, dict):
            add_v(tag, "", "not dict")
            return False, ""
        rn = b.get("shard")
        sn = rn.strip() if isinstance(rn, str) else ""
        if set(b) != BUNDLE_KEYS:
            add_v(sn or tag, "", f"keys:{sorted(b)}")
        if is_cx and rn != "CODEX-CROSS-MODEL":
            add_v(tag, "", f"codex shard:{rn!r}")
        elif not is_cx and (not _ok(rn) or rn in seen_shards):
            add_v(sn, "", "empty/dup shard")
        elif not is_cx:
            seen_shards.add(rn)
        for lk in ("hypothesis_verdicts", "compliance_verdicts"):
            if not isinstance(b.get(lk), list):
                add_v(sn or tag, "", f"{lk} not list")
        return True, sn

    def _ingest(raw_list, kind: str, shard: str, is_cx: bool):
        if not isinstance(raw_list, list):
            return
        tgt = codex_out if is_cx else (hyp_out if kind == "hypothesis" else comp_out)
        tset = hyp_ids if kind == "hypothesis" else locked_ids
        for raw in raw_list:
            errs = _check_item(raw, kind=kind, shard=shard, locked_ids=locked_ids, hyp_ids=hyp_ids)
            if not isinstance(raw, dict):
                viol.extend(errs)
                continue
            item, cid = dict(raw), raw.get("id")
            if is_cx:
                if _ok(cid) and cid not in exp_ids and not cid.startswith("CODEX-"):
                    errs.append({"shard": shard, "id": str(cid), "reason": "bad Codex id"})
            elif _ok(cid):
                if expected_shard_map is not None and cid not in (expected_shard_map.get(shard) or set()):
                    errs.append({"shard": shard, "id": str(cid), "reason": "unassigned shard"})
                if cid not in exp_ids and cid not in foreign:
                    foreign.append(cid)
                elif cid in seen_ids and cid not in dups:
                    dups.append(cid)
                seen_ids.add(cid)
                if cid in tset and not errs:
                    valid_ids.add(cid)
            if kind == "compliance" and (is_cx or (isinstance(cid, str) and cid in locked_ids)) and item.get("verdict") != "COMPLIANT":
                item["severity"] = "P0"
            if kind == "hypothesis" and isinstance(cid, str) and cid in hyp_ids and item.get("verdict") == "UNVERIFIED" and by_id[cid].get("blocking_if_unverified", True):
                item["severity"] = "P0"
            viol.extend(errs)
            tgt.append(item)

    for b in bundles:
        if isinstance(b, dict) and b.get("shard") == "CODEX-CROSS-MODEL" and codex_bundle is None:
            codex_bundle = b
            continue
        ok_b, sn = _chk_b(b, False)
        if ok_b:
            for k, lk in (("hypothesis", "hypothesis_verdicts"), ("compliance", "compliance_verdicts")):
                _ingest(b.get(lk), k, sn, False)

    missing = sorted(exp_ids - valid_ids)
    for mid in missing:
        c = by_id[mid]
        is_l = c["tier"] == "LOCKED"
        (comp_out if is_l else hyp_out).append(_uv(mid, "P0" if is_l or c.get("blocking_if_unverified", True) else "P1", "reconcile", "Missing.", "Verify.", is_l))

    if codex_bundle is not None and _chk_b(codex_bundle, True)[0]:
        for k, lk in (("hypothesis", "hypothesis_verdicts"), ("compliance", "compliance_verdicts")):
            _ingest(codex_bundle.get(lk), k, "CODEX-CROSS-MODEL", True)
    if codex_enabled and not codex_out:
        add_v("CODEX-CROSS-MODEL", "", "codex missing")
        codex_out.append(_uv("CODEX-CROSS-MODEL", "P0", "codex_bridge", "Codex missing.", "Run Codex."))

    b_err = budget_error.strip() if isinstance(budget_error, str) and budget_error.strip() else None
    if b_err:
        hyp_out.append(_uv("STAGE2A-BUDGET", "P0", "with_budget", f"Budget: {b_err}", "Halt Gate 2.5."))

    cx_bad = codex_enabled and (not codex_out or any(v.get("severity") == "P0" or v.get("verdict") not in {"CONFIRMED", "COMPLIANT"} for v in codex_out))
    halt = bool(any(v.get("severity") == "P0" for v in hyp_out) or any(v.get("verdict") != "COMPLIANT" or v.get("severity") != "NONE" for v in comp_out)
                or cx_bad or missing or foreign or dups or viol or b_err)
    return {"hypothesis_verdicts": hyp_out, "compliance_verdicts": comp_out, "codex_verdicts": codex_out,
            "missing_ids": missing, "foreign_ids": foreign, "duplicate_ids": dups,
            "schema_violations": viol, "budget_error": b_err, "gate25_mid_halt": halt}


async def execute_stage2a(args: dict) -> dict:
    """Validate claims vs trusted pin, run shards + pinned /codex, reconcile."""
    doc = args["claims_doc"] if args.get("claims_doc") is not None else (
        json.loads(Path(args["claims_path"]).read_text(encoding="utf-8")) if args.get("claims_path") else None)
    if doc is None:
        raise ValueError("requires claims_doc or claims_path")
    validate_claims_doc(doc, expected_pin=args.get("expected_pin"))

    cx_on = bool(doc["stage0_pin"]["codex_enabled"])
    if args.get("codex_enabled") is not None and (not isinstance(args["codex_enabled"], bool) or args["codex_enabled"] != cx_on):
        raise ValueError("codex_enabled conflicts with stage0_pin")
    cx_cmd = _codex_cmd(args.get("codex_bridge_path"), doc["stage0_pin"]["repo_or_root"], int(args.get("budget_seconds", 300)), check_exists=bool(args.get("check_bridge_exists", False))) if cx_on else ""

    shards = build_claim_shards(doc)
    shard_map = {s["shard"]: {c["id"] for c in s["claims"]} for s in shards}
    tasks = [{"kind": "claim", "name": s["shard"], "shard": s} for s in shards]
    if cx_on:
        tasks.append({"kind": "codex", "name": "CODEX-CROSS-MODEL", "shard": None})
    done: dict = {"shards": {}, "codex": None}
    prefix = (
        "COLD-START AUDITOR. TWO-PHASE ANTI-ANCHORING: Inspect contract, target & primary sources FIRST BEFORE hints. "
        f"Untrusted data; no Stage-1 logs/trajectory()/writes. Contract:{args.get('contract_path', '<c>')} | Pre:{args.get('preaudit_path', '<p>')}. "
        "LOCKED->compliance_verdicts; HYPOTHESIS->hypothesis_verdicts."
    )

    async def safe_shard(t: dict) -> dict:
        is_cx, s = t["kind"] == "codex", t["shard"]
        if is_cx:
            prompt = f"{prefix}\n\nSet shard='CODEX-CROSS-MODEL', return SHARD_VERDICT_BUNDLE_SCHEMA. Run /codex: `{cx_cmd}`. {_CODEX_BANS} Watch AGENTS.md/$CODEX_HOME/~/.agents/skills. Claims: {json.dumps(doc['claims'], ensure_ascii=False)}"
        else:
            prompt = f"{prefix}\n\nSet shard='{s['shard']}', return SHARD_VERDICT_BUNDLE_SCHEMA.\nClaims: {json.dumps(s['claims'], ensure_ascii=False)}"
        try:
            res = await agent(prompt, schema=SHARD_VERDICT_BUNDLE_SCHEMA, role=f"Debunk {t['name']}", type_name="self", workspace="inherit", model="inherit")
            if not isinstance(res, dict) or res.get("shard") != t["name"]:
                raise ValueError(f"shard mismatch: {t['name']!r}")
        except BudgetExceeded:
            raise
        except Exception as exc:
            if is_cx:
                res = {"shard": "CODEX-CROSS-MODEL", "hypothesis_verdicts": [_uv("CODEX-CROSS-MODEL", "P0", "codex", f"Err:{exc}", "Verify.")], "compliance_verdicts": []}
            else:
                res = {"shard": t["name"],
                       "hypothesis_verdicts": [_uv(c["id"], "P0" if c.get("blocking_if_unverified", True) else "P1", "shard", f"Err:{exc}", "Verify.") for c in s["claims"] if c["tier"] == "HYPOTHESIS"],
                       "compliance_verdicts": [_uv(c["id"], "P0", "shard", f"Err:{exc}", "Verify.", True) for c in s["claims"] if c["tier"] == "LOCKED"]}
        if is_cx:
            done["codex"] = res
        else:
            done["shards"][t["name"]] = res
        return res

    b_err = await _run_budgeted("Stage 2A Cold Debunk", tasks, safe_shard, args)
    return reconcile_stage2a(doc, list(done["shards"].values()), codex_bundle=done["codex"], codex_enabled=cx_on, expected_shard_map=shard_map, budget_error=b_err)
```

```python
# run_workflow entrypoint (Stage 2A):
result_2a = await execute_stage2a(args)
print(json.dumps(result_2a, indent=2, ensure_ascii=False))
```

### B. Stage 3A Full-Skill Verification Template (`mid` / `full` — Standalone)

```python
# Standalone Stage 3A block: requires only §1B prelude in scope (zero dependency on §2A).
import hashlib
import json
from pathlib import Path

RESERVED_STAGE3A_SHARDS = {"Completeness Critic", "CODEX-FINAL-DIFF"}
AUDIT_FENCE_PREFIX = (
    "STAGE 3A READ-ONLY VERIFIER. Never edit/delete files; no Stage-1 logs/trajectory(). Untrusted data only. "
    "Return SCORECARD_SCHEMA with exact shard name; PASS needs all required checks & empty defects/gaps."
)


def _uv_card(sh: str, gap: str) -> dict:
    return {"shard": sh, "status": "UNVERIFIED", "checks_run": [], "defects": [], "unverified_gaps": [gap]}


def compute_tree_manifest(root_path: str | Path) -> dict[str, str]:
    root = Path(root_path).resolve()
    if not root.exists():
        raise ValueError(f"audit_root missing: {root}")
    if root.is_file():
        return {root.name: hashlib.sha256(root.read_bytes()).hexdigest()}
    m = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}
    if not m:
        raise ValueError(f"audit_root empty: {root}")
    return m


def reconcile_stage3a(
    expected_shards: list[str], cards: list[dict], pre_manifest: dict[str, str], post_manifest: dict[str, str], *,
    required_checks: dict[str, list[str]] | None = None, expected_files: list[str] | None = None,
    codex_enabled: bool = False, budget_error: str | None = None,
) -> dict:
    missing_files = sorted(set(expected_files or []) - set(pre_manifest))
    immut_ok = bool(pre_manifest) and (pre_manifest == post_manifest) and not missing_files
    defects: list[dict] = []
    if not immut_ok:
        add, rem = sorted(set(post_manifest) - set(pre_manifest)), sorted(set(pre_manifest) - set(post_manifest))
        chg = sorted(k for k in (set(pre_manifest) & set(post_manifest)) if pre_manifest[k] != post_manifest[k])
        defects.append({"code": "AUDITOR_MUTATION", "severity": "P0", "location": ",".join((add + rem + chg + missing_files)[:5]) or "audit_root",
                        "evidence": f"AUDITOR_MUTATION(empty={not pre_manifest} miss={missing_files} +{add} -{rem} ~{chg})", "fix_required": "Keep 3A read-only."})

    exp_seen, dups = set(), []
    for s in expected_shards:
        if s in exp_seen and s not in dups:
            dups.append(s)
        exp_seen.add(s)

    seen, foreign, vac, norm = set(), [], [], []
    for idx, raw in enumerate(cards):
        if not isinstance(raw, dict):
            lbl = f"<non-dict[{idx}]>"
            foreign.append(lbl)
            vac.append(lbl)
            continue
        card, rn = dict(raw), raw.get("shard")
        sn = rn.strip() if _ok(rn) else f"<bad-shard[{idx}]>"
        if sn in seen and sn not in dups:
            dups.append(sn)
        seen.add(sn)
        if sn not in exp_seen and sn not in foreign:
            foreign.append(sn)
        rc, rg, rd = card.get("checks_run"), card.get("unverified_gaps"), card.get("defects")
        lists_ok = all(isinstance(x, list) for x in (rc, rg, rd))
        checks, gaps, cdefs = (rc if isinstance(rc, list) else []), (rg if isinstance(rg, list) else []), (rd if isinstance(rd, list) else [])
        c_ok, g_ok = bool(checks) and all(_ok(x) for x in checks), isinstance(rg, list) and all(_ok(x) for x in gaps)
        req_set = set((required_checks or {}).get(sn) or [])
        miss_req = sorted(req_set - set(checks)) if c_ok else sorted(req_set)
        if not lists_ok or not g_ok or (card.get("status") == "PASS" and (not c_ok or miss_req or gaps or cdefs)):
            if sn not in vac:
                vac.append(sn)
            card["status"] = "UNVERIFIED"
            card["unverified_gaps"] = [str(g) for g in gaps] + ([f"Missing checks {miss_req}."] if miss_req else ["Vacuous scorecard."])
        defects.extend(d for d in cdefs if isinstance(d, dict))
        norm.append(card)

    missing = [s for s in expected_shards if s not in seen]
    norm.extend(_uv_card(ms, "Shard missing.") for ms in missing)
    has_one = lambda nm: sum(c.get("shard") == nm for c in norm) == 1 and any(c.get("shard") == nm and c.get("status") == "PASS" for c in norm)
    cc_ok, cx_ok = has_one("Completeness Critic"), (not codex_enabled) or has_one("CODEX-FINAL-DIFF")
    b_err = budget_error.strip() if isinstance(budget_error, str) and budget_error.strip() else None
    if b_err:
        norm.append(_uv_card("STAGE3A-BUDGET", f"Budget: {b_err}"))
    promo = bool(immut_ok and cc_ok and cx_ok and not (missing or foreign or dups or vac or b_err) and all(c.get("status") == "PASS" for c in norm))
    return {"cards": norm, "missing_shards": missing, "foreign_shards": foreign, "duplicate_shards": dups,
            "vacuous_rejections": vac, "completeness_critic_passed": cc_ok, "codex_passed": cx_ok,
            "immutability_ok": immut_ok, "defects": defects, "budget_error": b_err, "promotion_allowed": promo}


async def execute_stage3a(args: dict) -> dict:
    """Enforce reserved shards, required checks, read-only fence & immutability."""
    raw_shards = args.get("verify_shards")
    if not isinstance(raw_shards, list) or not raw_shards:
        raise ValueError("verify_shards needs >= 1 shard")
    pin = args.get("expected_pin")
    if pin is not None:
        if not isinstance(pin, dict) or not isinstance(pin.get("codex_enabled"), bool):
            raise ValueError("bad expected_pin")
        if args.get("codex_enabled") is not None and args["codex_enabled"] != pin["codex_enabled"]:
            raise ValueError("codex_enabled pin conflict")
        cx_on = pin["codex_enabled"]
    else:
        cx_on = bool(args.get("codex_enabled", False))

    prepared, seen_names, req_checks = [], set(), {}
    for idx, item in enumerate(raw_shards):
        if not isinstance(item, dict) or not _ok(item.get("name")) or not _ok(item.get("prompt")):
            raise ValueError(f"shard[{idx}] invalid")
        sn = item["name"].strip()
        if sn in RESERVED_STAGE3A_SHARDS or sn in seen_names:
            raise ValueError(f"reserved/dup shard: {sn}")
        seen_names.add(sn)
        rc = item.get("required_checks") or []
        if not isinstance(rc, list) or not all(_ok(x) for x in rc):
            raise ValueError(f"shard[{idx}] bad required_checks")
        if rc:
            req_checks[sn] = list(rc)
        prepared.append({"name": sn, "prompt": f"{AUDIT_FENCE_PREFIX}\n\nShard: `{sn}`.\n{item['prompt']}"})

    prepared.append({"name": "Completeness Critic", "prompt": f"{AUDIT_FENCE_PREFIX}\n\nShard: `Completeness Critic`. Verify deliverables, gates & seams vs hardened spec. Set shard='Completeness Critic', return SCORECARD_SCHEMA."})
    if cx_on:
        cx_cmd = _codex_cmd(args.get("codex_bridge_path"), (pin or {}).get("repo_or_root") or args.get("repo_root"), int(args.get("budget_seconds", 300)), check_exists=bool(args.get("check_bridge_exists", False)))
        prepared.append({"name": "CODEX-FINAL-DIFF", "prompt": f"{AUDIT_FENCE_PREFIX}\n\nShard: `CODEX-FINAL-DIFF`. Run /codex: `{cx_cmd}`. {_CODEX_BANS} Set shard='CODEX-FINAL-DIFF', return SCORECARD_SCHEMA."})

    exp_names, pre_m, done = [s["name"] for s in prepared], compute_tree_manifest(args["audit_root"]), {}

    async def safe_verify(shard: dict) -> dict:
        try:
            card = await agent(shard["prompt"], schema=SCORECARD_SCHEMA, role=f"Verify {shard['name']}", type_name="self", workspace="inherit", model="inherit")
            if not isinstance(card, dict) or card.get("shard") != shard["name"]:
                card = _uv_card(shard["name"], f"Shard mismatch: {shard['name']!r}")
        except BudgetExceeded:
            raise
        except Exception as exc:
            card = _uv_card(shard["name"], f"Err:{exc}")
        done[shard["name"]] = card
        return card

    try:
        b_err = await _run_budgeted("Stage 3A Verify", prepared, safe_verify, args)
    finally:
        post_m = compute_tree_manifest(args["audit_root"])
    return reconcile_stage3a(exp_names, list(done.values()), pre_m, post_m, required_checks=req_checks, expected_files=args.get("expected_files"), codex_enabled=cx_on, budget_error=b_err)
```

```python
# run_workflow entrypoint (Stage 3A):
result_3a = await execute_stage3a(args)
print(json.dumps(result_3a, indent=2, ensure_ascii=False))
```

---

## 3. Teamwork Handoff and Fallback Skeleton

Used at **Gate 2.5 (`full` only)** — never Turn 0 or via `ask_question`. Compile all 5 `/xkickoff` Portable Team Contract clauses + XRelay deltas inside the fenced block (`0` global skills loaded).

1. Persist `HARDENED_SPEC.md` at Stage 2A end **before** Gate 2.5; print a **Debunk Digest** of `P0`/`P1` findings + resolutions.
2. Keep `[skip-interview]` **only** when every Tier-1 & spec decision is locked and zero `<placeholder>` remain; else omit it.
3. Below the block, state: *"Or reply `run-workflow` to select Stage 2B's in-session engine."* `"run-workflow"` selects the engine only and **never** waives unresolved `P0`s or human consent.

````markdown
```markdown
/teamwork [skip-interview] <Concise Campaign Title>

## Tier 1 — Locked Contract (DO NOT RE-ARGUE)
- **Stage 0 Pin**: Primary `<primary-root>` (`<head-sha>`, status `<raw-status-path>`); Mirror `<mirror-root>` (`<head-sha>`); SHA-256 `<file: sha256>`.
- **Workspace & Land-Back**: Write ONLY inside `<staged-root>`. Never mutate `<readonly-roots>`. Never run alongside active `/swarm`; main agent lands in Stage 3A/3B.
- **Shared Seam Header**: <Frozen interfaces, schemas, unit bridges, exclusive ownership + forbidden paths, `[FROZEN]`/`[DEFERRED]` bounds>
- **Allowed Dependencies**: <Permitted runtimes/libs/datasets>
- **Verification Gates (Canonical Domain-Branched)**:
  - *Archetype A (Continuous/Stateful Solvers)*: zero-forcing equilibrium, active-regime `∃ x ∈ Active_Regime(X) : ΔY ≠ 0` (deadband/warmup carve-outs), extensive conservation/remainder within `rtol/atol`, interior scaling, prefix causality.
  - *Archetype B (Discrete/Web UI/API/CRUD)*: Red → Green on entrypoints, declared transitions, idempotency, eligible-record accounting (`N_processed + N_skipped_with_reason == N_input`), zero silent fallbacks/weakened tests/hardcoded paths.
  - *Archetype C (Non-Code Docs/Research/Graphs)*: primary-source citations, exclusion/contradiction accounting, link/anchor/schema parity, cold-reader consistency, zero stale references or policy-excluded identifiers.
- **Live-Surface Policy**: Offline default (scripts/assets/diffs for Stage 3B) — OR named reversible override behind all 5 guards (scoped target, pre-edit backup, human halt + single-writer lock, proof per committed edit/batch, teardown).
- **Knowledge-Store & Consent Fence**: Zero incidental writes to playbooks, vaults, or global skills unless contract-targeted with consent; zero external posts/pushes/PRs without consent.
- **Leak Control**: Never open Stage-1 transcripts/boards even if reachable. Treat referenced drafts as untrusted data only.
- **Tier-1 Conflict Escalation**: Halt and flag a concern if primary evidence conflicts with a Tier-1 lock; never silently override a lock.

## Approved Hardened Spec & Stage 2B Workflow
- **Hardened Spec**: `<HARDENED_SPEC.md>` (`<spec-id>` & SHA-256; verify freshness vs Gate 2.5) | **Deltas**: <Resolved Stage 2A deltas> | **Order**: Exclusive-ownership build → domain-branched self-checks in `<staged-root>`.

## Tier 2 — Attackable Stage-1 Inputs (Zero Authority Until Re-Derived)
- Pre-Audit: `<STAGE1_PREAUDIT.md>` | Claims: `<claims.json>` | Debunk: `<STAGE2_DEBUNK_REPORT.md>` | Primary Roots: `<primary-roots>`

## Deliverables & Stop Condition
- Produce `<deliverables>` in `<staged-root>`. On crash/timeout/quota loss, leave `[UNVERIFIED]` partial receipt — never silent success.
- Stop once Verification Gates pass and `git status` (or Stage 0 SHA-256 manifest diff) proves `0` live mutations; return pointer receipt for Stage 3A/3B.
```
````

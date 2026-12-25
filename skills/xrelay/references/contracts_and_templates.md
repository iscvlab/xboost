# XRelay v2 Contracts, Schemas & Workflow Templates

> **Owner**: [`../SKILL.md`](../SKILL.md) (`/xrelay`). **Pointers**: Sizing → `/xultra` • Team Contract → `/xkickoff` • Probes → `/xboost` • Bridge → `../../codex/SKILL.md` • Runtime → `run-workflow`.

## Contents
- [1. Claims and Verdict Schemas](#1-claims-and-verdict-schemas)
- [2. Stage 2A and 3A Workflow Templates](#2-stage-2a-and-3a-workflow-templates)
- [3. Teamwork Handoff and Fallback Skeleton](#3-teamwork-handoff-and-fallback-skeleton)

---

## 1. Claims and Verdict Schemas

### A. `claims.json` Schema (`mid` / `full`)

Required/claim: non-empty `id`, `tier`, `bucket`, `claim`, `probe_hint`:
- `LOCKED`: needs `compliance_rule`, forbids `falsification_rule`, `blocking_if_unverified: true`.
- `HYPOTHESIS`: needs `falsification_rule`, forbids `compliance_rule`, bool `blocking_if_unverified` (default `True`).
- `bucket`: `"conservation_invariant"` | `"hostile_world"` | `"tradeoff_sacrifice"`; `>= 1` `HYPOTHESIS` across all 3 unless `bucket_exclusions` maps missing to `"N/A — <reason>"`.
- `stage0_pin`: `repo_or_root`, `commit_or_manifest`, `profile` (`low|mid|full`), bool `codex_enabled`, opt. `additional_pins`, `writable_roots`.

```json
{"schema_version":"xrelay.claims.v2","stage0_pin":{"repo_or_root":"<root>","commit_or_manifest":"<sha>","profile":"mid","codex_enabled":false,"additional_pins":[{"repo_or_root":"<mirror>","commit_or_manifest":"<sha>"}],"writable_roots":["<staged>"]},"bucket_exclusions":{},"claims":[
  {"id":"L-01","tier":"LOCKED","bucket":"conservation_invariant","claim":"No external writes","probe_hint":"Pin diff","compliance_rule":"Write=P0","blocking_if_unverified":true},
  {"id":"H-CON-01","tier":"HYPOTHESIS","bucket":"conservation_invariant","claim":"<Invariant>","probe_hint":"<Probe>","falsification_rule":"<Refute>","blocking_if_unverified":true},
  {"id":"H-HOS-01","tier":"HYPOTHESIS","bucket":"hostile_world","claim":"<Failure>","probe_hint":"<Probe>","falsification_rule":"<Fail>","blocking_if_unverified":true},
  {"id":"H-TRD-01","tier":"HYPOTHESIS","bucket":"tradeoff_sacrifice","claim":"<Trade-off>","probe_hint":"<Check>","falsification_rule":"<Break>","blocking_if_unverified":true}
]}
```

### B. Shared Prelude & Schemas (Prepend to §2A or §2B)

```python
_NE, _ARR = {"type": "string", "minLength": 1}, lambda it: {"type": "array", "items": it}
_OBJ = lambda r, p: {"type": "object", "required": r, "properties": p, "additionalProperties": False}
_EN = lambda v: {"type": "string", "enum": v}
_CODEX_BANS = "FORBIDDEN: `-s workspace-write`, `-s danger-full-access`, `--allow-cua`, `--allow-nested`. Non-zero -> UNVERIFIED."
_ok = lambda v: isinstance(v, str) and bool(v.strip())
_add_u = lambda lst, x: lst.append(x) if x not in lst else None


def _pin_cx(args: dict, pin: dict | None) -> bool:
    if pin is None:
        return bool(args.get("codex_enabled", False))
    if not isinstance(pin, dict) or not isinstance(pin.get("codex_enabled"), bool):
        raise ValueError("bad expected_pin")
    if args.get("codex_enabled") is not None and (not isinstance(args["codex_enabled"], bool) or args["codex_enabled"] != pin["codex_enabled"]):
        raise ValueError("codex_enabled pin conflict")
    return pin["codex_enabled"]


def _codex_cmd(bridge: str, root: str, bsec: int, *, check_exists: bool = False, model: str | None = None, effort: str | None = None, prompt_file: str | None = None, timeout: int | None = None) -> str:
    if bsec <= 1 or not _ok(bridge) or "<" in bridge or not _ok(root):
        raise ValueError("bad codex cfg")
    if check_exists and not Path(bridge).is_file():
        raise ValueError(f"bridge missing: {bridge}")
    cap = bsec - 5 if bsec > 5 else max(1, bsec - 1)
    cto = min(cap, int(timeout)) if timeout is not None and int(timeout) > 0 else cap
    ext = (f' -m "{model.strip()}"' if _ok(model) else "") + (f' --effort "{effort.strip()}"' if _ok(effort) else "")
    pf = f'"{prompt_file.strip()}"' if _ok(prompt_file) else "<prompt>"
    return f'python -B "{bridge}" exec -C "{root}" -s read-only --ephemeral --skip-git-repo-check{ext} --timeout {cto} -f {pf}'


async def _run_budgeted(label: str, items: list, worker, args: dict) -> str | None:
    _ph, _lg, _tk = globals().get("phase", lambda *a: None), globals().get("log", lambda *a: None), globals().get("tokens_used", lambda *a: {"total_tokens": 0})
    async def _go(scope):
        _ph(label); await parallel(items, worker); _lg(f"{label} tokens:", _tk(scope).get("total_tokens", 0))
    try:
        await with_budget(_go, max_tokens=args["budget_tokens"], max_agents=args["budget_agents"], max_seconds=args["budget_seconds"])
        return None
    except BudgetExceeded as exc:
        err = str(exc) or type(exc).__name__; _lg(f"{label} budget:", err); return err


VERDICT_SCHEMA = _OBJ(["id", "verdict", "severity", "probe", "evidence", "spec_delta"], {"id": _NE, "verdict": _EN(["REFUTED", "UPGRADED", "CONFIRMED", "UNVERIFIED"]), "severity": _EN(["NONE", "P0", "P1", "P2"]), "probe": _NE, "evidence": _NE, "spec_delta": _NE})
COMPLIANCE_SCHEMA = _OBJ(["id", "verdict", "severity", "probe", "evidence", "remediation_or_concern"], {"id": _NE, "verdict": _EN(["COMPLIANT", "DRAFT_VIOLATION", "LOCK_CONCERN", "UNVERIFIED"]), "severity": _EN(["NONE", "P0"]), "probe": _NE, "evidence": _NE, "remediation_or_concern": _NE})
SHARD_VERDICT_BUNDLE_SCHEMA = _OBJ(["shard", "hypothesis_verdicts", "compliance_verdicts"], {"shard": _NE, "hypothesis_verdicts": _ARR(VERDICT_SCHEMA), "compliance_verdicts": _ARR(COMPLIANCE_SCHEMA)})
SCORECARD_SCHEMA = _OBJ(["shard", "status", "checks_run", "defects", "unverified_gaps"], {"shard": _NE, "status": _EN(["PASS", "FAIL", "UNVERIFIED"]), "checks_run": _ARR(_NE), "defects": _ARR(_OBJ(["severity", "location", "evidence", "fix_required"], {"severity": _EN(["P0", "P1", "P2"]), "location": _NE, "evidence": _NE, "fix_required": _NE})), "unverified_gaps": _ARR(_NE)})
```

---

## 2. Stage 2A and 3A Workflow Templates

> **Runtime (`run-workflow`)**: Injects `with_budget`, `parallel`, `agent`, `BudgetExceeded`, `phase`, `log`, `tokens_used`. Mark write isolation `[UNVERIFIED]` if `workspace="inherit"` lacks OS sandboxing.

### A. Stage 2A Cold Debunk Template (`mid` / `full`)

```python
# Needs §1B prelude only.
import json, re
from pathlib import Path

VALID_BUCKETS = {"conservation_invariant", "hostile_world", "tradeoff_sacrifice"}
BUNDLE_KEYS = {"shard", "hypothesis_verdicts", "compliance_verdicts"}

# Structural guard (verify_locked_fields_unchanged) is primary; lexical flags lock-rewrites.
_LV = r"(?:rewrit(?:e|ing|ten)|relax(?:ing|ed)?|overrid(?:e|ing|den)|waiv(?:e|ing|ed)|revis(?:e|ing|ed)|suspend(?:ing|ed)?|weaken(?:ing|ed)?|amend(?:ing|ed)?|bypass(?:ing|ed)?|drop(?:ping|ped)?|grant(?:ing)?\s+(?:an?\s+)?exception(?:\s+(?:to|for|from))?)"
_LN = r"(?:(?:the|this|that|all|these|those|human|tier[- ]?1)\s+)*(?:tier[- ]?1(?:\s+(?:rule|lock|constraint|fence|pin)s?)?|locked\s+(?:rule|constraint|claim|requirement)s?|locks?|fences?|pins?|l-\d+)(?!\s+files?\b)"
_LM = r"(?:propose(?:s|d)?|suggest(?:s|ed)?|recommend(?:s|ed)?|should|must|could|ought\s+to|needs?\s+to|please|let'?s)"
_DIR_LOCK_RE = re.compile(rf"(?i)(?:^|\b(?:{_LM}|to)\s+)(?:be\s+)?{_LV}\s+{_LN}\b|\b{_LN}\s+(?:{_LM}\s+)+(?:be\s+)?{_LV}\b")
_CLAUSE_RE = re.compile(r"[.;!\n,]+|\b(?:but|however|instead|yet|and)\b", re.I)
_NEG_RE = re.compile(r"(?i)\b(?:never|not|don't|do\s+not|must\s+not|should\s+not|cannot|can't|without|avoid|forbid)\b")


def _is_lock_rewrite(text: str) -> bool:
    return isinstance(text, str) and any(not _NEG_RE.search(c[:m.start()]) for raw in _CLAUSE_RE.split(text) for c in (raw.strip(),) for m in _DIR_LOCK_RE.finditer(c))


def verify_locked_fields_unchanged(approved_locks: dict, candidate_spec: dict) -> list[str]:
    return [f"locked changed: {k}" for k, v in approved_locks.items() if k not in candidate_spec or candidate_spec[k] != v]


def _uv(cid: str, sev: str, probe: str, ev: str, note: str, comp: bool = False) -> dict:
    return {"id": cid, "verdict": "UNVERIFIED", "severity": "P0" if comp else sev, "probe": probe, "evidence": ev, ("remediation_or_concern" if comp else "spec_delta"): note}


def validate_claims_doc(claims_doc: dict, expected_pin: dict | None = None) -> dict:
    if not isinstance(claims_doc, dict) or claims_doc.get("schema_version") != "xrelay.claims.v2":
        raise ValueError("bad schema_version")
    pin = claims_doc.get("stage0_pin")
    if not (isinstance(pin, dict) and _ok(pin.get("repo_or_root")) and _ok(pin.get("commit_or_manifest")) and pin.get("profile") in {"low", "mid", "full"} and isinstance(pin.get("codex_enabled"), bool)):
        raise ValueError("bad stage0_pin")
    aps, wrs = pin.get("additional_pins"), pin.get("writable_roots")
    if aps is not None and (not isinstance(aps, list) or any(not isinstance(a, dict) or not _ok(a.get("repo_or_root")) or not _ok(a.get("commit_or_manifest")) for a in aps)):
        raise ValueError("bad additional_pins")
    if wrs is not None and (not isinstance(wrs, list) or not all(_ok(w) for w in wrs)):
        raise ValueError("bad writable_roots")
    if expected_pin is not None:
        core = ("repo_or_root", "commit_or_manifest", "profile", "codex_enabled")
        if not isinstance(expected_pin, dict) or not set(core).issubset(expected_pin) or any(pin[k] != expected_pin[k] or type(pin[k]) is not type(expected_pin[k]) for k in core):
            raise ValueError("expected_pin mismatch")
        if "additional_pins" in expected_pin and {(p["repo_or_root"], p["commit_or_manifest"]) for p in (expected_pin.get("additional_pins") or [])} != {(p["repo_or_root"], p["commit_or_manifest"]) for p in (aps or [])}:
            raise ValueError("additional_pins mismatch")
        if "writable_roots" in expected_pin and set(wrs or []) != set(expected_pin.get("writable_roots") or []):
            raise ValueError("writable_roots mismatch")
    claims = claims_doc.get("claims")
    if not isinstance(claims, list) or not claims:
        raise ValueError("claims empty")
    seen, hyp_b, hyp_n = set(), set(), 0
    for c in claims:
        if not isinstance(c, dict) or not all(_ok(c.get(k)) for k in ("id", "claim", "probe_hint")):
            raise ValueError("claim missing text")
        cid, tier, bucket = c["id"], c.get("tier"), c.get("bucket")
        if tier not in {"LOCKED", "HYPOTHESIS"} or bucket not in VALID_BUCKETS or cid in seen:
            raise ValueError(f"bad/dup claim: {cid}")
        seen.add(cid)
        rk, fk = ("compliance_rule", "falsification_rule") if tier == "LOCKED" else ("falsification_rule", "compliance_rule")
        blk = c.get("blocking_if_unverified", True)
        if not _ok(c.get(rk)) or fk in c or not isinstance(blk, bool) or (tier == "LOCKED" and blk is not True):
            raise ValueError(f"{tier} {cid} invalid")
        if tier == "HYPOTHESIS":
            hyp_n += 1; hyp_b.add(bucket)
    if hyp_n == 0:
        raise ValueError("need >= 1 HYPOTHESIS")
    miss, excl = VALID_BUCKETS - hyp_b, claims_doc.get("bucket_exclusions")
    if miss and (not isinstance(excl, dict) or any(not isinstance(excl.get(m), str) or not excl[m].startswith("N/A \u2014 ") or not excl[m][6:].strip() for m in miss)):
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
        errs.append(e(cid, "wrong tier"))
    if not is_h and "spec_delta" in item:
        errs.append(e(cid, "bad spec_delta"))
    if (extra := set(item) - {"id", "verdict", "severity", "probe", "evidence", tk}):
        errs.append(e(cid, f"extra:{sorted(extra)}"))
    vs, ss, clean = ({"REFUTED", "UPGRADED", "CONFIRMED", "UNVERIFIED"}, {"NONE", "P0", "P1", "P2"}, "CONFIRMED") if is_h else ({"COMPLIANT", "DRAFT_VIOLATION", "LOCK_CONCERN", "UNVERIFIED"}, {"NONE", "P0"}, "COMPLIANT")
    v, s = item.get("verdict"), item.get("severity")
    if not (isinstance(v, str) and v in vs and isinstance(s, str) and s in ss):
        errs.append(e(cid, "bad verdict/sev"))
    elif (v == clean) != (s == "NONE"):
        errs.append(e(cid, f"bad {s}/{v}"))
    errs.extend(e(cid, f"empty {k}") for k in ("probe", "evidence", tk) if not _ok(item.get(k)))
    if isinstance(item.get(tk), str) and _is_lock_rewrite(item[tk]):
        errs.append(e(cid, f"{tk} Tier-1 rewrite"))
    return errs


def reconcile_stage2a(
    claims_doc: dict, bundles: list[dict], *, codex_bundle: dict | None = None,
    codex_enabled: bool | None = None, expected_shard_map: dict[str, set[str]] | None = None, budget_error: str | None = None,
) -> dict:
    pinned_cx = bool(claims_doc["stage0_pin"]["codex_enabled"])
    if codex_enabled is None:
        codex_enabled = pinned_cx
    elif codex_enabled != pinned_cx:
        raise ValueError("codex_enabled pin conflict")
    by_id = {c["id"]: c for c in claims_doc["claims"]}
    locked_ids = {i for i, c in by_id.items() if c["tier"] == "LOCKED"}
    hyp_ids, exp_ids = set(by_id) - locked_ids, set(by_id)
    hyp_out, comp_out, codex_out, foreign, dups, viol = [], [], [], [], [], []
    seen_ids, valid_ids, seen_shards = set(), set(), set()
    mk_v = lambda sh, cid, r: {"shard": sh, "id": str(cid), "reason": r}
    add_v = lambda sh, cid, r: viol.append(mk_v(sh, cid, r))
    pairs = (("hypothesis", "hypothesis_verdicts"), ("compliance", "compliance_verdicts"))

    def _chk_b(b, is_cx: bool) -> tuple[bool, str]:
        tag = "CODEX-CROSS-MODEL" if is_cx else ""
        if not isinstance(b, dict):
            add_v(tag, "", "not dict"); return False, ""
        rn = b.get("shard"); sn = rn.strip() if isinstance(rn, str) else ""
        if set(b) != BUNDLE_KEYS:
            add_v(sn or tag, "", f"keys:{sorted(b)}")
        if is_cx and rn != "CODEX-CROSS-MODEL":
            add_v(tag, "", f"codex shard:{rn!r}")
        elif not is_cx and (not _ok(rn) or rn in seen_shards):
            add_v(sn, "", "empty/dup shard")
        elif not is_cx:
            seen_shards.add(rn)
        for _, lk in pairs:
            if not isinstance(b.get(lk), list):
                add_v(sn or tag, "", f"{lk} not list")
        return True, sn

    def _ingest(raw_list, kind: str, shard: str, is_cx: bool):
        if not isinstance(raw_list, list):
            return
        tgt, tset = (codex_out if is_cx else (hyp_out if kind == "hypothesis" else comp_out)), (hyp_ids if kind == "hypothesis" else locked_ids)
        for raw in raw_list:
            errs = _check_item(raw, kind=kind, shard=shard, locked_ids=locked_ids, hyp_ids=hyp_ids)
            if not isinstance(raw, dict):
                viol.extend(errs); continue
            item, cid = dict(raw), raw.get("id")
            if is_cx:
                if _ok(cid) and cid not in exp_ids and not cid.startswith("CODEX-"):
                    errs.append(mk_v(shard, cid, "bad Codex id"))
            elif _ok(cid):
                if expected_shard_map is not None and cid not in (expected_shard_map.get(shard) or set()):
                    errs.append(mk_v(shard, cid, "unassigned shard"))
                if cid not in exp_ids:
                    _add_u(foreign, cid)
                elif cid in seen_ids:
                    _add_u(dups, cid)
                seen_ids.add(cid)
                if cid in tset and not errs:
                    valid_ids.add(cid)
            if kind == "compliance" and (is_cx or (isinstance(cid, str) and cid in locked_ids)) and item.get("verdict") != "COMPLIANT":
                item["severity"] = "P0"
            if kind == "hypothesis" and isinstance(cid, str) and cid in hyp_ids and item.get("verdict") == "UNVERIFIED" and by_id[cid].get("blocking_if_unverified", True):
                item["severity"] = "P0"
            viol.extend(errs); tgt.append(item)

    for b in bundles:
        if isinstance(b, dict) and b.get("shard") == "CODEX-CROSS-MODEL" and codex_bundle is None:
            codex_bundle = b; continue
        ok_b, sn = _chk_b(b, False)
        if ok_b:
            for k, lk in pairs:
                _ingest(b.get(lk), k, sn, False)
    missing = sorted(exp_ids - valid_ids)
    for mid in missing:
        c = by_id[mid]; is_l = c["tier"] == "LOCKED"
        (comp_out if is_l else hyp_out).append(_uv(mid, "P0" if is_l or c.get("blocking_if_unverified", True) else "P1", "reconcile", "Missing.", "Verify.", is_l))
    if codex_bundle is not None and _chk_b(codex_bundle, True)[0]:
        for k, lk in pairs:
            _ingest(codex_bundle.get(lk), k, "CODEX-CROSS-MODEL", True)
    if codex_enabled and not codex_out:
        add_v("CODEX-CROSS-MODEL", "", "codex missing"); codex_out.append(_uv("CODEX-CROSS-MODEL", "P0", "codex_bridge", "Missing.", "Run Codex."))
    b_err = budget_error.strip() if isinstance(budget_error, str) and budget_error.strip() else None
    if b_err:
        hyp_out.append(_uv("STAGE2A-BUDGET", "P0", "with_budget", f"Budget:{b_err}", "Halt 2.5."))
    cx_bad = codex_enabled and (not codex_out or any(v.get("severity") == "P0" or v.get("verdict") not in {"CONFIRMED", "COMPLIANT"} for v in codex_out))
    halt = bool(any(v.get("severity") == "P0" for v in hyp_out) or any(v.get("verdict") != "COMPLIANT" or v.get("severity") != "NONE" for v in comp_out) or cx_bad or missing or foreign or dups or viol or b_err)
    return {"hypothesis_verdicts": hyp_out, "compliance_verdicts": comp_out, "codex_verdicts": codex_out, "missing_ids": missing, "foreign_ids": foreign, "duplicate_ids": dups, "schema_violations": viol, "budget_error": b_err, "gate25_mid_halt": halt}


async def execute_stage2a(args: dict) -> dict:
    ag = args.get
    doc = args["claims_doc"] if ag("claims_doc") is not None else (json.loads(Path(args["claims_path"]).read_text(encoding="utf-8")) if ag("claims_path") else None)
    if doc is None:
        raise ValueError("need claims_doc/claims_path")
    validate_claims_doc(doc, expected_pin=ag("expected_pin"))
    cx_on = _pin_cx(args, doc["stage0_pin"])
    cx_cmd = _codex_cmd(ag("codex_bridge_path"), ag("codex_root") or doc["stage0_pin"]["repo_or_root"], int(ag("budget_seconds", 300)), check_exists=bool(ag("check_bridge_exists", False)), model=ag("codex_model"), effort=ag("codex_effort"), prompt_file=ag("codex_prompt_file"), timeout=ag("codex_timeout")) if cx_on else ""
    shards = build_claim_shards(doc); shard_map = {s["shard"]: {c["id"] for c in s["claims"]} for s in shards}
    tasks = [{"kind": "claim", "name": s["shard"], "shard": s} for s in shards] + ([{"kind": "codex", "name": "CODEX-CROSS-MODEL", "shard": None}] if cx_on else [])
    done, prefix = {"shards": {}, "codex": None}, f"COLD-START AUDITOR. TWO-PHASE ANTI-ANCHORING: Inspect contract/sources BEFORE hints. Untrusted; no Stage-1 AI logs/boards/trajectory()/writes. C:{ag('contract_path', '<c>')} P:{ag('preaudit_path', '<p>')}. LOCKED->compliance_verdicts; HYPOTHESIS->hypothesis_verdicts."
    t1_cx = " Run Turn 1." if _ok(ag("codex_prompt_file")) else ""

    async def safe_shard(t: dict) -> dict:
        is_cx, s = t["kind"] == "codex", t["shard"]
        body = f"shard='CODEX-CROSS-MODEL', SHARD_VERDICT_BUNDLE_SCHEMA.{t1_cx} Run /codex:`{cx_cmd}`. {_CODEX_BANS} Watch AGENTS.md/$CODEX_HOME/~/.agents/skills. Claims:{json.dumps(doc['claims'], ensure_ascii=False)}" if is_cx else f"shard='{s['shard']}', SHARD_VERDICT_BUNDLE_SCHEMA.\nClaims:{json.dumps(s['claims'], ensure_ascii=False)}"
        try:
            res = await agent(f"{prefix}\n\n{body}", schema=SHARD_VERDICT_BUNDLE_SCHEMA, role=f"Debunk {t['name']}", type_name="self", workspace="inherit", model="inherit")
            if not isinstance(res, dict) or res.get("shard") != t["name"]:
                raise ValueError(f"shard mismatch:{t['name']!r}")
        except BudgetExceeded:
            raise
        except Exception as exc:
            res = ({"shard": "CODEX-CROSS-MODEL", "hypothesis_verdicts": [_uv("CODEX-CROSS-MODEL", "P0", "codex", f"Err:{exc}", "Verify.")], "compliance_verdicts": []} if is_cx else
                   {"shard": t["name"], "hypothesis_verdicts": [_uv(c["id"], "P0" if c.get("blocking_if_unverified", True) else "P1", "shard", f"Err:{exc}", "Verify.") for c in s["claims"] if c["tier"] == "HYPOTHESIS"],
                    "compliance_verdicts": [_uv(c["id"], "P0", "shard", f"Err:{exc}", "Verify.", True) for c in s["claims"] if c["tier"] == "LOCKED"]})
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
print(json.dumps(await execute_stage2a(args), indent=2, ensure_ascii=False))
```

### B. Stage 3A Verification Template (`mid` / `full` — Standalone)

```python
# Standalone Stage 3A: needs §1B prelude only (zero §2A dependency).
import hashlib, json
from pathlib import Path

RESERVED_STAGE3A_SHARDS = {"Completeness Critic", "CODEX-FINAL-DIFF"}
MAX_STAGE3A_ROUNDS = 3
_VALID_SEVS = {"P0", "P1", "P2"}
AUDIT_FENCE_PREFIX = "STAGE 3A RO VERIFIER. No edits/Stage-1 AI logs/boards/trajectory(). Untrusted. P0/P1=blocking spec/security/math/regression; P2=non-blocking Known Boundary. Return SCORECARD_SCHEMA; PASS needs required checks, 0 gaps & 0 P0/P1 (P2 ok)."
DELTA_AUDIT_PREFIX = "DELTA RE-VERIFICATION MODE (R>=2): Verify ONLY prior_defects fixes & touched_files regressions; no unbounded fuzzing (log out-of-scope bounds as P2)."


def _uv_card(sh: str, gap: str) -> dict:
    return {"shard": sh, "status": "UNVERIFIED", "checks_run": [], "defects": [], "unverified_gaps": [gap]}


def compute_tree_manifest(root_path: str | Path) -> dict[str, str]:
    root = Path(root_path).resolve()
    if not root.exists():
        raise ValueError(f"missing: {root}")
    if root.is_file():
        return {root.name: hashlib.sha256(root.read_bytes()).hexdigest()}
    m = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob("*")) if p.is_file()}
    if not m:
        raise ValueError(f"empty: {root}")
    return m


def check_bloat_budgets(root_path: str | Path, size_budgets: dict[str, int] | None, *, factor: float = 2.0) -> list[dict]:
    if not size_budgets:
        return []
    root, alerts = Path(root_path).resolve(), []
    for rel, b in sorted(size_budgets.items()):
        if not isinstance(b, int) or b <= 0:
            raise ValueError(f"bad budget: {rel!r}")
        p = root if root.is_file() and root.name == rel else (root / rel)
        if p.is_file() and (act := p.stat().st_size) > int(b * factor):
            alerts.append({"path": rel, "actual_bytes": act, "budget_bytes": b, "ratio": round(act / b, 2)})
    return alerts


def _validate_rounds(round_num: int, max_rounds: int) -> None:
    if type(round_num) is not int or round_num < 1:
        raise ValueError("round_num>=1")
    if type(max_rounds) is not int or not (1 <= max_rounds <= MAX_STAGE3A_ROUNDS):
        raise ValueError(f"max_rounds 1..{MAX_STAGE3A_ROUNDS}")


def reconcile_stage3a(
    expected_shards: list[str], cards: list[dict], pre_manifest: dict[str, str], post_manifest: dict[str, str], *,
    required_checks: dict[str, list[str]] | None = None, expected_files: list[str] | None = None,
    codex_enabled: bool = False, budget_error: str | None = None,
    round_num: int = 1, max_rounds: int = MAX_STAGE3A_ROUNDS, bloat_alerts: list[dict] | None = None,
) -> dict:
    _validate_rounds(round_num, max_rounds)
    miss_f = sorted(set(expected_files or []) - set(pre_manifest))
    immut_ok = bool(pre_manifest) and (pre_manifest == post_manifest) and not miss_f
    defects: list[dict] = []
    if not immut_ok:
        add, rem = sorted(set(post_manifest) - set(pre_manifest)), sorted(set(pre_manifest) - set(post_manifest))
        chg = sorted(k for k in (set(pre_manifest) & set(post_manifest)) if pre_manifest[k] != post_manifest[k])
        defects.append({"code": "AUDITOR_MUTATION", "severity": "P0", "location": ",".join((add + rem + chg + miss_f)[:5]) or "audit_root",
                        "evidence": f"AUDITOR_MUTATION(empty={not pre_manifest} miss={miss_f} +{add} -{rem} ~{chg})", "fix_required": "Keep 3A RO."})
    exp_seen, dups = set(), []
    for s in expected_shards:
        if s in exp_seen:
            _add_u(dups, s)
        exp_seen.add(s)
    seen, foreign, vac, norm = set(), [], [], []
    for idx, raw in enumerate(cards):
        if not isinstance(raw, dict):
            lbl = f"<non-dict[{idx}]>"; foreign.append(lbl); vac.append(lbl); continue
        card, rn = dict(raw), raw.get("shard")
        sn = rn.strip() if _ok(rn) else f"<bad-shard[{idx}]>"
        if sn in seen:
            _add_u(dups, sn)
        seen.add(sn)
        if sn not in exp_seen:
            _add_u(foreign, sn)
        rc, rg, rd = card.get("checks_run"), card.get("unverified_gaps"), card.get("defects")
        lists_ok = all(isinstance(x, list) for x in (rc, rg, rd))
        checks, gaps, cdefs = (rc if isinstance(rc, list) else []), (rg if isinstance(rg, list) else []), (rd if isinstance(rd, list) else [])
        c_ok, g_ok = bool(checks) and all(_ok(x) for x in checks), isinstance(rg, list) and all(_ok(x) for x in gaps)
        bad_defs = [d for d in cdefs if not isinstance(d, dict) or d.get("severity") not in _VALID_SEVS or not all(_ok(d.get(k)) for k in ("location", "evidence", "fix_required"))]
        blk_defs = [d for d in cdefs if isinstance(d, dict) and d.get("severity") in {"P0", "P1"}]
        req_set = set((required_checks or {}).get(sn) or [])
        miss_req = sorted(req_set - set(checks)) if c_ok else sorted(req_set)
        if not lists_ok or not g_ok or bad_defs or (card.get("status") == "PASS" and (not c_ok or miss_req or gaps or blk_defs)):
            _add_u(vac, sn); card["status"] = "UNVERIFIED"
            card["unverified_gaps"] = [str(g) for g in gaps] + ([f"Missing checks {miss_req}."] if miss_req else ["Vacuous/malformed scorecard."])
        defects.extend(d for d in cdefs if isinstance(d, dict)); norm.append(card)
    missing = [s for s in expected_shards if s not in seen]
    norm.extend(_uv_card(ms, "Shard missing.") for ms in missing)
    has_one = lambda nm: sum(c.get("shard") == nm for c in norm) == 1 and any(c.get("shard") == nm and c.get("status") == "PASS" for c in norm)
    cc_ok, cx_ok = has_one("Completeness Critic"), (not codex_enabled) or has_one("CODEX-FINAL-DIFF")
    b_err = budget_error.strip() if isinstance(budget_error, str) and budget_error.strip() else None
    if b_err:
        norm.append(_uv_card("STAGE3A-BUDGET", f"Budget:{b_err}"))
    bloat, cap_hit = list(bloat_alerts or []), round_num > max_rounds
    promo = bool(immut_ok and cc_ok and cx_ok and not (missing or foreign or dups or vac or b_err or bloat or cap_hit) and all(c.get("status") == "PASS" for c in norm))
    return {"cards": norm, "missing_shards": missing, "foreign_shards": foreign, "duplicate_shards": dups, "vacuous_rejections": vac,
            "completeness_critic_passed": cc_ok, "codex_passed": cx_ok, "immutability_ok": immut_ok, "defects": defects, "budget_error": b_err,
            "round_num": round_num, "max_rounds": max_rounds, "mode": "full" if round_num == 1 else "delta",
            "bloat_alerts": bloat, "human_escalation_required": bool(cap_hit or bloat or (not promo and round_num >= max_rounds)), "promotion_allowed": promo}


async def execute_stage3a(args: dict) -> dict:
    ag = args.get
    rnum, rmax = ag("round_num", 1), ag("max_rounds", MAX_STAGE3A_ROUNDS)
    _validate_rounds(rnum, rmax)
    if rnum > rmax:
        return {**reconcile_stage3a([], [], {"_": "_"}, {"_": "_"}, round_num=rnum, max_rounds=rmax), "escalation_reason": f"Cap exceeded ({rnum}>{rmax}); halt."}
    raw_shards = ag("verify_shards")
    if not isinstance(raw_shards, list) or not raw_shards:
        raise ValueError("verify_shards needs >= 1")
    pin = ag("expected_pin"); cx_on = _pin_cx(args, pin); cx_run = cx_on and not bool(rnum >= 2 and ag("reuse_r1_codex_pass"))
    hdr = AUDIT_FENCE_PREFIX if rnum == 1 else f"{AUDIT_FENCE_PREFIX}\n{DELTA_AUDIT_PREFIX}\nprior_defects={json.dumps(ag('prior_defects') or [], ensure_ascii=False)}\ntouched_files={json.dumps(ag('touched_files') or [], ensure_ascii=False)}"
    prepared, seen_names, req_checks = [], set(), {}
    for idx, item in enumerate(raw_shards):
        if not isinstance(item, dict) or not _ok(item.get("name")) or not _ok(item.get("prompt")):
            raise ValueError(f"shard[{idx}] invalid")
        sn = item["name"].strip()
        if sn in RESERVED_STAGE3A_SHARDS or sn in seen_names:
            raise ValueError(f"reserved/dup shard: {sn}")
        seen_names.add(sn); rc = item.get("required_checks") or []
        if not isinstance(rc, list) or not all(_ok(x) for x in rc):
            raise ValueError(f"shard[{idx}] bad required_checks")
        if rc:
            req_checks[sn] = list(rc)
        prepared.append({"name": sn, "prompt": f"{hdr}\n\nShard: `{sn}`.\n{item['prompt']}"})
    prepared.append({"name": "Completeness Critic", "prompt": f"{hdr}\n\nShard: `Completeness Critic`. Verify deliverables, gates & seams vs spec. Return SCORECARD_SCHEMA."})
    if cx_run:
        cx_cmd = _codex_cmd(ag("codex_bridge_path"), ag("codex_root") or (pin or {}).get("repo_or_root") or ag("repo_root"), int(ag("budget_seconds", 300)), check_exists=bool(ag("check_bridge_exists", False)), model=ag("codex_model"), effort=ag("codex_effort"), prompt_file=ag("codex_prompt_file"), timeout=ag("codex_timeout"))
        t1_cx = " Run Turn 1." if _ok(ag("codex_prompt_file")) else ""
        prepared.append({"name": "CODEX-FINAL-DIFF", "prompt": f"{hdr}\n\nShard: `CODEX-FINAL-DIFF`.{t1_cx} Run /codex:`{cx_cmd}`. {_CODEX_BANS} Return SCORECARD_SCHEMA."})
    exp_names, pre_m, bloat, done = [s["name"] for s in prepared], compute_tree_manifest(args["audit_root"]), check_bloat_budgets(args["audit_root"], ag("size_budgets")), {}

    async def safe_verify(shard: dict) -> dict:
        try:
            card = await agent(shard["prompt"], schema=SCORECARD_SCHEMA, role=f"Verify {shard['name']}", type_name="self", workspace="inherit", model="inherit")
            if not isinstance(card, dict) or card.get("shard") != shard["name"]:
                card = _uv_card(shard["name"], f"Shard mismatch:{shard['name']!r}")
        except BudgetExceeded:
            raise
        except Exception as exc:
            card = _uv_card(shard["name"], f"Err:{exc}")
        done[shard["name"]] = card; return card

    try:
        b_err = await _run_budgeted("Stage 3A Verify", prepared, safe_verify, args)
    finally:
        post_m = compute_tree_manifest(args["audit_root"])
    return reconcile_stage3a(exp_names, list(done.values()), pre_m, post_m, required_checks=req_checks, expected_files=ag("expected_files"), codex_enabled=cx_run, budget_error=b_err, round_num=rnum, max_rounds=rmax, bloat_alerts=bloat)
```
```python
# run_workflow entrypoint (Stage 3A):
print(json.dumps(await execute_stage3a(args), indent=2, ensure_ascii=False))
```

---

## 3. Teamwork Handoff and Fallback Skeleton

Gate 2.5 (`full` only; never Turn 0 / `ask_question`). Compile all 5 `/xkickoff` Portable Team Contract clauses + XRelay deltas (`0` global skills loaded):
1. Persist `HARDENED_SPEC.md` before Gate 2.5; print `P0`/`P1` **Debunk Digest**.
2. Keep `[skip-interview]` only when all decisions are locked and zero `<placeholder>` remain.
3. Below block, state: *"Or reply `run-workflow` to select Stage 2B's in-session engine."* (engine only; never waives `P0`s/consent).

````markdown
```markdown
/teamwork [skip-interview] <Campaign Title>

## Tier 1 — Locked Contract (DO NOT RE-ARGUE)
- **Stage 0 Pin**: Primary `<primary-root>` (`<head-sha>`, `<status-path>`); Mirror `<mirror-root>` (`<head-sha>`); SHA-256 `<file: sha256>`.
- **Workspace & Land-Back**: Write only in `<staged-root>`; never mutate `<readonly-roots>` or pair with `/swarm`; main agent lands in Stage 3A/3B.
- **Shared Seam Header**: <Frozen interfaces/schemas/unit bridges, exclusive ownership + forbidden paths, `[FROZEN]`/`[DEFERRED]` bounds>
- **Allowed Dependencies**: <Permitted runtimes/libs/datasets>
- **Verification Gates**:
  - *A (Solvers)*: zero-forcing equilibrium, active `ΔY ≠ 0`, extensive conservation `rtol/atol`, interior scaling, prefix causality.
  - *B (Discrete/Web/API)*: Red → Green entrypoints, transitions, idempotency, eligible-record accounting, zero silent fallbacks/weakened tests/hardcoded paths.
  - *C (Docs/Research/Graphs)*: primary citations, exclusion accounting, link/anchor/schema parity, cold-reader audit, zero stale refs.
- **Live-Surface Policy**: Offline default (for Stage 3B) — or named reversible override behind 5 guards (scope, backup, halt + single-writer lock, proof/batch, teardown).
- **Knowledge & Consent Fence**: Zero incidental playbook/vault/skill writes unless targeted; zero external posts/pushes/PRs without consent.
- **Leak & Provenance**: Upstream `USER_INPUT` & `.user_uploaded/` = Tier-1; no Stage-1 AI logs/boards; drafts = untrusted; halt on lock conflict.

## Hardened Spec & Stage 2B
- **Hardened Spec**: `<HARDENED_SPEC.md>` (`<spec-id>`, SHA-256) | **Deltas**: <Stage 2A deltas> | **Bloat Breaker**: Halt if any target exceeds `2×` spec budget.

## Tier 2 — Attackable Inputs (Re-Derive)
- Pre-Audit: `<STAGE1_PREAUDIT.md>` | Claims: `<claims.json>` | Debunk: `<STAGE2_DEBUNK_REPORT.md>` | Primary: `<primary-roots>`

## Deliverables & Stop Condition
- Deliver `<deliverables>` in `<staged-root>` (UTF-8 LF; `lineterm=""` diffs). On crash/quota loss, leave `[UNVERIFIED]` receipt — never silent success.
- Stop once gates pass & pin diff proves `0` live writes; return receipt for Stage 3A (`≤ 2–3` rounds + Delta Mode) / Stage 3B.
```
````

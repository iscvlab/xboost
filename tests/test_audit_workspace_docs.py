"""Regression tests for skills/xsync/scripts/audit_workspace_docs.py dormant skill discovery."""
import sys

sys.dont_write_bytecode = True

import importlib.util  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = ROOT / "skills" / "xsync" / "scripts" / "audit_workspace_docs.py"


def _load_awd():
    spec = importlib.util.spec_from_file_location("audit_workspace_docs_mod", str(MOD_PATH))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dormant_skill_recognized_without_skills_json_exclude(tmp_path: Path, monkeypatch) -> None:
    """H-CON-04: skills_dormant/<name> resolves by SHA-256 without requiring skills.json['exclude']."""
    awd = _load_awd()
    host_cfg = tmp_path / "host_cfg"
    primary_skills = host_cfg / "skills"
    dormant_xmouse = host_cfg / "skills_dormant" / "xmouse"
    primary_skills.mkdir(parents=True)
    dormant_xmouse.mkdir(parents=True)
    (dormant_xmouse / "SKILL.md").write_text("---\nname: xmouse\n---\nDormant body\n", encoding="utf-8")

    ws = tmp_path / "agent-skills"
    ws_xmouse = ws / "skills" / "xmouse"
    ws_xmouse.mkdir(parents=True)
    (ws_xmouse / "SKILL.md").write_text("---\nname: xmouse\n---\nDormant body\n", encoding="utf-8")

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws: [primary_skills])
    _extra, mirrors, ghosts = awd.discover_federated_context(ws)
    assert ghosts == []
    assert any(src == dormant_xmouse / "SKILL.md" and dst == ws_xmouse / "SKILL.md" for src, dst in mirrors)


def test_legacy_ghost_skill_still_blocked(tmp_path: Path, monkeypatch) -> None:
    """Removing skills.json gating must never mask LEGACY_GHOST_SKILLS."""
    awd = _load_awd()
    host_cfg = tmp_path / "host_cfg"
    primary_skills = host_cfg / "skills"
    primary_skills.mkdir(parents=True)
    legacy_name = sorted(awd.LEGACY_GHOST_SKILLS)[0]
    dormant_legacy = host_cfg / "skills_dormant" / legacy_name
    dormant_legacy.mkdir(parents=True)
    (dormant_legacy / "SKILL.md").write_text("legacy\n", encoding="utf-8")

    ws = tmp_path / "agent-skills"
    (ws / "skills" / legacy_name).mkdir(parents=True)
    (ws / "skills" / legacy_name / "SKILL.md").write_text("legacy\n", encoding="utf-8")

    monkeypatch.setattr(awd, "discover_agent_skill_roots", lambda _ws: [primary_skills])
    _extra, _mirrors, ghosts = awd.discover_federated_context(ws)
    assert any(legacy_name in g for g in ghosts)

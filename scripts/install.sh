#!/usr/bin/env bash
# XBoost Composable Agent Skills (v3.9.0) - Universal Installer (macOS & Linux) - iscvlab/xboost
# Links the 16-skill XBoost (/x*) suite into Claude Code (~/.claude/skills), Grok (~/.grok/skills),
# Gemini/Antigravity (~/.gemini/config/skills), and Cursor/Codex (~/.agents/skills).

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_SRC="$SCRIPT_DIR/skills"

LEGACY_DIRS=(
    "xpublish-audit" "xpublish-qgis"
    "boostx" "briefx" "contextx" "create-skillx" "deep-researchx"
    "kickoffx" "layax" "learnx" "mousex" "obsidianx" "ocrx" "planx" "publishx-audit"
    "publishx-qgis" "researchx" "syncx" "ultrax" "unlimited-ocr" "xlaya"
    "brief" "context" "create-skill" "deep-research" "kickoff" "laya"
    "obsidian-vault" "ocr" "publish-audit" "publish-qgis" "research" "update-doc"
)

echo "============================================================"
echo "  ⚡ XBoost Agent Skills (v3.9.0) - Universal Installer"
echo "============================================================"
echo "Source: $SKILLS_SRC"

MODE="copy"
TARGET_DIR="${AGENT_SKILLS_DIR:-}"
WORKSPACE_DIR=""
HAS_ALL=false
HAS_CLAUDE=false
HAS_AGY=false
HAS_GROK=false
HAS_AGENTS=false
HAS_CODEX=false
HAS_ANY=false

while [ $# -gt 0 ]; do
    case "$1" in
        --symlink)
            MODE="symlink"
            shift
            ;;
        --target)
            TARGET_DIR="$2"
            shift 2
            ;;
        --target=*)
            TARGET_DIR="${1#*=}"
            shift
            ;;
        --all)
            HAS_ALL=true
            HAS_ANY=true
            shift
            ;;
        --claude)
            HAS_CLAUDE=true
            HAS_ANY=true
            shift
            ;;
        --antigravity)
            HAS_AGY=true
            HAS_ANY=true
            shift
            ;;
        --grok)
            HAS_GROK=true
            HAS_ANY=true
            shift
            ;;
        --agents)
            HAS_AGENTS=true
            HAS_ANY=true
            shift
            ;;
        --codex)
            HAS_CODEX=true
            HAS_ANY=true
            shift
            ;;
        *)
            if [ -z "$WORKSPACE_DIR" ] && [ -d "$1" ]; then
                WORKSPACE_DIR="$1"
            fi
            shift
            ;;
    esac
done

INSTALLED_REALPATHS="|"

resolve_realpath() {
    (cd "$1" 2>/dev/null && pwd -P) || printf '%s' "$1"
}

SRC_REAL="$(resolve_realpath "$SKILLS_SRC")"

install_to() {
    local target_dir="$1"
    local name="$2"

    mkdir -p "$target_dir"
    local phys
    phys="$(resolve_realpath "$target_dir")"
    if [ "$phys" == "$SRC_REAL" ]; then
        echo ""
        echo "Skipping self-target $name ($target_dir) — identical to repository source."
        return 0
    fi
    if [[ "$INSTALLED_REALPATHS" == *"|$phys|"* ]]; then
        echo ""
        echo "Skipping $name ($target_dir) — physical directory already updated."
        return 0
    fi
    INSTALLED_REALPATHS="${INSTALLED_REALPATHS}${phys}|"

    echo ""
    echo "Installing into $name ($target_dir)..."

    for old_name in "${LEGACY_DIRS[@]}"; do
        local old_dest="$target_dir/$old_name"
        if [ -L "$old_dest" ] || [ -d "$old_dest" ]; then
            rm -rf "$old_dest"
            echo "  - Removed legacy /$old_name"
        fi
    done

    local dormant_root
    dormant_root="$(dirname "$phys")/skills_dormant"
    for skill in "$SKILLS_SRC"/*; do
        if [ -d "$skill" ]; then
            local skill_name
            skill_name="$(basename "$skill")"
            local dest="$target_dir/$skill_name"
            if [ ! -e "$dest" ] && [ -d "$dormant_root/$skill_name" ]; then
                echo "  ✓ Skipped /$skill_name (intentionally dormant in skills_dormant/)"
                continue
            fi

            if [ -L "$dest" ] || [ -d "$dest" ]; then
                rm -rf "$dest"
            fi
            if [ "$MODE" == "symlink" ]; then
                ln -s "$skill" "$dest"
                echo "  ✓ Linked /$skill_name"
            else
                cp -R "$skill" "$dest"
                echo "  ✓ Installed /$skill_name"
            fi
        fi
    done
}

NO_FLAG=false
if [ "$HAS_ANY" == false ] && [ -z "$TARGET_DIR" ] && [ -z "$WORKSPACE_DIR" ]; then
    NO_FLAG=true
fi

# 0. Custom Agent Target (--target <dir> or $AGENT_SKILLS_DIR)
if [ -n "$TARGET_DIR" ]; then
    install_to "$TARGET_DIR" "Custom Agent Target ($TARGET_DIR)"
fi

# 1. Claude Code
if [ "$HAS_CLAUDE" == true ] || [ "$HAS_ALL" == true ] || { [ "$NO_FLAG" == true ] && [ -d "$HOME/.claude" ]; }; then
    install_to "$HOME/.claude/skills" "Claude Code"
fi

# 2. Gemini / Antigravity
if [ "$HAS_AGY" == true ] || [ "$HAS_ALL" == true ] || { [ "$NO_FLAG" == true ] && [ -d "$HOME/.gemini" ]; }; then
    install_to "$HOME/.gemini/config/skills" "Gemini / Antigravity"
fi

# 3. Grok
GROK_ROOT="${GROK_HOME:-$HOME/.grok}"
if [ "$HAS_GROK" == true ] || [ "$HAS_ALL" == true ] || { [ "$NO_FLAG" == true ] && [ -d "$GROK_ROOT" ]; }; then
    install_to "$GROK_ROOT/skills" "Grok"
fi

# 4. Universal ~/.agents/skills & ~/.codex/skills (avoid duplicating ~/.agents/skills into ~/.codex/skills)
if [ "$HAS_AGENTS" == true ] || [ "$HAS_ALL" == true ] || { [ "$NO_FLAG" == true ] && [ -d "$HOME/.agents" ]; }; then
    install_to "$HOME/.agents/skills" "Universal .agents (Cursor / Codex / Windsurf / Local LLM Agents)"
fi
if [ "$HAS_CODEX" == true ] || { [ "$NO_FLAG" == true ] && [ ! -d "$HOME/.agents" ] && [ -d "$HOME/.codex" ]; }; then
    install_to "$HOME/.codex/skills" "Codex (.codex)"
fi

# 5. Auto-discover ~/.*/skills and ~/.*/config/skills (parity with install.ps1; skip .codex unless explicit)
if [ "$HAS_ALL" == true ] || [ "$NO_FLAG" == true ]; then
    for dotdir in "$HOME"/.*; do
        base_dot="$(basename "$dotdir")"
        [ "$base_dot" = "." ] || [ "$base_dot" = ".." ] && continue
        [ -d "$dotdir" ] || continue
        if [ "$base_dot" = ".codex" ] && [ "$HAS_CODEX" != true ]; then continue; fi
        for sub in "skills" "config/skills"; do
            cand="$dotdir/$sub"
            if [ -d "$cand" ]; then
                install_to "$cand" "Auto-Discovered Agent ($base_dot/$sub)"
            fi
        done
    done
fi

# 6. Target workspace if provided
if [ -n "$WORKSPACE_DIR" ] && [ -d "$WORKSPACE_DIR" ]; then
    install_to "$WORKSPACE_DIR/.agents/skills" "Workspace .agents ($WORKSPACE_DIR)"
    if [ -d "$WORKSPACE_DIR/.claude" ] || [ "$HAS_CLAUDE" == true ] || [ "$HAS_ALL" == true ]; then
        install_to "$WORKSPACE_DIR/.claude/skills" "Workspace .claude ($WORKSPACE_DIR)"
    fi
    if [ -d "$WORKSPACE_DIR/.grok" ] || [ "$HAS_GROK" == true ]; then
        install_to "$WORKSPACE_DIR/.grok/skills" "Workspace .grok ($WORKSPACE_DIR)"
    fi
fi

echo ""
echo "============================================================"
echo "  ✓ XBoost v3.9.0 Installation Complete! All 16 /x* skills ready."
echo "============================================================"

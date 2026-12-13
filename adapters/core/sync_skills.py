#!/usr/bin/env python3
"""Single-source skill renderer and drift verifier across Gemini, Codex, and Claude.

Maintains canonical 34 skill definitions under core/skills/ using four client
path placeholders and renders deterministic client bundles into:
- gemini/skills/
- astra/skills/
- claude/skills/
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

CORE_DIR = Path(__file__).resolve().parent
REPO_ROOT = CORE_DIR.parent
CANONICAL_SKILLS = CORE_DIR / "skills"

TARGETS = {
    "gemini": {
        "bundle_skills": REPO_ROOT / "gemini/skills",
        "vars": {
            "{{COMAD_SKILLS_ROOT}}": "${GEMINI_HOME:-$HOME/.gemini}/config/plugins/comad-world/skills",
            "{{COMAD_SKILLS_TILDE}}": "~/.gemini/config/plugins/comad-world/skills",
            "{{COMAD_BRIDGE_PATH}}": "${GEMINI_HOME:-$HOME/.gemini}/hooks/comad-gemini/memory_bridge.py",
            "{{COMAD_STATE_REL}}": ".comad/gemini",
            "{{COMAD_STATE_ROOT}}": "${GEMINI_HOME:-~/.gemini}/.comad/gemini",
            "{{COMAD_PACKAGE_SRC}}": "~/Programmer/01-comad/comad-world/adapters/gemini",
        },
    },
    "codex": {
        "bundle_skills": REPO_ROOT / "astra/skills",
        "vars": {
            "{{COMAD_SKILLS_ROOT}}": "${CODEX_HOME:-$HOME/.codex}/skills",
            "{{COMAD_SKILLS_TILDE}}": "~/.codex/skills",
            "{{COMAD_BRIDGE_PATH}}": "${CODEX_HOME:-$HOME/.codex}/hooks/comad-astra/memory_bridge.py",
            "{{COMAD_STATE_REL}}": ".comad/astra",
            "{{COMAD_STATE_ROOT}}": "${CODEX_HOME:-~/.codex}/.comad/astra",
            "{{COMAD_PACKAGE_SRC}}": "~/Programmer/01-comad/comad-world/adapters/astra",
        },
    },
    "claude": {
        "bundle_skills": REPO_ROOT / "claude/skills",
        "vars": {
            "{{COMAD_SKILLS_ROOT}}": "${CLAUDE_HOME:-$HOME/.claude}/skills",
            "{{COMAD_SKILLS_TILDE}}": "~/.claude/skills",
            "{{COMAD_BRIDGE_PATH}}": "${CLAUDE_HOME:-$HOME/.claude}/hooks/comad-claude/memory_bridge.py",
            "{{COMAD_STATE_REL}}": ".comad/claude",
            "{{COMAD_STATE_ROOT}}": "${CLAUDE_HOME:-~/.claude}/.comad/claude",
            "{{COMAD_PACKAGE_SRC}}": "~/Programmer/01-comad/comad-world/adapters/claude",
        },
    },
}


def strip_legacy_astra_heading(text):
    return re.sub(r"(?m)^(# [^\n]+?)\s+—\s+Astra\s*$", r"\1", text)


def templatize_from_gemini(text):
    text = strip_legacy_astra_heading(text)
    replacements = [
        ("${GEMINI_HOME:-$HOME/.gemini}/config/plugins/comad-world/skills", "{{COMAD_SKILLS_ROOT}}"),
        ("~/.gemini/config/plugins/comad-world/skills", "{{COMAD_SKILLS_TILDE}}"),
        ("${GEMINI_HOME:-$HOME/.gemini}/hooks/comad-gemini/memory_bridge.py", "{{COMAD_BRIDGE_PATH}}"),
        ("${GEMINI_HOME:-~/.gemini}/.comad/gemini", "{{COMAD_STATE_ROOT}}"),
        (".comad/gemini", "{{COMAD_STATE_REL}}"),
        ("~/Programmer/01-comad/comad-world/adapters/gemini", "{{COMAD_PACKAGE_SRC}}"),
    ]
    for src, token in replacements:
        text = text.replace(src, token)
    return text


def render_text(template_text, client):
    rendered = template_text
    for token, val in TARGETS[client]["vars"].items():
        rendered = rendered.replace(token, val)
    return rendered


def bootstrap_canonical_from_gemini():
    src_root = TARGETS["gemini"]["bundle_skills"]
    if CANONICAL_SKILLS.exists():
        shutil.rmtree(CANONICAL_SKILLS)
    shutil.copytree(src_root, CANONICAL_SKILLS, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for txt_file in CANONICAL_SKILLS.rglob("*"):
        if txt_file.is_file() and txt_file.suffix in (".md", ".py", ".sh"):
            txt_file.write_text(templatize_from_gemini(txt_file.read_text()))


def sync_all(check_only=False):
    if not CANONICAL_SKILLS.is_dir():
        raise RuntimeError("canonical core/skills directory does not exist")
    drift = []
    skill_names = sorted(p.name for p in CANONICAL_SKILLS.iterdir() if (p / "SKILL.md").is_file())
    for client, cfg in TARGETS.items():
        dst_root = cfg["bundle_skills"]
        if not check_only:
            dst_root.mkdir(parents=True, exist_ok=True)
        for name in skill_names:
            src_skill = CANONICAL_SKILLS / name
            dst_skill = dst_root / name
            for item in sorted(src_skill.rglob("*")):
                if "__pycache__" in item.parts or item.suffix == ".pyc" or item.is_dir():
                    continue
                rel = item.relative_to(src_skill)
                target_file = dst_skill / rel
                if item.suffix in (".md", ".py", ".sh"):
                    expected_bytes = render_text(item.read_text(), client).encode()
                else:
                    expected_bytes = item.read_bytes()
                current_bytes = target_file.read_bytes() if target_file.is_file() else None
                if current_bytes != expected_bytes:
                    drift.append(f"{client}:{name}/{rel}")
                    if not check_only:
                        target_file.parent.mkdir(parents=True, exist_ok=True)
                        target_file.write_bytes(expected_bytes)
                        shutil.copymode(item, target_file)
    return {"canonical_skills": len(skill_names), "drift_count": len(drift), "drift": drift[:30]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap-from-gemini", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.bootstrap_from_gemini:
        bootstrap_canonical_from_gemini()
    result = sync_all(check_only=args.check)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if (args.check and result["drift_count"] > 0) else 0


if __name__ == "__main__":
    sys.exit(main())

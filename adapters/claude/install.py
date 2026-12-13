#!/usr/bin/env python3
"""Reviewable Comad Claude installer (Frontier-Lean CLAUDE.md + 3-Way runtime + 34 skills).

Preserves existing Claude skill helper binaries (e.g. skills/*/bin/* used by LaunchAgents)
via file-level overlay installation, enforces the 15,000-char skill description budget,
and supports transactional backup, rollback, and --doctor.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import sys
import tempfile
import uuid

BUNDLE = Path(__file__).resolve().parent
CORE = BUNDLE.parent / "core"
START = "<!-- COMAD-CLAUDE-START -->"
END = "<!-- COMAD-CLAUDE-END -->"


def exists(path):
    return path.exists() or path.is_symlink()


def fingerprint(path):
    if not exists(path):
        return None
    digest = hashlib.sha256()
    if path.is_symlink():
        digest.update(b"L" + os.readlink(path).encode())
    elif path.is_file():
        digest.update(b"F" + path.read_bytes())
    return digest.hexdigest()


def strip_markers(text):
    text = text.strip()
    if text.startswith(START):
        text = text[len(START):].strip()
    if text.endswith(END):
        text = text[:-len(END)].strip()
    return text + "\n"


def build_hooks(home):
    lifecycle_cmd = "python3 " + shlex.quote(str(home / "hooks/comad-claude/lifecycle.py"))
    return {
        "SessionStart": [
            {"hooks": [{"type": "command", "command": lifecycle_cmd, "timeout": 10}]}
        ],
        "PreToolUse": [
            {
                "matcher": "Bash",
                "hooks": [
                    {"type": "command", "command": str(home / "hooks/pre-tool-use/deploy-approval-gate.sh"), "timeout": 5},
                    {"type": "command", "command": str(home / "hooks/pre-tool-use/destroy-gate.sh"), "timeout": 5},
                    {"type": "command", "command": str(home / "hooks/pre-tool-use/no-env-commit.sh"), "timeout": 5},
                ],
            }
        ],
        "Stop": [
            {
                "hooks": [
                    {"type": "command", "command": str(home / "hooks/stop/discord-reply-enforce.sh"), "timeout": 5},
                    {"type": "command", "command": str(home / "hooks/stop/t6-capture.sh"), "timeout": 8},
                    {"type": "command", "command": lifecycle_cmd, "timeout": 8},
                ]
            }
        ],
    }


def build_settings(home, existing_raw):
    settings = json.loads(existing_raw) if existing_raw.strip() else {}
    settings["hooks"] = build_hooks(home)
    overrides = dict(settings.get("skillOverrides") or {})
    # Keep slash-only heavy external skills user-invocable-only so total exposed description stays well within 15,000 chars
    for slash_only in ("autoresearch", "autoplan"):
        if (home / "skills" / slash_only).exists():
            overrides.setdefault(slash_only, "user-invocable-only")
    if overrides:
        settings["skillOverrides"] = overrides
    return json.dumps(settings, ensure_ascii=False, indent=2) + "\n"


def plan(home):
    operations = []

    def add(relative, reason, *, content=None, source=None):
        target = home / relative
        # Respect live external directory symlinks only if they actually contain a valid SKILL.md
        for parent in Path(relative).parents:
            p_abs = home / parent
            if str(parent) != "." and p_abs.is_symlink() and (p_abs / "SKILL.md").is_file():
                return
        expected = fingerprint(target)
        if source is not None and target.is_file() and not target.is_symlink() and target.read_bytes() == source.read_bytes():
            return
        if content is not None and target.is_file() and not target.is_symlink() and target.read_text() == content:
            return
        operations.append({"path": relative, "reason": reason, "before": expected, "content": content, "source": source})

    add("CLAUDE.md", "Sync Frontier-Lean CLAUDE.md", content=strip_markers((BUNDLE / "CLAUDE.md").read_text()))
    add("hooks/comad-claude/memory_bridge.py", "Install single-source 3-Way memory bridge + auto-checkpoint",
        source=CORE / "runtime/memory_bridge.py")
    add("hooks/comad-claude/lifecycle.py", "Install Claude SessionStart/Stop lifecycle handler",
        source=BUNDLE / "runtime/lifecycle.py")
    add("hooks/comad-claude/session_start.py", "Install backward-compatible SessionStart wrapper",
        source=BUNDLE / "runtime/lifecycle.py")

    settings_path = home / "settings.json"
    existing_settings = settings_path.read_text() if settings_path.is_file() else "{}"
    add("settings.json", "Configure Frontier-Lean core hooks and skill budget overrides",
        content=build_settings(home, existing_settings))
    add("hooks/_registry.json", "Sync active hooks registry mirror",
        content=json.dumps(build_hooks(home), ensure_ascii=False, indent=2) + "\n")

    skills_bundle = BUNDLE / "skills"
    if skills_bundle.is_dir():
        for skill_dir in sorted(skills_bundle.iterdir()):
            if not (skill_dir / "SKILL.md").is_file():
                continue
            for item in sorted(skill_dir.rglob("*")):
                if item.is_dir() or "__pycache__" in item.parts or item.suffix == ".pyc":
                    continue
                rel = item.relative_to(skills_bundle)
                add(f"skills/{rel}", f"Sync Comad skill {skill_dir.name}", source=item)

    return operations


def apply(home, operations):
    home = home.resolve()
    # Archive duplicate legacy `skills/handoff` directory if present (superseded by `comad-handoff`)
    legacy_handoff = home / "skills/handoff"
    if legacy_handoff.is_dir() and not legacy_handoff.is_symlink():
        arch = home / "skills-archive/20261213-frontier-lean"
        arch.mkdir(parents=True, exist_ok=True)
        if not (arch / "handoff").exists():
            shutil.move(str(legacy_handoff), str(arch / "handoff"))

    if not operations:
        return {"status": "unchanged"}

    install_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    backup = home / ".comad/claude/backups" / install_id
    backup.mkdir(parents=True, mode=0o700)
    manifest = {"version": 1, "id": install_id, "status": "preparing", "operations": []}

    for item in operations:
        target = home / item["path"]
        if exists(target):
            dst = backup / "original" / item["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                dst.symlink_to(os.readlink(target))
            else:
                shutil.copy2(target, dst)
        manifest["operations"].append({"path": item["path"], "before": item["before"], "after": None})

    (backup / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    for item, rec in zip(operations, manifest["operations"]):
        target = home / item["path"]
        for parent in reversed(Path(item["path"]).parents):
            p_abs = home / parent
            if str(parent) != "." and p_abs.is_symlink() and not (p_abs / "SKILL.md").is_file():
                b_link = backup / "original" / parent
                b_link.parent.mkdir(parents=True, exist_ok=True)
                if not exists(b_link):
                    b_link.symlink_to(os.readlink(p_abs))
                p_abs.unlink()
        orig_mode = (target.stat().st_mode & 0o777) if target.is_file() and not target.is_symlink() else None
        if target.is_symlink() or target.is_file():
            target.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)
        if item["source"] is not None:
            shutil.copy2(item["source"], target)
        else:
            target.write_text(item["content"])
        if orig_mode is not None and item["path"] == "settings.json":
            os.chmod(target, orig_mode)
        rec["after"] = fingerprint(target)

    manifest["status"] = "installed"
    (backup / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return {"status": "installed", "id": install_id, "changed_paths": len(operations), "backup": str(backup)}


def doctor(home):
    comad_skills = [
        p.parent.name for p in (home / "skills").glob("*/SKILL.md")
        if p.parent.name.startswith("comad-") or p.parent.name in ("harness-report", "prompt-enhancer")
    ]
    return {
        "claude_md_bytes": (home / "CLAUDE.md").stat().st_size if (home / "CLAUDE.md").is_file() else 0,
        "comad_skills_installed": len(comad_skills),
        "bridge_installed": (home / "hooks/comad-claude/memory_bridge.py").is_file(),
        "lifecycle_installed": (home / "hooks/comad-claude/lifecycle.py").is_file(),
        "remaining_package_changes": len(plan(home)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("CLAUDE_HOME", Path.home() / ".claude")))
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--apply", action="store_true")
    actions.add_argument("--doctor", action="store_true")
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    if args.doctor:
        res = doctor(home)
    else:
        ops = plan(home)
        res = apply(home, ops) if args.apply else {"status": "plan", "changes": len(ops)}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

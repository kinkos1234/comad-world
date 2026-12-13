#!/usr/bin/env python3
"""Reviewable Comad Gemini installer (Antigravity plugin + GEMINI.md + 3-Way runtime).

Default is a read-only plan. No external packages, network calls, or writes to
Claude (~/.claude) or Codex (~/.codex). Backups live under ~/.gemini/.comad/gemini/backups/.
Rollback refuses post-install edits.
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
import tomllib
import uuid

BUNDLE = Path(__file__).resolve().parent
CORE = BUNDLE.parent / "core"
START = "<!-- COMAD-GEMINI-START -->"
END = "<!-- COMAD-GEMINI-END -->"
PLUGIN_REL = "config/plugins/comad-world"


def exists(path):
    return path.exists() or path.is_symlink()


def fingerprint(path, ignore_generated=False):
    if not exists(path):
        return None
    digest = hashlib.sha256()

    def walk(item, relative):
        digest.update(relative.encode())
        if item.is_symlink():
            digest.update(b"L" + os.readlink(item).encode())
        elif item.is_dir():
            digest.update(b"D")
            for child in sorted(item.iterdir()):
                if ignore_generated and (child.name == "__pycache__" or child.suffix == ".pyc"):
                    continue
                walk(child, relative + "/" + child.name)
        else:
            digest.update(b"F" + item.read_bytes())

    walk(path, ".")
    return digest.hexdigest()


def copy_path(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        destination.symlink_to(os.readlink(source), target_is_directory=source.is_dir())
    elif source.is_dir():
        shutil.copytree(source, destination, symlinks=True)
    else:
        shutil.copy2(source, destination)


def remove_path(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".install-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def strip_markers(text):
    text = text.strip()
    if text.startswith(START):
        text = text[len(START):].strip()
    if text.endswith(END):
        text = text[:-len(END)].strip()
    return text + "\n"


CLI_BOOTSTRAP = """# Comad Gemini (CLI & Global Bootstrap)

- **원칙 단일 진실원**: Antigravity에서는 `comad-world` 플러그인의 `rules/AGENTS.md`가 자동 로드된다. 단독 `gemini` CLI에서 실행 중이면 첫 작업 전 `~/.gemini/config/plugins/comad-world/rules/AGENTS.md`를 읽고 필요 시 `skills/` 하위 온디맨드 스킬을 참조한다.
- **자율성과 보고**: 한국어 결론 우선 보고(`unslop`), 가역 작업 질문 없이 즉시 실행(`never-block-on-the-human`), 완료 전 실제 산출물 실행 검증(`prove-it-works`).
- **3-Way 연속성**: `SessionStart` 주입이 없거나 다른 프로젝트로 전환·"이어서" 요청 시에만 `python3 "${GEMINI_HOME:-$HOME/.gemini}/hooks/comad-gemini/memory_bridge.py" --cwd "<실제 프로젝트 경로>"`로 조회한다 (`~/.claude`·`~/.codex` 원본 수정 금지)."""


def guidance(old):
    block = START + "\n" + CLI_BOOTSTRAP.strip() + "\n" + END
    if START in old or END in old:
        if old.count(START) != 1 or old.count(END) != 1:
            raise ValueError("ambiguous Comad Gemini guidance markers")
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, old, flags=re.S)
    return old.rstrip() + ("\n\n" if old.strip() else "") + block + "\n"


def plugin_hooks(home):
    runtime = home / "hooks/comad-gemini/lifecycle.py"
    guard = home / "hooks/comad-gemini/boundary_guard.py"
    command = "python3 " + shlex.quote(str(runtime))
    guard_cmd = "python3 " + shlex.quote(str(guard))
    value = {
        "comad-gemini-lifecycle": {
            "enabled": True,
            "SessionStart": [{"type": "command", "command": command, "timeout": 10}],
            "PreToolUse": [
                {
                    "matcher": "run_command",
                    "hooks": [{"type": "command", "command": guard_cmd, "timeout": 5}],
                }
            ],
            "Stop": [{"type": "command", "command": command, "timeout": 10}],
        }
    }
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def plugin_mcp(home, codex_home=None):
    launcher = home / "hooks/comad-gemini/brain_mcp.py"
    value = {
        "mcpServers": {
            "comad-brain": {
                "command": "python3",
                "args": [str(launcher)],
            }
        }
    }
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def plan(home, codex_home=None):
    operations = []

    def add(relative, reason, *, content=None, source=None):
        target = home / relative
        expected = fingerprint(target)
        if source is not None and fingerprint(source, ignore_generated=True) == fingerprint(target, ignore_generated=True):
            return
        if content is not None and target.is_file() and not target.is_symlink() and target.read_text() == content:
            return
        operations.append({"path": relative, "reason": reason, "before": expected,
                           "content": content, "source": source})

    gemini_md = home / "GEMINI.md"
    add("GEMINI.md", "Sync Comad Gemini 4 + pstack rules; preserve user instructions",
        content=guidance(gemini_md.read_text() if gemini_md.exists() else ""))
    add("hooks/comad-gemini/lifecycle.py", "Install Antigravity/CLI lifecycle hook handler",
        source=BUNDLE / "runtime/lifecycle.py")
    add("hooks/comad-gemini/memory_bridge.py", "Install single-source 3-Way memory bridge + auto-checkpoint",
        source=CORE / "runtime/memory_bridge.py")
    add("hooks/comad-gemini/model_router.py", "Install dynamic session-start connected model router",
        source=BUNDLE / "runtime/model_router.py")
    add("hooks/comad-gemini/brain_mcp.py", "Install secret-free comad-brain MCP launcher",
        source=BUNDLE / "runtime/brain_mcp.py")
    add("hooks/comad-gemini/boundary_guard.py", "Install single-source Frontier-Lean PreToolUse boundary guard",
        source=CORE / "runtime/boundary_guard.py")

    add(f"{PLUGIN_REL}/plugin.json", "Install Comad World plugin manifest",
        source=BUNDLE / "plugin.json")
    add(f"{PLUGIN_REL}/rules/AGENTS.md", "Install plugin always-on operating rules",
        content=strip_markers((BUNDLE / "AGENTS.md").read_text()))
    add(f"{PLUGIN_REL}/hooks.json", "Register SessionStart, PreToolUse, and Stop lifecycle hooks",
        content=plugin_hooks(home))
    add(f"{PLUGIN_REL}/mcp_config.json", "Configure secret-free comad-brain Neo4j GraphRAG MCP server",
        content=plugin_mcp(home, codex_home))

    for agent in sorted((BUNDLE / "agents").glob("*.md")):
        add(f"{PLUGIN_REL}/agents/{agent.name}", "Install Comad/pstack specialist subagent",
            source=agent)

    for source in sorted((BUNDLE / "skills").iterdir()):
        if (source / "SKILL.md").is_file():
            add(f"{PLUGIN_REL}/skills/{source.name}", "Install Comad/pstack skill",
                source=source)

    return operations


def verify_target(home, relative):
    home = home.resolve()
    relative_path = Path(relative)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError("unsafe install path")
    target = home / relative
    if not target.parent.resolve().is_relative_to(home):
        raise ValueError("target parent leaves Gemini home: " + relative)
    return target


def apply(home, operations):
    home = home.resolve()
    if not operations:
        return {"status": "unchanged"}
    for item in operations:
        target = verify_target(home, item["path"])
        if fingerprint(target) != item["before"]:
            raise ValueError("target changed after planning: " + item["path"])
    install_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    backup = home / ".comad/gemini/backups" / install_id
    if not backup.parent.resolve().is_relative_to(home):
        raise ValueError("backup parent leaves Gemini home")
    backup.mkdir(parents=True, mode=0o700)
    manifest = {"version": 1, "id": install_id, "status": "preparing", "operations": []}
    for item in operations:
        target = home / item["path"]
        if exists(target):
            copy_path(target, backup / "original" / item["path"])
        manifest["operations"].append({"path": item["path"], "before": item["before"], "after": None})
    write_json(backup / "manifest.json", manifest)
    changed = []
    try:
        for item, record in zip(operations, manifest["operations"]):
            target = verify_target(home, item["path"])
            if fingerprint(target) != item["before"]:
                raise ValueError("target changed during install: " + item["path"])
            changed.append(record)
            remove_path(target)
            if item["source"] is not None:
                if item["source"].is_dir() and not item["source"].is_symlink():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copytree(item["source"], target, symlinks=True,
                                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                else:
                    copy_path(item["source"], target)
            elif item["content"] is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(item["content"])
            record["after"] = fingerprint(target)
            record["after_package"] = fingerprint(target, ignore_generated=True)
        manifest["status"] = "installed"
        write_json(backup / "manifest.json", manifest)
    except BaseException:
        for record in reversed(changed):
            target = home / record["path"]
            remove_path(target)
            original = backup / "original" / record["path"]
            if exists(original):
                copy_path(original, target)
        manifest["status"] = "failed_restored"
        write_json(backup / "manifest.json", manifest)
        raise
    return {
        "status": "installed",
        "id": install_id,
        "changed_paths": len(operations),
        "backup": str(backup),
        "plugin_path": str(home / PLUGIN_REL),
    }


def rollback(home, install_id):
    home = home.resolve()
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", install_id):
        raise ValueError("invalid backup id")
    backup = home / ".comad/gemini/backups" / install_id
    if not backup.resolve().is_relative_to(home):
        raise ValueError("backup leaves Gemini home")
    manifest = json.loads((backup / "manifest.json").read_text())
    if manifest["status"] != "installed":
        raise ValueError("backup is not an installed transaction")
    for item in manifest["operations"]:
        target = verify_target(home, item["path"])
        if "after_package" in item:
            matches = fingerprint(target, ignore_generated=True) == item["after_package"]
        else:
            matches = fingerprint(target) == item["after"]
        if not matches:
            raise ValueError("rollback conflict; preserve newer edits: " + item["path"])
        if fingerprint(backup / "original" / item["path"]) != item["before"]:
            raise ValueError("backup integrity failure: " + item["path"])
    for item in reversed(manifest["operations"]):
        target = home / item["path"]
        remove_path(target)
        original = backup / "original" / item["path"]
        if exists(original):
            copy_path(original, target)
    manifest["status"] = "rolled_back"
    write_json(backup / "manifest.json", manifest)
    return {"status": "rolled_back", "id": install_id}


def doctor(home, codex_home=None):
    plugin_root = home / PLUGIN_REL
    hooks_path = plugin_root / "hooks.json"
    hooks = json.loads(hooks_path.read_text()) if hooks_path.is_file() else {}
    observations = {}
    for event in ("SessionStart", "Stop"):
        path = home / ".comad/gemini/observations" / (event + ".json")
        if path.is_file():
            observations[event] = json.loads(path.read_text())
    mcp_path = plugin_root / "mcp_config.json"
    mcp_raw = mcp_path.read_text() if mcp_path.is_file() else ""
    mcp_parsed = json.loads(mcp_raw) if mcp_raw else {}
    secret_free = all(
        "env" not in srv or not any(k.upper().endswith(("PASS", "PASSWORD", "SECRET", "TOKEN", "KEY")) for k in srv["env"])
        for srv in mcp_parsed.get("mcpServers", {}).values()
    )
    return {
        "plugin_installed": (plugin_root / "plugin.json").is_file(),
        "plugin_path": str(plugin_root),
        "installed_skills": len(list((plugin_root / "skills").glob("*/SKILL.md"))),
        "installed_agents": len(list((plugin_root / "agents").glob("*.md"))),
        "rules_size_bytes": (plugin_root / "rules/AGENTS.md").stat().st_size if (plugin_root / "rules/AGENTS.md").is_file() else 0,
        "rules_within_24kb_limit": ((plugin_root / "rules/AGENTS.md").stat().st_size <= 24000) if (plugin_root / "rules/AGENTS.md").is_file() else False,
        "mcp_config_secret_free": secret_free,
        "brain_launcher_installed": (home / "hooks/comad-gemini/brain_mcp.py").is_file(),
        "boundary_guard_installed": (home / "hooks/comad-gemini/boundary_guard.py").is_file(),
        "remaining_package_changes": len(plan(home, codex_home)),
        "hook_groups": list(hooks.keys()),
        "observed_handler_invocations": observations,
        "memory_bridge_installed": (home / "hooks/comad-gemini/memory_bridge.py").is_file(),
        "model_router_installed": (home / "hooks/comad-gemini/model_router.py").is_file(),
        "gemini_md_synced": START in (home / "GEMINI.md").read_text() if (home / "GEMINI.md").is_file() else False,
        "state": str(home / ".comad/gemini"),
        "claude_runtime_writes": False,
        "codex_runtime_writes": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("GEMINI_HOME", Path.home() / ".gemini")))
    parser.add_argument("--codex-home", type=Path, default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")))
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--apply", action="store_true")
    actions.add_argument("--rollback", metavar="ID")
    actions.add_argument("--doctor", action="store_true")
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    if home in (Path.home() / ".claude", Path.home() / ".codex"):
        parser.error("Claude and Codex runtimes are read-only upstreams")
    try:
        if args.rollback:
            result = rollback(home, args.rollback)
        elif args.doctor:
            result = doctor(home, args.codex_home)
        else:
            operations = plan(home, args.codex_home)
            result = apply(home, operations) if args.apply else {
                "status": "plan", "home": str(home), "changes": [
                    {"path": x["path"], "reason": x["reason"]} for x in operations
                ]
            }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as error:
        print("Comad Gemini: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

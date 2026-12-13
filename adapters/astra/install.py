#!/usr/bin/env python3
"""Reviewable Comad Astra installer. Default is a read-only plan.

No external packages, network, daemon startup, hook trust edits or Claude writes.
Backups live outside skill discovery. Rollback refuses post-install edits.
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
START = "<!-- COMAD-ASTRA-START -->"
END = "<!-- COMAD-ASTRA-END -->"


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


def guidance(old):
    block = START + "\n" + (BUNDLE / "AGENTS.md").read_text().strip() + "\n" + END
    if START in old:
        if old.count(START) != 1 or old.count(END) != 1:
            raise ValueError("ambiguous Comad Astra guidance markers")
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, old, flags=re.S)
    # Retire only the recognizable old Comad routing/worker sections.
    worker_start = "<!-- COMAD-WORKER-CONVENTIONS-START -->"
    worker_end = "<!-- COMAD-WORKER-CONVENTIONS-END -->"
    if old.startswith("## Global Custom Subagent Routing") and worker_start in old:
        prefix_end = old.index(worker_start)
        unrelated = re.search(r"(?m)^## (?!Global Custom Subagent Routing).+", old[:prefix_end])
        old = old[unrelated.start() if unrelated else prefix_end:]
    if worker_start in old and worker_end in old:
        old = re.sub(re.escape(worker_start) + r".*?" + re.escape(worker_end), "", old, flags=re.S)
    return old.rstrip() + ("\n\n" if old.strip() else "") + block + "\n"


def new_hooks(old, home):
    value = json.loads(old) if old else {"hooks": {}}
    if not isinstance(value.get("hooks"), dict):
        raise ValueError("hooks.json has no hooks object")
    for event, groups in list(value["hooks"].items()):
        retained = []
        for group in groups:
            group = dict(group)
            group["hooks"] = [h for h in group.get("hooks", []) if not (
                "comad-hook-guard.sh" in h.get("command", "")
                or "/comad-astra/lifecycle.py" in h.get("command", "")
            )]
            if group["hooks"]:
                retained.append(group)
        if retained:
            value["hooks"][event] = retained
        else:
            value["hooks"].pop(event)
    runtime = home / "hooks" / "comad-astra" / "lifecycle.py"
    command = "python3 " + shlex.quote(str(runtime))
    for event in ("SessionStart", "Stop"):
        handler = {"type": "command", "command": command, "timeout": 10,
                   "statusMessage": "Comad Astra " + event}
        if event == "SessionStart":
            handler["additionalContextLimit"] = 1200
        value["hooks"].setdefault(event, []).append({"hooks": [handler]})
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def plan(home):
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
    agents_file = home / "AGENTS.md"
    add("AGENTS.md", "Replace legacy Comad rules; preserve other guidance",
        content=guidance(agents_file.read_text() if agents_file.exists() else ""))
    hooks_file = home / "hooks.json"
    add("hooks.json", "Replace Comad-guard handlers; preserve other hooks",
        content=new_hooks(hooks_file.read_text() if hooks_file.exists() else "", home))
    add("hooks/comad-astra/lifecycle.py", "Install native continuity and memory lifecycle", source=BUNDLE / "runtime/lifecycle.py")
    add("hooks/comad-astra/memory_bridge.py", "Install single-source 3-Way memory bridge + auto-checkpoint", source=CORE / "runtime/memory_bridge.py")
    cfg_file = home / "config.toml"
    if cfg_file.is_file():
        cfg_raw = cfg_file.read_text()
        if re.search(r'(?m)^model\s*=\s*"gpt-6\.2-astra"\s*$', cfg_raw):
            add("config.toml", "Update retired gpt-6.2-astra pin to accessible gpt-6-astra",
                content=set_agent_model(cfg_raw, "gpt-6-astra"))
    # Profiles acquire user preferences and native hook trust state at runtime.
    # Initialize once; never reset an existing profile during package updates.
    if not exists(home / "astra.config.toml"):
        add("astra.config.toml", "Add explicit Astra CLI profile",
            content='# Comad Astra profile: codex -p astra\nmodel = "gpt-6-astra"\nmodel_reasoning_effort = "medium"\n')
    for source in sorted((BUNDLE / "skills").iterdir()):
        if (source / "SKILL.md").is_file():
            add("skills/" + source.name, "Install standalone Astra skill", source=source)
    for item in sorted((home / "skills").glob("*.bak*")):
        if (item / "SKILL.md").is_file():
            add("skills/" + item.name, "Archive duplicate backup outside skill discovery")
    routing = json.loads((BUNDLE / "agent-models.json").read_text())
    for agent in sorted((home / "agents").glob("*.toml")):
        raw = agent.read_text()
        config = tomllib.loads(raw)
        desired_model = routing.get(config.get("name"))
        if desired_model:
            if config.get("model") != desired_model:
                updated = set_agent_model(raw, desired_model)
                add("agents/" + agent.name, "Route task model; preserve role and reasoning", content=updated)
            continue
        if config.get("model") in ("gpt-5.3-codex-spark", "gpt-5.4"):
            # Limit replacement to the real top-level config, not prompt examples.
            lines = raw.splitlines(keepends=True)
            for index, line in enumerate(lines):
                if re.match(r"^model\s*=", line):
                    del lines[index]
                    break
            updated = "".join(lines)
            if "model" in tomllib.loads(updated):
                raise ValueError("could not remove legacy model pin: " + agent.name)
            add("agents/" + agent.name, "Inherit parent model; keep role and reasoning", content=updated)
    for source in sorted((BUNDLE / "agents").glob("*.toml")):
        add("agents/" + source.name, "Install bounded routine agent", source=source)
    return operations


def set_agent_model(raw, model):
    """Change only a simple top-level model key, preserving every other value.

    Verify the parsed result to fail closed for unusual TOML formatting or
    model-looking lines inside multiline prompts.
    """
    before = tomllib.loads(raw)
    if "model" in before:
        updated, count = re.subn(r'^model\s*=.*$', 'model = ' + json.dumps(model), raw, count=1, flags=re.M)
        if not count:
            raise ValueError("unsupported agent model formatting")
    else:
        updated = 'model = ' + json.dumps(model) + '\n' + raw
    if tomllib.loads(updated) != dict(before, model=model):
        raise ValueError("agent model edit changed unrelated configuration")
    return updated


def verify_target(home, relative):
    home = home.resolve()
    relative_path = Path(relative)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError("unsafe install path")
    target = home / relative
    # A leaf symlink is backed up/replaced, never followed for writes.
    if not target.parent.resolve().is_relative_to(home):
        raise ValueError("target parent leaves Codex home: " + relative)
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
    backup = home / ".comad/astra/backups" / install_id
    if not backup.parent.resolve().is_relative_to(home):
        raise ValueError("backup parent leaves Codex home")
    backup.mkdir(parents=True, mode=0o700)
    manifest = {"version": 1, "id": install_id, "status": "preparing", "operations": []}
    # Complete backups before modifying any target.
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
    return {"status": "installed", "id": install_id, "changed_paths": len(operations),
            "backup": str(backup), "hook_trust": "Review /hooks in a new Codex session"}


def rollback(home, install_id):
    home = home.resolve()
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}", install_id):
        raise ValueError("invalid backup id")
    backup = home / ".comad/astra/backups" / install_id
    if not backup.resolve().is_relative_to(home):
        raise ValueError("backup leaves Codex home")
    manifest = json.loads((backup / "manifest.json").read_text())
    if manifest["status"] != "installed":
        raise ValueError("backup is not an installed transaction")
    # Preflight every path before restoring any of them.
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


def doctor(home):
    hooks = json.loads((home / "hooks.json").read_text())
    config_file = home / "config.toml"
    config = tomllib.loads(config_file.read_text()) if config_file.exists() else {}
    observations = {}
    for event in ("SessionStart", "Stop"):
        path = home / ".comad/astra/observations" / (event + ".json")
        if path.is_file():
            observations[event] = json.loads(path.read_text())
    return {
        "default_model": config.get("model"),
        "profile": {key: value for key, value in tomllib.loads((home / "astra.config.toml").read_text()).items()
                    if key in ("model", "model_reasoning_effort")},
        "remaining_package_changes": len(plan(home)),
        "hook_events": list(hooks["hooks"]),
        "hook_trust": "not probed; review /hooks",
        "observed_handler_invocations": observations,
        "memory_bridge_installed": (home / "hooks/comad-astra/memory_bridge.py").is_file(),
        "global_guidance_shadowed": (home / "AGENTS.override.md").is_file() and bool((home / "AGENTS.override.md").read_text().strip()),
        "state": str(home / ".comad/astra"),
        "claude_runtime_writes": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")))
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--apply", action="store_true")
    actions.add_argument("--rollback", metavar="ID")
    actions.add_argument("--doctor", action="store_true")
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    if home == Path.home() / ".claude":
        parser.error("Claude runtime is read-only upstream")
    try:
        if args.rollback:
            result = rollback(home, args.rollback)
        elif args.doctor:
            result = doctor(home)
        else:
            operations = plan(home)
            result = apply(home, operations) if args.apply else {
                "status": "plan", "home": str(home), "changes": [
                    {"path": x["path"], "reason": x["reason"]} for x in operations
                ]
            }
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as error:
        print("Comad Astra: " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Comad Astra lifecycle hooks: local continuity, metadata and conservative memory maintenance.

Uses documented event fields, never transcript parsing or Claude runtime state.
"""
import hashlib
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
import importlib.util


def memory_context(event, home):
    path = Path(__file__).with_name("memory_bridge.py")
    spec = importlib.util.spec_from_file_location("comad_memory_bridge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    context = module.context(event["cwd"], home)[0]
    key = hashlib.sha256(str(Path(event["cwd"]).resolve()).encode()).hexdigest()[:24]
    report = home / ".comad/astra/dream-reports" / (key + ".json")
    if report.is_file() and report.resolve().is_relative_to(home.resolve()):
        try:
            data = json.loads(report.read_text())
            if data.get("review_needed"):
                context += "\nComad Dream: 이전 자동 점검에 의미 검토 후보가 있습니다. comad-dream 스킬로 원문을 검토하세요. 보고서 경로: " + json.dumps(str(report))
        except (OSError, ValueError):
            pass
    return context


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=3
    )
    return result.stdout.strip() if result.returncode == 0 else None


def is_ancestor(repo, previous, head):
    result = subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", previous, head],
                            capture_output=True, timeout=3)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    return None


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def process_event(event, home):
    event_name = event.get("hook_event_name")
    if event_name not in ("SessionStart", "Stop"):
        return {}
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_dir():
        return {}
    root = git(cwd, "rev-parse", "--show-toplevel")
    if not root:
        return {}
    repo = Path(root).resolve()
    # Read-only upstream must never contribute to the Astra learning queue.
    if repo == Path.home() / ".claude":
        return {}
    head = git(repo, "rev-parse", "--verify", "HEAD")
    key = hashlib.sha256(str(repo).encode()).hexdigest()[:24]
    state = home / ".comad" / "astra"
    marker = state / "repositories" / (key + ".json")
    if event_name == "SessionStart":
        if not marker.exists():
            atomic_json(marker, {"repo": str(repo), "head": head})
        return {"hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": "Comad Astra: 프로젝트 지침과 현재 git 상태를 확인하세요. "
            "인수인계 문서는 원본과 대조하고, 완료기준별 실측 결과를 보고하세요. "
            "학습 큐는 Codex 전용이며 자동 승격하지 않습니다."
        }}
    if not head:
        return {}
    # First observation establishes a baseline rather than importing old history.
    if not marker.exists():
        atomic_json(marker, {"repo": str(repo), "head": head})
        return {}
    previous = json.loads(marker.read_text()).get("head")
    if previous == head:
        return {}
    ancestor = is_ancestor(repo, previous, head) if previous else True
    if ancestor is None:
        return {"systemMessage": "Comad Astra: git ancestry check failed; learning cursor preserved for retry."}
    if ancestor is False:
        # Checkout, rewritten history, deleted commits: rebaseline, do not harvest.
        atomic_json(marker, {"repo": str(repo), "head": head})
        return {}
    revision = f"{previous}..{head}" if previous else head
    rows = git(repo, "log", "--format=%H%x09%s", revision)
    if rows is None:
        return {"systemMessage": "Comad Astra: git log failed; learning cursor preserved for retry."}
    captured = 0
    for row in rows.splitlines():
        commit, _, subject = row.partition("\t")
        kind = subject.split(":", 1)[0].split("(", 1)[0].lower()
        if kind not in ("fix", "feat"):
            continue
        record = state / "pending" / f"{key}-{commit}.json"
        if not record.exists():
            if captured >= 50:
                return {"systemMessage": "Comad Astra: captured 50 records; remaining commits will resume at the next Stop."}
            atomic_json(record, {
                "schema_version": 1, "repo": str(repo), "commit": commit,
                "kind": kind, "status": "pending"
            })
            captured += 1
    atomic_json(marker, {"repo": str(repo), "head": head})
    return {}


def capture(event, home):
    if event.get("hook_event_name") not in ("SessionStart", "Stop"):
        return {}
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_dir():
        return {}
    root = git(cwd, "rev-parse", "--show-toplevel")
    if not root or Path(root).resolve() == Path.home() / ".claude":
        return {}
    key = hashlib.sha256(str(Path(root).resolve()).encode()).hexdigest()[:24]
    lock = home / ".comad/astra/locks" / (key + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {}
        return process_event(event, home)


def auto_dream(event, home):
    """Bounded deterministic maintenance only; no model calls or Claude writes."""
    if event.get("hook_event_name") != "Stop":
        return None
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_dir():
        return None
    home = Path(home).expanduser().resolve()
    config = home / ".comad/astra/dream-config.json"
    if config.exists():
        if not config.resolve().is_relative_to(home):
            raise ValueError("dream config leaves home")
        settings = json.loads(config.read_text())
        if not isinstance(settings, dict) or not isinstance(settings.get("enabled", True), bool):
            raise ValueError("dream config must contain a boolean enabled value")
        if not settings.get("enabled", True):
            return None
    engine = home / "skills/comad-dream/scripts/dream.py"
    if not engine.is_file():
        return None
    spec = importlib.util.spec_from_file_location("comad_dream", engine)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    bridge_spec = importlib.util.spec_from_file_location("dream_bridge", Path(__file__).with_name("memory_bridge.py"))
    resolver = importlib.util.module_from_spec(bridge_spec)
    bridge_spec.loader.exec_module(resolver)
    info = resolver.identity(cwd)
    directories = list(dict.fromkeys([
        Path(info["checkout"]) / ".comad/memory",
        Path(info["project"]) / ".comad/memory",
        home / ".comad/astra/memory" / info["repo_key"]]))
    reports = []
    for directory in directories:
        if directory.is_dir():
            reports.append(module.run(directory, home, apply=True))
    if not reports:
        return None
    result = {"cwd": str(Path(cwd).resolve()), "observed_at": datetime.now(timezone.utc).isoformat(),
              "reports": reports, "review_needed": any(r.get("review_needed") for r in reports)}
    key = hashlib.sha256(str(Path(cwd).resolve()).encode()).hexdigest()[:24]
    destination = home / ".comad/astra/dream-reports" / (key + ".json")
    if not destination.resolve().is_relative_to(home):
        raise ValueError("dream report leaves home")
    atomic_json(destination, result)
    # Search performs freshness sync on demand; do not build unrelated caches in Stop.
    return result


def write_auto_checkpoint(event, home):
    if event.get("hook_event_name") != "Stop":
        return None
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_dir():
        return None
    bridge_path = Path(__file__).with_name("memory_bridge.py")
    spec = importlib.util.spec_from_file_location("ckpt_bridge", bridge_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    hint = event.get("lastUserInput") or event.get("prompt")
    return mod.record_checkpoint(cwd, home, client="codex", hint=hint)


def handle(event, home):
    if event.get("hook_event_name") == "SessionStart":
        cwd = event.get("cwd")
        if not isinstance(cwd, str) or not Path(cwd).is_dir():
            return {}
        try:
            result = capture(event, home)
        except (OSError, ValueError, subprocess.SubprocessError):
            result = {"systemMessage": "Comad Astra: learning baseline unavailable; memory discovery continues."}
        # Non-git projects need continuity too. Memory discovery is independent
        # of learning capture; preserve it even when capture cannot write state.
        result["hookSpecificOutput"] = {
            "hookEventName": "SessionStart", "additionalContext": memory_context(event, home)
        }
        return result
    result = capture(event, home)
    try:
        write_auto_checkpoint(event, home)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        pass
    try:
        auto_dream(event, home)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, subprocess.SubprocessError):
        result.setdefault("systemMessage", "Comad Dream: automatic maintenance deferred; run comad-dream for the current project.")
    return result


def main():
    try:
        event = json.loads(sys.stdin.read(1024 * 1024))
        if not isinstance(event, dict):
            raise ValueError("event must be an object")
        home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        result = handle(event, home)
        if event.get("hook_event_name") in ("SessionStart", "Stop"):
            # Only this entrypoint records invocations; importing helpers/tests
            # does not create fake proof of a live hook run.
            try:
                atomic_json(home / ".comad/astra/observations" / (event["hook_event_name"] + ".json"), {
                    "event": event["hook_event_name"],
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                    "cwd": event.get("cwd"),
                    "session_context_present": bool(event.get("session_id")),
                    "source": event.get("source") if event.get("source") in ("startup", "resume", "clear", "compact") else None,
                    "context_returned": bool(result.get("hookSpecificOutput", {}).get("additionalContext")),
                    "note": "Local handler invocation observed; this does not authenticate a desktop dispatch or hook trust."
                })
            except OSError:
                # Observability cannot disable otherwise usable read-only memory.
                result.setdefault("systemMessage", "Comad Astra: invocation log unavailable; memory context is retained.")
    except (OSError, ValueError, subprocess.SubprocessError):
        # No blocking loop, no payload or filesystem secrets in diagnostic output.
        result = {"systemMessage": "Comad Astra: lifecycle metadata capture skipped; run the local doctor."}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

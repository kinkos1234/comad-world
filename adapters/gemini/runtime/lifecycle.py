#!/usr/bin/env python3
"""Comad Gemini lifecycle hooks: 3-Way continuity, git commit metadata, and auto-dream.

Supports both Antigravity protojson camelCase (hookEventName, cwd, workspacePaths,
injectSteps) and CLI snake_case (hook_event_name, hookSpecificOutput).
Never writes to Claude (~/.claude) or Codex (~/.codex) state.
"""
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def event_name(event):
    return event.get("hookEventName") or event.get("hook_event_name")


def resolve_cwd(event):
    cwd = event.get("cwd")
    if isinstance(cwd, str) and Path(cwd).is_dir():
        return cwd
    workspaces = event.get("workspacePaths")
    if isinstance(workspaces, list):
        for candidate in workspaces:
            if isinstance(candidate, str) and Path(candidate).is_dir():
                return candidate
    return None


def memory_context(event_or_cwd, home):
    event = event_or_cwd if isinstance(event_or_cwd, dict) else {}
    cwd = resolve_cwd(event) if isinstance(event_or_cwd, dict) else str(event_or_cwd)
    path = Path(__file__).with_name("memory_bridge.py")
    spec = importlib.util.spec_from_file_location("comad_memory_bridge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    context = module.context(cwd, home)[0]
    router_path = Path(__file__).with_name("model_router.py")
    if router_path.is_file():
        try:
            r_spec = importlib.util.spec_from_file_location("comad_model_router", router_path)
            r_mod = importlib.util.module_from_spec(r_spec)
            r_spec.loader.exec_module(r_mod)
            routing = r_mod.discover_and_cache(home, session_model=event.get("modelName"))
            context += "\n" + r_mod.summary_line(routing)
        except (OSError, ValueError, RuntimeError):
            pass
    key = hashlib.sha256(str(Path(cwd).resolve()).encode()).hexdigest()[:24]
    report = home / ".comad/gemini/dream-reports" / (key + ".json")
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
    name = event_name(event)
    if name not in ("SessionStart", "Stop"):
        return {}
    if name == "Stop" and event.get("continuationActive") is True:
        return {}
    cwd = resolve_cwd(event)
    if not cwd:
        return {}
    root = git(cwd, "rev-parse", "--show-toplevel")
    if not root:
        return {}
    repo = Path(root).resolve()
    if repo in (Path.home() / ".claude", Path.home() / ".codex"):
        return {}
    head = git(repo, "rev-parse", "--verify", "HEAD")
    key = hashlib.sha256(str(repo).encode()).hexdigest()[:24]
    state = home / ".comad" / "gemini"
    marker = state / "repositories" / (key + ".json")
    if name == "SessionStart":
        if not marker.exists():
            atomic_json(marker, {"repo": str(repo), "head": head})
        msg = (
            "Comad Gemini: 프로젝트 지침과 현재 git 상태를 확인하세요. "
            "인수인계 문서는 원본과 대조하고, 완료기준별 실측 결과를 보고하세요. "
            "학습 큐는 Gemini 전용이며 자동 승격하지 않습니다."
        )
        return {
            "injectSteps": [{"systemMessage": {"systemMessage": msg}}],
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg},
        }
    if not head:
        return {}
    if not marker.exists():
        atomic_json(marker, {"repo": str(repo), "head": head})
        return {}
    previous = json.loads(marker.read_text()).get("head")
    if previous == head:
        return {}
    ancestor = is_ancestor(repo, previous, head) if previous else True
    if ancestor is None:
        return {"systemMessage": "Comad Gemini: git ancestry check failed; learning cursor preserved for retry."}
    if ancestor is False:
        atomic_json(marker, {"repo": str(repo), "head": head})
        return {}
    revision = f"{previous}..{head}" if previous else head
    rows = git(repo, "log", "--format=%H%x09%s", revision)
    if rows is None:
        return {"systemMessage": "Comad Gemini: git log failed; learning cursor preserved for retry."}
    captured = 0
    for row in rows.splitlines():
        commit, _, subject = row.partition("\t")
        kind = subject.split(":", 1)[0].split("(", 1)[0].lower()
        if kind not in ("fix", "feat"):
            continue
        record = state / "pending" / f"{key}-{commit}.json"
        if not record.exists():
            if captured >= 50:
                return {"systemMessage": "Comad Gemini: captured 50 records; remaining commits will resume at the next Stop."}
            atomic_json(record, {
                "schema_version": 1, "repo": str(repo), "commit": commit,
                "kind": kind, "status": "pending"
            })
            captured += 1
    atomic_json(marker, {"repo": str(repo), "head": head})
    return {}


def capture(event, home):
    if event_name(event) not in ("SessionStart", "Stop"):
        return {}
    cwd = resolve_cwd(event)
    if not cwd:
        return {}
    root = git(cwd, "rev-parse", "--show-toplevel")
    if not root or Path(root).resolve() in (Path.home() / ".claude", Path.home() / ".codex"):
        return {}
    key = hashlib.sha256(str(Path(root).resolve()).encode()).hexdigest()[:24]
    lock = home / ".comad/gemini/locks" / (key + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {}
        return process_event(event, home)


def auto_dream(event, home):
    """Bounded deterministic maintenance only; no model calls or Claude/Codex writes."""
    if event_name(event) != "Stop":
        return None
    cwd = resolve_cwd(event)
    if not cwd:
        return None
    home = Path(home).expanduser().resolve()
    config = home / ".comad/gemini/dream-config.json"
    if config.exists():
        if not config.resolve().is_relative_to(home):
            raise ValueError("dream config leaves home")
        settings = json.loads(config.read_text())
        if not isinstance(settings, dict) or not isinstance(settings.get("enabled", True), bool):
            raise ValueError("dream config must contain a boolean enabled value")
        if not settings.get("enabled", True):
            return None
    engine = home / "config/plugins/comad-world/skills/comad-dream/scripts/dream.py"
    if not engine.is_file():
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
        home / ".comad/gemini/memory" / info["repo_key"]]))
    reports = []
    for directory in directories:
        if directory.is_dir():
            reports.append(module.run(directory, home, apply=True))
    if not reports:
        return None
    result = {"cwd": str(Path(cwd).resolve()), "observed_at": datetime.now(timezone.utc).isoformat(),
              "reports": reports, "review_needed": any(r.get("review_needed") for r in reports)}
    key = hashlib.sha256(str(Path(cwd).resolve()).encode()).hexdigest()[:24]
    destination = home / ".comad/gemini/dream-reports" / (key + ".json")
    if not destination.resolve().is_relative_to(home):
        raise ValueError("dream report leaves home")
    atomic_json(destination, result)
    return result


def is_antigravity_event(event):
    return isinstance(event, dict) and "hookEventName" in event and "hook_event_name" not in event


def format_session_start(text, antigravity=False):
    if antigravity:
        return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}
    return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}


def write_auto_checkpoint(event, home):
    if event_name(event) != "Stop" or event.get("continuationActive") is True:
        return None
    cwd = resolve_cwd(event)
    if not cwd:
        return None
    bridge_path = Path(__file__).with_name("memory_bridge.py")
    spec = importlib.util.spec_from_file_location("ckpt_bridge", bridge_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    hint = event.get("lastUserInput") or event.get("prompt")
    return mod.record_checkpoint(cwd, home, client="gemini", hint=hint)


def handle(event, home):
    name = event_name(event)
    antigravity = is_antigravity_event(event)
    if name == "SessionStart":
        cwd = resolve_cwd(event)
        if not cwd:
            return {}
        notes = []
        try:
            cap = capture(event, home)
            if isinstance(cap.get("systemMessage"), str):
                notes.append(cap["systemMessage"])
            elif isinstance(cap.get("hookSpecificOutput"), dict):
                extra = cap["hookSpecificOutput"].get("additionalContext")
                if isinstance(extra, str) and extra:
                    notes.append(extra)
        except (OSError, ValueError, subprocess.SubprocessError):
            notes.append("Comad Gemini: learning baseline unavailable; memory discovery continues.")
        notes.append(memory_context(event, home))
        combined = "\n".join(part for part in notes if part)
        return format_session_start(combined, antigravity=antigravity)
    result = capture(event, home)
    try:
        write_auto_checkpoint(event, home)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        pass
    try:
        auto_dream(event, home)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, subprocess.SubprocessError):
        if not antigravity:
            result.setdefault("systemMessage", "Comad Dream: automatic maintenance deferred; run comad-dream for the current project.")
    if antigravity:
        return {}
    return result


def main():
    raw = ""
    antigravity = False
    try:
        raw = sys.stdin.read(1024 * 1024)
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError("event must be an object")
        antigravity = is_antigravity_event(event)
        home = Path(os.environ.get("GEMINI_HOME", Path.home() / ".gemini"))
        result = handle(event, home)
        name = event_name(event)
        if name in ("SessionStart", "Stop"):
            try:
                atomic_json(home / ".comad/gemini/observations" / (name + ".json"), {
                    "event": name,
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                    "cwd": resolve_cwd(event),
                    "session_context_present": bool(event.get("conversationId") or event.get("session_id")),
                    "source": event.get("source") if event.get("source") in ("startup", "resume", "clear", "compact") else None,
                    "context_returned": bool(
                        result.get("injectSteps") or result.get("hookSpecificOutput", {}).get("additionalContext")
                    ),
                    "note": "Local handler invocation observed."
                })
            except OSError:
                if not antigravity:
                    result.setdefault("systemMessage", "Comad Gemini: invocation log unavailable; memory context is retained.")
    except (OSError, ValueError, subprocess.SubprocessError):
        result = {} if antigravity else {"systemMessage": "Comad Gemini: lifecycle metadata capture skipped; run the local doctor."}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

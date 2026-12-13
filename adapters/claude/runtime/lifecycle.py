#!/usr/bin/env python3
"""Comad Claude lifecycle hook: SessionStart 3-Way memory bridge + Stop auto-checkpoint."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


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


def load_bridge():
    bridge_path = Path(__file__).with_name("memory_bridge.py")
    spec = importlib.util.spec_from_file_location("comad_claude_bridge", bridge_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def handle(event, home, codex=None, gemini=None):
    if not isinstance(event, dict):
        return {}
    ev_name = event.get("hook_event_name") or event.get("hookEventName") or "SessionStart"
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_dir():
        return {}
    bridge = load_bridge()
    if ev_name == "Stop":
        try:
            hint = event.get("lastUserInput") or event.get("prompt")
            bridge.record_checkpoint(cwd, home, client="claude", hint=hint)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            pass
        return {}

    ctx = bridge.context(cwd, home, codex, gemini, client="claude")[0]
    decisions_script = Path(home) / "hooks/lib/decisions.py"
    if decisions_script.is_file():
        try:
            count_out = subprocess.run(
                [sys.executable, str(decisions_script), "count"],
                capture_output=True, text=True, timeout=2
            )
            if count_out.returncode == 0 and int((count_out.stdout or "0").strip() or "0") > 0:
                n = int(count_out.stdout.strip())
                ctx += f"\nComad decisions queue: 미해결 결정 {n}건 (`python3 ~/.claude/hooks/lib/decisions.py list`)."
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    return {
        "hookSpecificOutput": {
            "hookEventName": "SessionStart",
            "additionalContext": ctx,
        }
    }


def main():
    try:
        raw = sys.stdin.read(1024 * 1024)
        event = json.loads(raw) if raw.strip() else {}
        if not isinstance(event, dict):
            raise ValueError("event must be an object")
        ev_name = event.get("hook_event_name") or event.get("hookEventName") or "SessionStart"
        home = Path(os.environ.get("CLAUDE_HOME", Path.home() / ".claude")).expanduser()
        codex = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
        gemini = Path(os.environ.get("GEMINI_HOME", Path.home() / ".gemini")).expanduser()
        result = handle(event, home, codex, gemini)
        if ev_name in ("SessionStart", "Stop"):
            try:
                atomic_json(home / ".comad/claude/observations" / f"{ev_name}.json", {
                    "event": ev_name,
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                    "cwd": event.get("cwd"),
                    "session_context_present": bool(event.get("session_id")),
                    "source": event.get("source") if event.get("source") in ("startup", "resume", "clear", "compact") else None,
                    "context_returned": bool(result.get("hookSpecificOutput", {}).get("additionalContext")),
                    "note": f"Local Claude {ev_name} handler invocation observed.",
                })
            except OSError:
                pass
    except (OSError, ValueError):
        result = {}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

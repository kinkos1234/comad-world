#!/usr/bin/env python3
"""Secret-free local launcher for the comad-brain Neo4j MCP server.

Resolves the local Bun executable, mcp-server directory, and allowlisted Neo4j
connection variables at runtime in memory so generated mcp_config.json files
never duplicate plaintext credentials or hardcode machine-specific user paths.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tomllib

ALLOWED_ENV_KEYS = ("NEO4J_URI", "NEO4J_USER", "NEO4J_PASS")


def resolve_config(gemini_home=None, codex_home=None, environ=None):
    env_in = dict(os.environ if environ is None else environ)
    home = Path(gemini_home or env_in.get("GEMINI_HOME") or (Path.home() / ".gemini")).expanduser()
    codex = Path(codex_home or env_in.get("CODEX_HOME") or (Path.home() / ".codex")).expanduser()

    command = env_in.get("COMAD_BUN_BIN") or shutil.which("bun")
    if not command:
        candidate = Path.home() / ".bun/bin/bun"
        command = str(candidate) if candidate.is_file() else "bun"

    default_dir = Path.home() / "Programmer/01-comad/comad-world/brain/packages/mcp-server"
    if env_in.get("COMAD_WORLD_ROOT"):
        default_dir = Path(env_in["COMAD_WORLD_ROOT"]).expanduser() / "brain/packages/mcp-server"
    server_dir = Path(env_in.get("COMAD_BRAIN_MCP_DIR") or default_dir).expanduser()
    args = ["run", "--cwd", str(server_dir), "start"]

    neo4j_env = {
        "NEO4J_URI": "bolt://localhost:7688",
        "NEO4J_USER": "neo4j",
    }

    # 1. Read optional Codex comad-brain stanza in memory (strictly allowlisted keys only)
    codex_cfg = codex / "config.toml"
    if codex_cfg.is_file():
        try:
            parsed = tomllib.loads(codex_cfg.read_text())
            cb = parsed.get("mcp_servers", {}).get("comad-brain", {})
            if isinstance(cb.get("command"), str) and not env_in.get("COMAD_BUN_BIN"):
                if Path(cb["command"]).is_file() or shutil.which(cb["command"]):
                    command = cb["command"]
            if isinstance(cb.get("args"), list) and not env_in.get("COMAD_BRAIN_MCP_DIR"):
                args = [str(x) for x in cb["args"]]
            raw_env = cb.get("env")
            if isinstance(raw_env, dict):
                for key in ALLOWED_ENV_KEYS:
                    if isinstance(raw_env.get(key), str) and raw_env[key]:
                        neo4j_env[key] = raw_env[key]
        except (OSError, ValueError):
            pass

    # 2. Read optional Gemini-local override file (~/.gemini/.comad/gemini/brain-mcp.json)
    local_cfg = home / ".comad/gemini/brain-mcp.json"
    if local_cfg.is_file():
        try:
            parsed = json.loads(local_cfg.read_text())
            if isinstance(parsed.get("command"), str):
                command = parsed["command"]
            if isinstance(parsed.get("args"), list):
                args = [str(x) for x in parsed["args"]]
            raw_env = parsed.get("env")
            if isinstance(raw_env, dict):
                for key in ALLOWED_ENV_KEYS:
                    if isinstance(raw_env.get(key), str) and raw_env[key]:
                        neo4j_env[key] = raw_env[key]
        except (OSError, ValueError):
            pass

    # 3. Explicit process environment variables take highest precedence
    for key in ALLOWED_ENV_KEYS:
        if env_in.get(key):
            neo4j_env[key] = env_in[key]

    return {"command": command, "args": args, "env": neo4j_env}


def check_status(gemini_home=None, codex_home=None):
    resolved = resolve_config(gemini_home, codex_home)
    cmd = resolved["command"]
    cmd_ok = Path(cmd).is_file() or bool(shutil.which(cmd))
    cwd_arg = None
    args = resolved["args"]
    if "--cwd" in args:
        idx = args.index("--cwd")
        if idx + 1 < len(args):
            cwd_arg = args[idx + 1]
    return {
        "command": cmd,
        "command_available": cmd_ok,
        "server_cwd": cwd_arg,
        "server_cwd_exists": Path(cwd_arg).is_dir() if cwd_arg else None,
        "env_keys_resolved": sorted(resolved["env"].keys()),
        "auth_configured": bool(resolved["env"].get("NEO4J_PASS")),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Print non-secret resolution status as JSON")
    parsed = parser.parse_args()
    if parsed.check:
        print(json.dumps(check_status(), ensure_ascii=False, indent=2))
        return 0
    resolved = resolve_config()
    child_env = dict(os.environ)
    child_env.update(resolved["env"])
    os.execvpe(resolved["command"], [resolved["command"], *resolved["args"]], child_env)


if __name__ == "__main__":
    raise SystemExit(main())

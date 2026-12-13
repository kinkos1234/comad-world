#!/usr/bin/env python3
"""Unified Frontier-Lean cross-client adapter entrypoint for Comad World.

Self-contained inside comad-world/adapters/ (override via COMAD_HARNESS_ROOT).
Orchestrates single-source skill rendering, transactional installation, and
health verification across Claude Code, Codex (Astra), and Google Antigravity.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ADAPTERS_DIR = Path(__file__).resolve().parent
HARNESS_ROOT = Path(os.environ.get("COMAD_HARNESS_ROOT", ADAPTERS_DIR)).expanduser()

INSTALLERS = {
    "claude": HARNESS_ROOT / "claude/install.py",
    "codex": HARNESS_ROOT / "astra/install.py",
    "gemini": HARNESS_ROOT / "gemini/install.py",
}


def run_json(cmd):
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("all", "claude", "codex", "gemini"), default="all")
    parser.add_argument("--outcomes", action="store_true", help="Include 30-day git fix_ratio metrics in --doctor")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Sync canonical skills and apply transactional install")
    mode.add_argument("--doctor", action="store_true", help="Run unified 3-client doctor")
    args = parser.parse_args()

    if not HARNESS_ROOT.is_dir():
        print(json.dumps({"error": f"Harness source not found: {HARNESS_ROOT}"}), file=sys.stderr)
        return 1

    if args.doctor:
        cmd = [sys.executable, str(HARNESS_ROOT / "doctor.py")]
        if args.outcomes:
            cmd.append("--outcomes")
        return subprocess.call(cmd)

    sync_cmd = [sys.executable, str(HARNESS_ROOT / "core/sync_skills.py")]
    if not args.apply:
        sync_cmd.append("--check")
    sync_report = run_json(sync_cmd)

    targets = ("gemini", "codex", "claude") if args.client == "all" else (args.client,)
    results = {}
    for name in targets:
        inst_cmd = [sys.executable, str(INSTALLERS[name])]
        if args.apply:
            inst_cmd.append("--apply")
        results[name] = run_json(inst_cmd)

    print(json.dumps({"skill_sync": sync_report, "clients": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

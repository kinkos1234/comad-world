#!/usr/bin/env python3
"""Unified Frontier-Lean Doctor for Claude Code, Codex Astra, and Google Antigravity.

Audits:
- Always-on rule token budgets (<= 3.6 KB across all 3 clients)
- Single-source SHA-256 parity for 3-Way memory_bridge.py + boundary_guard.py + 34 skills
- Claude 15,000-char skill description budget compliance
- Secret-free MCP configs and absence of legacy regex Stop blockers
- Codex /hooks trust state registration and observed live hook invocations
- macOS LaunchAgent health and optional 30-day git outcome metrics (--outcomes)
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import re
import subprocess
import sys
import tomllib

HARNESS_ROOT = Path(__file__).resolve().parent
CORE_BRIDGE = HARNESS_ROOT / "core/runtime/memory_bridge.py"
CORE_GUARD = HARNESS_ROOT / "core/runtime/boundary_guard.py"
SYNC_SKILLS = HARNESS_ROOT / "core/sync_skills.py"

BUDGET_BYTES = 3600
CLAUDE_DESC_BUDGET = 15000
LEGACY_STOP_GATES = frozenset({
    "claim-done-gate", "numbered-requirements-echo", "harsh-critic-gate",
    "numeric-claim-gate", "test-data-ledger-warn", "ui-render-before-stop",
    "worker-recovery-gate", "adversarial-review-gate",
})


def sha256_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def read_observations(base_dir):
    obs = {}
    if base_dir.is_dir():
        for p in sorted(base_dir.glob("*.json")):
            try:
                obs[p.stem] = json.loads(p.read_text())
            except (OSError, ValueError):
                pass
    return obs


def extract_managed_astra_bytes(agents_md):
    if not agents_md.is_file():
        return 0
    txt = agents_md.read_text()
    m = re.search(r"<!-- COMAD-ASTRA-START -->\n?(.*?)\n?<!-- COMAD-ASTRA-END -->", txt, flags=re.S)
    return len((m.group(1) if m else txt).encode())


def count_comad_skills(skills_root):
    if not skills_root.is_dir():
        return 0
    return sum(
        1 for p in skills_root.glob("*/SKILL.md")
        if p.parent.name.startswith("comad-") or p.parent.name in ("harness-report", "prompt-enhancer")
    )


def check_claude_desc_budget(claude_home):
    script = claude_home / "skills/_meta/check-skill-desc-budget.sh"
    if not script.is_file():
        return {"checked": False, "within_budget": True, "chars": None}
    env = {
        **os.environ,
        "SKILLS_DIR": str(claude_home / "skills"),
        "SETTINGS_JSON": str(claude_home / "settings.json"),
        "BUDGET": str(CLAUDE_DESC_BUDGET),
    }
    res = subprocess.run(["bash", str(script)], capture_output=True, text=True, env=env)
    m = re.search(r"TOTAL description chars:\s*(\d+)", res.stdout)
    chars = int(m.group(1)) if m else None
    return {
        "checked": True,
        "within_budget": res.returncode == 0 and (chars is None or chars <= CLAUDE_DESC_BUDGET),
        "chars": chars,
        "limit": CLAUDE_DESC_BUDGET,
    }


def check_claude(claude_home, core_bridge_sha):
    claude_md = claude_home / "CLAUDE.md"
    always_on_rules = sorted((claude_home / "rules").glob("*.md")) if (claude_home / "rules").is_dir() else []
    always_on_bytes = (claude_md.stat().st_size if claude_md.is_file() else 0) + sum(p.stat().st_size for p in always_on_rules)
    settings_path = claude_home / "settings.json"
    hooks = json.loads(settings_path.read_text()).get("hooks", {}) if settings_path.is_file() else {}
    hook_cmds = [
        h.get("command", "")
        for groups in hooks.values()
        for g in groups
        for h in g.get("hooks", [])
    ]
    legacy_blockers = [c for c in hook_cmds if any(g in c for g in LEGACY_STOP_GATES)]
    bridge_path = claude_home / "hooks/comad-claude/memory_bridge.py"
    desc_budget = check_claude_desc_budget(claude_home)
    return {
        "always_on_bytes": always_on_bytes,
        "within_budget": 0 < always_on_bytes <= BUDGET_BYTES,
        "extra_always_on_rule_files": len(always_on_rules),
        "comad_skills_installed": count_comad_skills(claude_home / "skills"),
        "skill_description_budget": desc_budget,
        "active_hook_commands": len(hook_cmds),
        "legacy_regex_stop_gates": len(legacy_blockers),
        "bridge_3way_installed": bridge_path.is_file(),
        "bridge_matches_single_source": sha256_file(bridge_path) == core_bridge_sha,
        "lifecycle_installed": (claude_home / "hooks/comad-claude/lifecycle.py").is_file(),
        "core_pre_tool_guards": all(
            any(name in c for c in hook_cmds)
            for name in ("destroy-gate", "no-env-commit", "deploy-approval-gate")
        ),
        "observations": read_observations(claude_home / ".comad/claude/observations"),
    }


def check_codex(codex_home, core_bridge_sha):
    agents_md = codex_home / "AGENTS.md"
    managed_bytes = extract_managed_astra_bytes(agents_md)
    bridge = codex_home / "hooks/comad-astra/memory_bridge.py"
    hooks_path = codex_home / "hooks.json"
    hooks = json.loads(hooks_path.read_text()).get("hooks", {}) if hooks_path.is_file() else {}

    trust_entries = 0
    cfg_path = codex_home / "config.toml"
    if cfg_path.is_file():
        try:
            cfg = tomllib.loads(cfg_path.read_text())
            state = (cfg.get("hooks") or {}).get("state") or {}
            trust_entries = sum(1 for k, v in state.items() if "hooks.json" in k and isinstance(v, dict) and v.get("trusted_hash"))
        except (OSError, ValueError):
            pass

    return {
        "managed_always_on_bytes": managed_bytes,
        "total_agents_md_bytes": agents_md.stat().st_size if agents_md.is_file() else 0,
        "within_budget": 0 < managed_bytes <= BUDGET_BYTES,
        "comad_skills_installed": count_comad_skills(codex_home / "skills"),
        "bridge_3way_installed": bridge.is_file(),
        "bridge_matches_single_source": sha256_file(bridge) == core_bridge_sha,
        "lifecycle_installed": (codex_home / "hooks/comad-astra/lifecycle.py").is_file(),
        "hook_events": sorted(hooks.keys()),
        "trusted_hook_entries_in_config": trust_entries,
        "observations": read_observations(codex_home / ".comad/astra/observations"),
    }


def check_gemini(gemini_home, core_bridge_sha, core_guard_sha):
    plugin = gemini_home / "config/plugins/comad-world"
    rules_md = plugin / "rules/AGENTS.md"
    rules_bytes = rules_md.stat().st_size if rules_md.is_file() else 0
    mcp_path = plugin / "mcp_config.json"
    mcp = json.loads(mcp_path.read_text()) if mcp_path.is_file() else {}
    secret_free = all(
        "env" not in srv or not any(k.upper().endswith(("PASS", "PASSWORD", "SECRET", "TOKEN", "KEY")) for k in srv["env"])
        for srv in mcp.get("mcpServers", {}).values()
    )
    hooks_path = plugin / "hooks.json"
    hooks = json.loads(hooks_path.read_text()).get("comad-gemini-lifecycle", {}) if hooks_path.is_file() else {}
    bridge_path = gemini_home / "hooks/comad-gemini/memory_bridge.py"
    guard_path = gemini_home / "hooks/comad-gemini/boundary_guard.py"
    return {
        "plugin_installed": (plugin / "plugin.json").is_file(),
        "always_on_bytes": rules_bytes,
        "within_budget": 0 < rules_bytes <= BUDGET_BYTES,
        "comad_skills_installed": count_comad_skills(plugin / "skills"),
        "agents_installed": len(list((plugin / "agents").glob("*.md"))),
        "bridge_3way_installed": bridge_path.is_file(),
        "bridge_matches_single_source": sha256_file(bridge_path) == core_bridge_sha,
        "boundary_guard_installed": guard_path.is_file(),
        "guard_matches_single_source": sha256_file(guard_path) == core_guard_sha,
        "brain_launcher_installed": (gemini_home / "hooks/comad-gemini/brain_mcp.py").is_file(),
        "mcp_config_secret_free": secret_free,
        "hook_events": sorted(k for k in hooks.keys() if k != "enabled"),
        "observations": read_observations(gemini_home / ".comad/gemini/observations"),
    }


def check_single_source_skills():
    if not SYNC_SKILLS.is_file():
        return {"canonical_skills": 0, "drift_count": -1}
    spec = importlib.util.spec_from_file_location("sync_skills", SYNC_SKILLS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.sync_all(check_only=True)


def check_launch_agents(la_dir=None):
    la_dir = Path(la_dir or (Path.home() / "Library/LaunchAgents")).expanduser()
    out = subprocess.run(["launchctl", "list"], capture_output=True, text=True)
    status_map = {}
    for line in out.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[2].startswith("com.comad."):
            status_map[parts[2]] = {"pid": parts[0], "last_exit": int(parts[1]) if parts[1].lstrip("-").isdigit() else parts[1]}
    active_plists = sorted(p.name for p in la_dir.glob("com.comad.*.plist"))
    archived_dir = la_dir / "Disabled-20261213"
    archived_count = len(list(archived_dir.glob("com.comad.*"))) if archived_dir.is_dir() else 0
    failing = {}
    for label, st in sorted(status_map.items()):
        if isinstance(st["last_exit"], int) and st["last_exit"] != 0:
            note = ""
            if label == "com.comad.prod-backup":
                plist_path = la_dir / f"{label}.plist"
                if plist_path.is_file():
                    data = plistlib.loads(plist_path.read_bytes())
                    log_path = Path(data.get("StandardErrorPath") or "")
                    if log_path.is_file():
                        tail = "\n".join(log_path.read_text(errors="ignore").splitlines()[-6:])
                        if "proxyconnect" in tail or "127.0.0.1:" in tail:
                            note = "flyctl ssh tunnel blocked by unreachable local proxy (check system/fly proxy at 07:05 KST)"
            failing[label] = {**st, "diagnosis": note}
    return {
        "active_plist_files": len(active_plists),
        "loaded_in_launchd": len(status_map),
        "archived_retired_count": archived_count,
        "failing_agents": failing,
    }


def collect_outcome_metrics(workspace_root=None, days=30):
    root = Path(workspace_root or (Path.home() / "Programmer")).expanduser()
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    repos_scanned, feat_ct, fix_ct, other_ct, with_tests = 0, 0, 0, 0, 0
    git_dirs = sorted(root.glob("*/*/.git")) + sorted(root.glob("*/.git"))
    for gd in git_dirs:
        repo = gd.parent
        res = subprocess.run(
            ["git", "-C", str(repo), "log", f"--since={since}", "--format=%H%x09%s"],
            capture_output=True, text=True, timeout=3
        )
        if res.returncode != 0 or not res.stdout.strip():
            continue
        repos_scanned += 1
        for line in res.stdout.strip().splitlines():
            sha, _, subj = line.partition("\t")
            prefix = subj.split(":", 1)[0].split("(", 1)[0].strip().lower()
            if prefix == "feat":
                feat_ct += 1
            elif prefix == "fix":
                fix_ct += 1
            else:
                other_ct += 1
            if prefix in ("feat", "fix"):
                files_out = subprocess.run(
                    ["git", "-C", str(repo), "show", "--pretty=", "--name-only", sha],
                    capture_output=True, text=True, timeout=2
                ).stdout
                if any("test" in f.lower() or "spec" in f.lower() for f in files_out.splitlines()):
                    with_tests += 1
    denom = feat_ct + fix_ct
    return {
        "window_days": days,
        "active_repos_with_commits": repos_scanned,
        "feat_commits": feat_ct,
        "fix_commits": fix_ct,
        "other_commits": other_ct,
        "fix_ratio": round(fix_ct / denom, 3) if denom else None,
        "test_accompaniment_ratio": round(with_tests / denom, 3) if denom else None,
    }


def run_doctor(claude_home=None, codex_home=None, gemini_home=None, include_outcomes=False):
    claude_home = Path(claude_home or os.environ.get("CLAUDE_HOME", Path.home() / ".claude")).expanduser()
    codex_home = Path(codex_home or os.environ.get("CODEX_HOME", Path.home() / ".codex")).expanduser()
    gemini_home = Path(gemini_home or os.environ.get("GEMINI_HOME", Path.home() / ".gemini")).expanduser()

    core_bridge_sha = sha256_file(CORE_BRIDGE)
    core_guard_sha = sha256_file(CORE_GUARD)
    skill_sync = check_single_source_skills()

    claude = check_claude(claude_home, core_bridge_sha)
    codex = check_codex(codex_home, core_bridge_sha)
    gemini = check_gemini(gemini_home, core_bridge_sha, core_guard_sha)
    launchd = check_launch_agents()

    core_healthy = all([
        skill_sync["canonical_skills"] == 34,
        skill_sync["drift_count"] == 0,
        claude["within_budget"],
        claude["comad_skills_installed"] == 34,
        claude["skill_description_budget"]["within_budget"],
        claude["legacy_regex_stop_gates"] == 0,
        claude["bridge_matches_single_source"],
        claude["core_pre_tool_guards"],
        codex["within_budget"],
        codex["comad_skills_installed"] == 34,
        codex["bridge_matches_single_source"],
        gemini["within_budget"],
        gemini["comad_skills_installed"] == 34,
        gemini["bridge_matches_single_source"],
        gemini["guard_matches_single_source"],
        gemini["mcp_config_secret_free"],
    ])
    report = {
        "core_harness_healthy": core_healthy,
        "budget_limit_bytes": BUDGET_BYTES,
        "single_source": {
            "core_bridge_sha256": core_bridge_sha[:16] if core_bridge_sha else None,
            "core_guard_sha256": core_guard_sha[:16] if core_guard_sha else None,
            "canonical_skills": skill_sync["canonical_skills"],
            "skill_bundle_drift_count": skill_sync["drift_count"],
        },
        "clients": {
            "claude": claude,
            "codex": codex,
            "gemini": gemini,
        },
        "launch_agents": launchd,
    }
    if include_outcomes:
        report["outcome_metrics_30d"] = collect_outcome_metrics()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude-home", type=Path)
    parser.add_argument("--codex-home", type=Path)
    parser.add_argument("--gemini-home", type=Path)
    parser.add_argument("--outcomes", action="store_true", help="Include 30-day git fix_ratio and test accompaniment metrics")
    args = parser.parse_args()
    report = run_doctor(args.claude_home, args.codex_home, args.gemini_home, include_outcomes=args.outcomes)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["core_harness_healthy"] else 1


if __name__ == "__main__":
    sys.exit(main())

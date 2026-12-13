#!/usr/bin/env python3
"""Read-only upstream drift inventory and Comad Gemini package reference validator."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def inventory(upstream):
    files = [upstream / "CLAUDE.md", upstream / "hooks/_registry.json",
             upstream / "rules/guard-scope-discipline.md",
             upstream / "rules/untrusted-content-egress.md"]
    for relative in (
        "skills/comad-taste/references/design-dna.md",
        "skills/comad-taste/references/anti-slop.md",
        "skills/comad-taste/references/taste-rubric.md",
        "skills/comad-taste/references/design-md-bridge.md",
        "hooks/stop/t6-capture.sh",
        "hooks/user-prompt-submit/still-broken-mode.sh",
        "hooks/pre-tool-use/still-broken-edit-gate.sh",
    ):
        files.append(upstream / relative)
    files.extend(sorted((upstream / "skills").glob("*/SKILL.md")))
    files.extend(sorted((upstream / "agents").glob("*.md")))
    return {str(p.relative_to(upstream)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files if p.is_file()}


def compare(previous, current):
    return {"added": sorted(current.keys() - previous.keys()),
            "removed": sorted(previous.keys() - current.keys()),
            "changed": sorted(p for p in current.keys() & previous.keys() if current[p] != previous[p])}


def prose_links(text):
    lines, fence = [], None
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\n"))
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= fence[1] and not marker[2].strip():
                fence = None
            continue
        if marker:
            fence = (marker[1][0], len(marker[1]))
            continue
        lines.append(line)
    prose = "".join(lines)
    prose = re.sub(r"(`+).*?\1", "", prose, flags=re.S)
    return re.findall(r"\[[^\]]+\]\(([^)]+)\)", prose)


def references():
    issues = []
    for entry in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = entry.read_text()
        if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
            issues.append({"file": str(entry.relative_to(ROOT)), "issue": "missing frontmatter"})
        for target in prose_links(text):
            if target.startswith(("https:", "http:", "#", "/")):
                continue
            local = entry.parent / target.split("#", 1)[0]
            if not local.exists():
                issues.append({"file": str(entry.relative_to(ROOT)), "missing": target})
        if re.search(r"(?:bash|sh|source|python3?|node)\s+[^\n]*?(?:~|\$HOME)/\.claude/", text):
            issues.append({"file": str(entry.relative_to(ROOT)), "issue": "legacy runtime command"})
    for agent in sorted((ROOT / "agents").glob("*.md")):
        text = agent.read_text()
        if (not text.startswith("---\n") or "subagent: true" not in text or "tools:" not in text
                or "inheritMcp: false" not in text or "inheritCustomizations: false" not in text):
            issues.append({"file": str(agent.relative_to(ROOT)), "issue": "invalid agent frontmatter or missing inheritMcp/inheritCustomizations: false"})
    rules_size = len((ROOT / "AGENTS.md").read_bytes())
    if rules_size > 24000:
        issues.append({"file": "AGENTS.md", "issue": f"exceeds 24KB limit ({rules_size} bytes)"})
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=Path.home() / ".claude")
    parser.add_argument("--snapshot", action="store_true")
    parser.add_argument("--baseline", type=Path, default=ROOT / "source-manifest.json")
    args = parser.parse_args()
    if not (args.upstream / "CLAUDE.md").is_file():
        parser.error("upstream CLAUDE.md missing; refusing an empty baseline")
    current = inventory(args.upstream)
    previous = json.loads(args.baseline.read_text())["files"] if args.baseline.exists() else {}
    delta = compare(previous, current)
    issues = references()
    if args.snapshot:
        args.baseline.write_text(json.dumps({"source": str(args.upstream), "files": current}, indent=2) + "\n")
    print(json.dumps({"baseline_written": args.snapshot, "files": len(current),
                      "skills_checked": len(list((ROOT / "skills").glob("*/SKILL.md"))),
                      "agents_checked": len(list((ROOT / "agents").glob("*.md"))),
                      "drift": delta, "reference_issues": issues}, indent=2))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())

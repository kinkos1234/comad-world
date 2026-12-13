#!/usr/bin/env python3
"""Comad Frontier-Lean PreToolUse boundary guard (Antigravity & CLI compatible).

Enforces only deterministic physical boundaries on shell commands without false
positives on read-only inspection commands (grep, git diff, echo, cat):
1. destroy-gate    -> hard deny catastrophic filesystem/device wipes
2. no-env-commit   -> hard deny staging/committing .env or private key files
3. deploy-approval -> native interactive confirmation (force_ask / ask) on production deploys
"""
import json
import os
from pathlib import Path, PurePath
import re
import shlex
import sys

WRAPPERS = frozenset({"sudo", "env", "nohup", "timeout", "command", "builtin", "caffeinate", "nice", "time"})
SHELL_BINS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
READ_ONLY_BINS = frozenset({
    "echo", "printf", "cat", "head", "tail", "less", "more", "grep", "rg", "egrep", "fgrep",
    "wc", "ls", "stat", "file", "which", "type", "pwd", "whoami", "date", "true", "false", "jq",
})
SENSITIVE_NAME_RE = re.compile(
    r"^(?:\.env(?:\.(?!example$|sample$|template$|schema$)[\w.-]+)?|id_(?:rsa|ed25519|ecdsa|dsa)|.*\.(?:pem|p12|pfx|key)|credentials\.json|service-account.*\.json)$",
    re.I,
)
CATASTROPHIC_TARGETS = frozenset({"/", "/*", "~", "~/", "$HOME", "${HOME}"})
FLY_MUTATING_GROUPS = {
    "secrets": frozenset({"set", "unset", "import"}),
    "machine": frozenset({"restart", "update", "stop", "destroy", "remove", "rm", "kill", "cordon", "uncordon"}),
    "machines": frozenset({"restart", "update", "stop", "destroy", "remove", "rm", "kill", "cordon", "uncordon"}),
    "scale": frozenset({"count", "vm", "memory"}),
    "image": frozenset({"update"}),
    "apps": frozenset({"restart"}),
}


def split_shell_segments(cmd):
    """Split shell command into (segment, separator_after) preserving quoted substrings."""
    segments = []
    buf = []
    quote = None
    escaped = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue
        if ch == "\\" and quote != "'":
            buf.append(ch)
            escaped = True
            i += 1
            continue
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in ("\n", ";"):
            seg = "".join(buf).strip()
            if seg:
                segments.append((seg, ch))
            buf = []
            i += 1
            continue
        if ch in ("&", "|"):
            if i + 1 < n and cmd[i + 1] == ch:
                seg = "".join(buf).strip()
                if seg:
                    segments.append((seg, ch * 2))
                buf = []
                i += 2
                continue
            if ch == "|":
                seg = "".join(buf).strip()
                if seg:
                    segments.append((seg, "|"))
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        segments.append((tail, ""))
    return segments


def unwrap_tokens(tokens):
    idx = 0
    n = len(tokens)
    while idx < n:
        tok = tokens[idx]
        if "=" in tok and not tok.startswith("-") and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok):
            idx += 1
            continue
        base = PurePath(tok).name
        if base in WRAPPERS:
            idx += 1
            while idx < n and tokens[idx].startswith("-"):
                if base == "timeout" and tokens[idx] in ("-k", "-s"):
                    idx += 2
                else:
                    idx += 1
            if base == "timeout" and idx < n:
                idx += 1  # duration
            continue
        break
    return tokens[idx:]


def is_sensitive_path(arg):
    cleaned = arg.strip().strip("'\"")
    if not cleaned or cleaned.startswith("-"):
        return False
    name = PurePath(cleaned).name
    return bool(SENSITIVE_NAME_RE.match(name))


def check_tokens(tokens, home_str, depth=0):
    if depth > 4 or not tokens:
        return None
    argv = unwrap_tokens(tokens)
    if not argv:
        return None
    prog = PurePath(argv[0]).name
    args = argv[1:]

    # Recurse into shell -c "..."
    if prog in SHELL_BINS:
        for i, a in enumerate(args):
            if a in ("-c", "-lc", "-ic") and i + 1 < len(args):
                verdict = evaluate_command(args[i + 1], home_str, depth + 1)
                if verdict:
                    return verdict
        for a in args:
            if not a.startswith("-") and a.endswith("deploy.sh"):
                return ("ask", f"프로덕션 배포 스크립트 감지 ({a}): 실행을 승인하시겠습니까?")
        return None

    if prog in READ_ONLY_BINS:
        return None

    # 1. Destroy gate
    if prog == "rm":
        flags = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
        force_rec = ("r" in flags or "R" in flags or "--recursive" in args) and ("f" in flags or "--force" in args or "/" in args)
        targets = [a for a in args if not a.startswith("-")]
        for t in targets:
            norm = t.rstrip("/") or "/"
            if t in CATASTROPHIC_TARGETS or norm in ("/", home_str, "/Users", "/System", "/etc", "/var"):
                if "r" in flags or "R" in flags or "--recursive" in args or norm == "/":
                    return ("deny", f"destroy-gate: 파괴적 루트/홈 삭제 차단 ({t})")
            if force_rec and t in (".", "..", "*"):
                if t == "..":
                    return ("deny", "destroy-gate: 상위 디렉터리 재귀 강제 삭제(`rm -rf ..`) 차단")
    if prog.startswith("mkfs"):
        return ("deny", f"destroy-gate: 파일시스템 포맷 명령 차단 ({prog})")
    if prog == "dd" and any(a.startswith("of=/dev/") for a in args):
        return ("deny", "destroy-gate: 블록 디바이스 직접 덮어쓰기(`dd of=/dev/...`) 차단")

    # 2. No-env-commit gate
    if prog == "git":
        sub_idx = 0
        while sub_idx < len(args) and args[sub_idx].startswith("-"):
            if args[sub_idx] in ("-C", "-c", "--git-dir", "--work-tree"):
                sub_idx += 2
            else:
                sub_idx += 1
        if sub_idx < len(args):
            sub = args[sub_idx]
            sub_args = args[sub_idx + 1:]
            if sub == "add":
                bad = [a for a in sub_args if is_sensitive_path(a)]
                if bad:
                    return ("deny", f"no-env-commit: 민감 환경/키 파일 스테이징 차단 ({', '.join(bad)})")
            elif sub == "commit":
                bad = [a for a in sub_args if is_sensitive_path(a)]
                if bad:
                    return ("deny", f"no-env-commit: 민감 환경/키 파일 직접 커밋 차단 ({', '.join(bad)})")
            elif sub == "push" and any(a in ("--force", "-f") for a in sub_args) and any(a in ("main", "master") for a in sub_args):
                return ("ask", "프로덕션 기본 브랜치(main/master) force-push 감지: 실행을 승인하시겠습니까?")
        return None

    # 3. Deploy approval gate
    if prog in ("fly", "flyctl"):
        if "--help" in args or "-h" in args:
            return None
        non_flag = []
        skip_next = False
        for a in args:
            if skip_next:
                skip_next = False
                continue
            if a in ("-a", "--app", "-c", "--config", "-o", "--org", "-r", "--region"):
                skip_next = True
                continue
            if not a.startswith("-"):
                non_flag.append(a)
        if non_flag:
            verb = non_flag[0]
            if verb == "deploy":
                return ("ask", "프로덕션 배포 명령 감지 (`flyctl deploy`): 실행을 승인하시겠습니까?")
            if verb in FLY_MUTATING_GROUPS and len(non_flag) > 1 and non_flag[1] in FLY_MUTATING_GROUPS[verb]:
                if not (verb == "secrets" and "--stage" in args):
                    return ("ask", f"운영 Fly.io 상태 변경 감지 (`{prog} {verb} {non_flag[1]}`): 실행을 승인하시겠습니까?")
    elif prog == "vercel":
        if "--prod" in args or "promote" in args:
            return ("ask", "프로덕션 Vercel 배포 감지 (`vercel --prod/promote`): 실행을 승인하시겠습니까?")
    elif prog == "wrangler" and "deploy" in args and "--dry-run" not in args:
        return ("ask", "Cloudflare Workers 배포 감지 (`wrangler deploy`): 실행을 승인하시겠습니까?")
    elif prog in ("npm", "pnpm", "yarn", "bun"):
        if len(args) >= 2 and args[0] == "run" and args[1] == "deploy":
            return ("ask", f"패키지 배포 스크립트 감지 (`{prog} run deploy`): 실행을 승인하시겠습니까?")
        if prog == "npx" and args:
            return check_tokens(args, home_str, depth + 1)
    elif prog == "npx" and args:
        clean = [a for a in args if a != "-y" and a != "--yes"]
        return check_tokens(clean, home_str, depth + 1)
    elif prog == "gh":
        if len(args) >= 2 and args[0] == "workflow" and args[1] == "run":
            if any("deploy" in a.lower() for a in args[2:]):
                return ("ask", "GitHub Actions 배포 워크플로 실행 감지: 승인하시겠습니까?")
    elif prog.endswith("deploy.sh"):
        return ("ask", f"배포 스크립트 실행 감지 ({argv[0]}): 승인하시겠습니까?")

    return None


def evaluate_command(cmd, home_str=None, depth=0):
    if not isinstance(cmd, str) or not cmd.strip():
        return None
    home_str = home_str or str(Path.home())
    segments = split_shell_segments(cmd)
    ask_verdict = None
    for idx, (seg, sep) in enumerate(segments):
        try:
            tokens = shlex.split(seg, posix=True)
        except ValueError:
            tokens = seg.split()
        # Check piped execution: `echo "flyctl deploy" | bash`
        if sep == "|" and idx + 1 < len(segments):
            try:
                next_toks = unwrap_tokens(shlex.split(segments[idx + 1][0], posix=True))
            except ValueError:
                next_toks = segments[idx + 1][0].split()
            if next_toks and PurePath(next_toks[0]).name in SHELL_BINS:
                # Extract literal strings fed into shell stdin
                unquoted = " ".join(tokens[1:]) if tokens and PurePath(tokens[0]).name in ("echo", "printf") else seg
                piped_verdict = evaluate_command(unquoted, home_str, depth + 1)
                if piped_verdict:
                    if piped_verdict[0] == "deny":
                        return piped_verdict
                    ask_verdict = ask_verdict or piped_verdict
        verdict = check_tokens(tokens, home_str, depth)
        if verdict:
            if verdict[0] == "deny":
                return verdict
            ask_verdict = ask_verdict or verdict
    return ask_verdict


def extract_command(event):
    if not isinstance(event, dict):
        return None, False
    if "toolCall" in event or "hookEventName" in event:
        tc = event.get("toolCall") if isinstance(event.get("toolCall"), dict) else {}
        args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
        cmd = args.get("CommandLine") or args.get("command")
        return cmd, True
    ti = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    return ti.get("command") or ti.get("CommandLine"), False


def handle(event):
    cmd, antigravity = extract_command(event)
    verdict = evaluate_command(cmd)
    if not verdict:
        return {}
    action, reason = verdict
    if antigravity:
        return {
            "decision": "deny" if action == "deny" else "force_ask",
            "reason": reason,
        }
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny" if action == "deny" else "ask",
            "permissionDecisionReason": reason,
        }
    }


def main():
    try:
        raw = sys.stdin.read(1024 * 1024)
        event = json.loads(raw) if raw.strip() else {}
        result = handle(event)
    except (OSError, ValueError):
        result = {}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

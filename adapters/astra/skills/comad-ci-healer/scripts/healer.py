#!/usr/bin/env python3
"""Read CI evidence, track bounded attempts, prepare local repair worktrees."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def gh(*args):
    result = subprocess.run(['gh', *map(str, args)], capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError('gh failed; inspect authentication/access locally')
    return result.stdout


def validate_repo(repo):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Expected OWNER/REPO')


def classify(log):
    patterns = {
        'deploy': r'deployment failed|failed to deploy|health checks.*failed|permission denied|invalid credentials',
        'lint': r'lint(?:ing)? (?:failed|error)|eslint.*(?:error|warning)|would reformat|ruff.*error',
        'build': r'error TS\d+|build failed|compilation failed|cannot find module|module not found',
        'test': r'AssertionError|Tests:.*failed|\b[1-9]\d* failed\b|tests? failed',
        'flaky': r'ECONNRESET|ETIMEDOUT|socket hang up|runner.*lost communication|503 Service',
    }
    matches = {category: re.findall(pattern, log, re.I)[:5] for category, pattern in patterns.items() if re.search(pattern, log, re.I)}
    category = next(iter(matches), 'unknown')
    return {'category': category, 'signals': matches, 'classification_is_hint': True, 'action': 'escalate' if category in ('deploy', 'unknown') else 'propose_rerun' if category == 'flaky' else 'investigate_and_fix'}


def collect(repo, run_id, output, max_bytes=200000):
    validate_repo(repo)
    if int(run_id) < 1 or max_bytes < 1:
        raise ValueError('Positive run ID and max-bytes required')
    data = json.loads(gh('api', f'repos/{repo}/actions/runs/{run_id}'))
    if data['status'] != 'completed' or data['conclusion'] not in ('failure', 'timed_out'):
        raise ValueError('Expected completed failed or timed-out run')
    sha = data['head_sha']
    if not re.fullmatch('[a-fA-F0-9]{40}', sha):
        raise ValueError('Invalid head SHA')
    attempt = int(data['run_attempt'])
    raw = gh('run', 'view', run_id, '--repo', repo, '--attempt', attempt, '--log-failed').encode()
    log = raw[:max_bytes].decode('utf-8', errors='ignore')
    result = {'schema_version': 1, 'repo': repo, 'run_id': int(run_id), 'run_attempt': attempt, 'head_sha': sha, 'head_branch': data['head_branch'], 'url': data['html_url'], 'log_bytes': len(raw), 'truncated': len(raw) > max_bytes, **classify(log)}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'failed.log').write_text(log)
    (output / 'evidence.json').write_text(json.dumps(result, indent=2) + '\n')
    (output / 'plan.md').write_text(f"# CI repair plan\n\n{repo} run {run_id}, attempt {attempt}\n\nHead: `{sha}`\n\nCategory hint: {result['category']}\n\nAction: {result['action']}\n\nLog truncated: {result['truncated']}\n\nAgent must inspect the failing step, reproduce against this SHA, record actual gates, and independently review any patch. This is a plan, not a successful repair.\n")
    return result


def key(evidence):
    return f"{evidence['repo']}#{evidence['run_id']}#{evidence['head_sha']}"


@contextmanager
def state_file(directory):
    directory = Path(directory).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'state.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / 'state.json'
        state = json.loads(path.read_text()) if path.exists() else {}
        yield state
        fd, tmp = tempfile.mkstemp(dir=directory)
        try:
            with os.fdopen(fd, 'w') as stream:
                json.dump(state, stream, indent=2)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)


def transition(evidence, directory, action, max_attempts=2):
    if max_attempts < 1:
        raise ValueError('max-attempts must be positive')
    with state_file(directory) as state:
        record = state.setdefault(key(evidence), {'attempts': 0, 'status': 'new'})
        if action == 'claim':
            if record['status'] in ('in_progress', 'completed') or record['attempts'] >= max_attempts:
                raise ValueError('Already claimed/completed or retry limit reached')
            record.update(attempts=record['attempts'] + 1, status='in_progress')
        else:
            if record['status'] != 'in_progress':
                raise ValueError('Only a claimed attempt can finish')
            record['status'] = action
        record['updated_at'] = datetime.now(timezone.utc).isoformat()
        return dict(record)


def poll(repos, directory, limit=20, max_age_hours=24, max_attempts=2, lease_hours=1):
    if not 1 <= limit <= 100 or max_age_hours <= 0 or max_attempts < 1 or lease_hours <= 0:
        raise ValueError('limit must be 1..100 and max-age-hours positive')
    state_path = Path(directory).expanduser() / 'state.json'
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    results = []
    for repo in repos:
        validate_repo(repo)
        runs = json.loads(gh('run', 'list', '--repo', repo, '--status', 'failure', '--limit', limit, '--json', 'databaseId,headSha,createdAt,url'))
        for run in runs:
            created = datetime.fromisoformat(run['createdAt'].replace('Z', '+00:00'))
            evidence = {'repo': repo, 'run_id': run['databaseId'], 'head_sha': run['headSha']}
            record = state.get(key(evidence), {})
            expired = False
            if record.get('status') == 'in_progress':
                updated = datetime.fromisoformat(record['updated_at'])
                expired = updated < datetime.now(timezone.utc) - timedelta(hours=lease_hours)
            if expired:
                results.append({**evidence, **run, 'requires_recovery': True, 'claim': record})
            elif created >= cutoff and record.get('status') not in ('in_progress', 'completed') and record.get('attempts', 0) < max_attempts:
                results.append({**evidence, **run, 'requires_recovery': False})
    return results


def prepare(evidence, checkout, destination):
    sha = evidence['head_sha']
    if not re.fullmatch('[a-fA-F0-9]{40}', sha):
        raise ValueError('Invalid immutable head SHA')
    checkout = str(Path(checkout).resolve())
    destination = str(Path(destination).resolve())
    if Path(destination).exists():
        raise ValueError('Destination already exists; choose a fresh path')
    resolved = subprocess.run(['git', '-C', checkout, 'rev-parse', '--verify', sha + '^{commit}'], check=True, capture_output=True, text=True).stdout.strip()
    if resolved != sha:
        raise ValueError('Local commit mismatch')
    subprocess.run(['git', '-C', checkout, 'worktree', 'add', '--detach', destination, sha], check=True, capture_output=True, text=True)
    return {'worktree': destination, 'head_sha': sha}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    c = sub.add_parser('collect')
    c.add_argument('--repo', required=True)
    c.add_argument('--run-id', required=True, type=int)
    c.add_argument('--output', required=True)
    c.add_argument('--max-bytes', type=int, default=200000)
    default_state = str(Path(os.environ.get('GEMINI_HOME', str(Path.home() / '.gemini'))) / '.comad/ci-healer')
    poller = sub.add_parser('poll')
    poller.add_argument('--repo', action='append', required=True, help='Explicit allowlist; repeat for each repository')
    poller.add_argument('--state-dir', default=default_state)
    poller.add_argument('--limit', type=int, default=20)
    poller.add_argument('--max-age-hours', type=float, default=24)
    poller.add_argument('--max-attempts', type=int, default=2)
    poller.add_argument('--lease-hours', type=float, default=1)
    for name in ('claim', 'completed', 'failed', 'prepare'):
        c = sub.add_parser(name)
        c.add_argument('--evidence', required=True)
        if name == 'prepare':
            c.add_argument('--checkout', required=True)
            c.add_argument('--destination', required=True)
        else:
            c.add_argument('--state-dir', default=default_state)
            c.add_argument('--max-attempts', type=int, default=2)
    args = p.parse_args()
    try:
        if args.command == 'collect':
            result = collect(args.repo, args.run_id, args.output, args.max_bytes)
        elif args.command == 'poll':
            result = poll(args.repo, args.state_dir, args.limit, args.max_age_hours, args.max_attempts, args.lease_hours)
        else:
            evidence = json.loads(Path(args.evidence).read_text())
            result = prepare(evidence, args.checkout, args.destination) if args.command == 'prepare' else transition(evidence, args.state_dir, args.command, args.max_attempts)
        print(json.dumps(result, indent=2))
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        p.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Collect immutable PR evidence and validate agent-authored local reviews."""
import argparse
import hashlib
import os
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def gh(*args):
    result = subprocess.run(['gh', *map(str, args)], capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise ValueError('gh failed; verify authentication and repository access locally')
    return result.stdout


def identity(repo, pr):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo) or int(pr) < 1:
        raise ValueError('Expected OWNER/REPO and positive PR number')


def metadata(repo, pr):
    identity(repo, pr)
    data = json.loads(gh('pr', 'view', pr, '--repo', repo, '--json', 'number,title,url,headRefOid,baseRefOid,state'))
    for field in ('headRefOid', 'baseRefOid'):
        if not re.fullmatch(r'[a-fA-F0-9]{40}', data[field]):
            raise ValueError('Invalid commit SHA')
    return data


def current(bundle):
    now = metadata(bundle['repo'], bundle['pr'])
    if now['headRefOid'] != bundle['head_sha'] or now['baseRefOid'] != bundle['base_sha']:
        raise ValueError('Stale review: PR head or base changed; recollect and review')
    if now['state'] != 'OPEN':
        raise ValueError('PR is not open')
    return now


def collect(repo, pr, output, max_bytes=200000, truncate=False):
    if max_bytes < 1:
        raise ValueError('max-bytes must be positive')
    before = metadata(repo, pr)
    # Fetch compare by immutable SHAs, never attach a moving PR diff to a prior head.
    patch = gh('api', f"repos/{repo}/compare/{before['baseRefOid']}...{before['headRefOid']}", '-H', 'Accept: application/vnd.github.diff').encode()
    size = len(patch)
    if size > max_bytes and not truncate:
        raise ValueError(f'Diff has {size} bytes, exceeds {max_bytes}; use --truncate for explicitly partial review')
    patch = patch[:max_bytes].decode('utf-8', errors='ignore')
    bundle = {'schema_version': 1, 'repo': repo, 'pr': int(pr), 'head_sha': before['headRefOid'], 'base_sha': before['baseRefOid'], 'url': before['url'], 'title': before['title'], 'diff_bytes': size, 'truncated': size > max_bytes, 'diff_sha256': hashlib.sha256(patch.encode()).hexdigest(), 'status': 'awaiting_agent_review'}
    current(bundle)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'diff.patch').write_text(patch)
    (output / 'evidence.json').write_text(json.dumps(bundle, indent=2) + '\n')
    return bundle


def report(evidence, findings_path, output, check_current=True):
    evidence = Path(evidence)
    bundle = json.loads(evidence.read_text())
    patch = (evidence.parent / 'diff.patch').read_text()
    if hashlib.sha256(patch.encode()).hexdigest() != bundle['diff_sha256']:
        raise ValueError('Evidence diff changed')
    data = json.loads(Path(findings_path).read_text())
    if data.get('head_sha') != bundle['head_sha'] or data.get('base_sha') != bundle['base_sha']:
        raise ValueError('Findings must match evidence head and base SHAs')
    if data.get('verdict') not in ('approve', 'comment', 'request_changes'):
        raise ValueError('Invalid verdict')
    if not isinstance(data.get('summary'), str) or not data['summary'].strip() or not isinstance(data.get('findings'), list):
        raise ValueError('Nonempty summary and findings list required')
    if bundle['truncated'] and data['verdict'] == 'approve':
        raise ValueError('Cannot approve a truncated review')
    paths = set(re.findall(r'^\+\+\+ b/(.+)$', patch, re.M)) | set(re.findall(r'^--- a/(.+)$', patch, re.M))
    for finding in data['findings']:
        if finding.get('severity') not in ('blocker', 'major', 'minor', 'nit') or finding.get('axis') not in ('correctness', 'security', 'performance', 'convention'):
            raise ValueError('Invalid finding severity or axis')
        if finding.get('file') not in paths or type(finding.get('line')) is not int or finding['line'] < 1:
            raise ValueError('Finding requires changed file and positive line')
        if any(not isinstance(finding.get(key), str) or not finding[key].strip() for key in ('title', 'detail', 'evidence')):
            raise ValueError('Finding requires title, detail, and concrete evidence')
        if finding.get('verification') not in ('confirmed', 'uncertain'):
            raise ValueError('Finding must explicitly state verification')
    if check_current:
        current(bundle)
    lines = [f"# PR review — {bundle['repo']} #{bundle['pr']}", f"Head: `{bundle['head_sha']}`", f"Base: `{bundle['base_sha']}`", f"Coverage: {'PARTIAL — truncated diff' if bundle['truncated'] else 'complete collected diff (not proof of full code coverage)'}", f"Verdict: {data['verdict']}", '', data['summary']]
    for f in data['findings']:
        lines += ['', f"## [{f['severity']}/{f['axis']}] {f['title']}", f"`{f['file']}:{f['line']}` — {f['verification']}", f['detail'], 'Evidence: ' + f['evidence']]
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text('\n\n'.join(lines) + '\n')
    return {'report': str(output), 'head_sha': bundle['head_sha'], 'findings': len(data['findings'])}


def poll(repos, state_dir, limit=20):
    if not 1 <= limit <= 100:
        raise ValueError('limit must be 1..100')
    results = []
    for repo in repos:
        identity(repo, 1)
        prs = json.loads(gh('pr', 'list', '--repo', repo, '--state', 'open', '--limit', limit, '--json', 'number,headRefOid,baseRefOid,url,title'))
        for pr in prs:
            stamp = hashlib.sha256(f"{repo}#{pr['number']}#{pr['headRefOid']}#{pr['baseRefOid']}".encode()).hexdigest()
            marker_path = Path(state_dir).expanduser() / (stamp + '.json')
            try:
                marker = json.loads(marker_path.read_text())
                valid = (marker.get('schema_version') == 1 and marker.get('status') == 'completed'
                         and marker.get('repo') == repo and marker.get('pr') == pr['number']
                         and marker.get('head_sha') == pr['headRefOid'] and marker.get('base_sha') == pr['baseRefOid'])
            except (OSError, ValueError, AttributeError):
                valid = False
            if not valid:
                results.append({'repo': repo, **pr})
    return results


def mark_reviewed(evidence, state_dir):
    bundle = json.loads(Path(evidence).read_text())
    current(bundle)
    stamp = hashlib.sha256(f"{bundle['repo']}#{bundle['pr']}#{bundle['head_sha']}#{bundle['base_sha']}".encode()).hexdigest()
    directory = Path(state_dir).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (stamp + '.json')
    bundle['status'] = 'completed'
    fd, temporary = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(bundle, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    c = commands.add_parser('collect')
    c.add_argument('--repo', required=True)
    c.add_argument('--pr', required=True, type=int)
    c.add_argument('--output', required=True)
    c.add_argument('--max-bytes', type=int, default=200000)
    c.add_argument('--truncate', action='store_true')
    r = commands.add_parser('report')
    r.add_argument('--evidence', required=True)
    r.add_argument('--findings', required=True)
    r.add_argument('--output', required=True)
    default_state = str(Path(os.environ.get('GEMINI_HOME', str(Path.home() / '.gemini'))) / '.comad/pr-review')
    r.add_argument('--state-dir', default=default_state)
    poller = commands.add_parser('poll')
    poller.add_argument('--repo', action='append', required=True)
    poller.add_argument('--state-dir', default=default_state)
    poller.add_argument('--limit', type=int, default=20)
    v = commands.add_parser('verify-head')
    v.add_argument('--evidence', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'collect':
            result = collect(args.repo, args.pr, args.output, args.max_bytes, args.truncate)
        elif args.command == 'report':
            result = report(args.evidence, args.findings, args.output)
            mark_reviewed(args.evidence, args.state_dir)
        elif args.command == 'poll':
            result = poll(args.repo, args.state_dir, args.limit)
        else:
            result = current(json.loads(Path(args.evidence).read_text()))
        print(json.dumps(result, indent=2))
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f'{exc}\n')


if __name__ == '__main__':
    main()

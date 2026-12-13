#!/usr/bin/env python3
"""Inspect immutable Astra pending records and durably resolve them with evidence."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, timeout=20)
    if result.returncode:
        raise ValueError('git evidence unavailable: ' + result.stderr.strip())
    return result.stdout.strip()


def read_record(path):
    if path.is_symlink():
        raise ValueError('pending record must not be symlink')
    data = path.read_bytes()
    record = json.loads(data)
    if (not isinstance(record, dict) or record.get('schema_version') != 1 or record.get('status') != 'pending'
            or record.get('kind') not in {'fix', 'feat'} or not isinstance(record.get('repo'), str)
            or not isinstance(record.get('commit'), str) or not re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}', record['commit'])):
        raise ValueError('invalid version-one pending record')
    return record, digest(data)


def evidence(record):
    repo = Path(record['repo']).expanduser()
    if not repo.is_absolute() or not repo.is_dir():
        raise ValueError('repository is unavailable or not absolute')
    root = Path(git(repo, 'rev-parse', '--show-toplevel')).resolve()
    if root != repo.resolve():
        raise ValueError('record repo must be repository root')
    commit = git(root, 'rev-parse', '--verify', record['commit'] + '^{commit}')
    if commit != record['commit']:
        raise ValueError('record must identify exact commit')
    return {'repo': str(root), 'commit': commit,
            'parents': git(root, 'show', '-s', '--format=%P', commit).split(),
            'subject': git(root, 'show', '-s', '--format=%s', commit),
            'files': git(root, 'diff-tree', '--root', '--no-commit-id', '--name-only', '-r', commit).splitlines()}


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError('ledger must not be symlink')
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('''CREATE TABLE IF NOT EXISTS resolutions(
        record_id TEXT PRIMARY KEY, record_hash TEXT NOT NULL, record_json TEXT NOT NULL,
        disposition_json TEXT NOT NULL, resolved_at TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS resolution_history(
        sequence INTEGER PRIMARY KEY AUTOINCREMENT, record_id TEXT NOT NULL,
        record_hash TEXT NOT NULL, record_json TEXT NOT NULL,
        disposition_json TEXT NOT NULL, resolved_at TEXT NOT NULL,
        revisited_at TEXT NOT NULL)''')
    return db


def resolve(db, path, disposition, revisit=False):
    record, sha = read_record(path)
    proof = evidence(record)
    identity = digest(canonical({'repo': proof['repo'], 'commit': proof['commit']}).encode())
    if not isinstance(disposition, dict) or set(disposition) - {'outcome', 'reason', 'lesson'}:
        raise ValueError('disposition contains unsupported fields')
    if disposition.get('outcome') not in {'retained', 'rejected', 'deferred'}:
        raise ValueError('outcome must be retained, rejected, or deferred')
    if not isinstance(disposition.get('reason'), str) or not disposition['reason'].strip():
        raise ValueError('disposition needs a reason grounded in reviewed evidence')
    if disposition['outcome'] == 'retained':
        lesson = disposition.get('lesson')
        if not isinstance(lesson, dict) or set(lesson) != {'path', 'sha256'}:
            raise ValueError('retained disposition needs lesson path and SHA-256')
        target = Path(lesson['path'])
        if not target.is_absolute() or target.is_symlink():
            raise ValueError('lesson needs absolute regular-file path')
        if not target.resolve().is_relative_to(Path(proof['repo']) / '.comad/memory'):
            raise ValueError('retained lesson must be project-local .comad/memory')
        data = target.read_bytes()
        if not data.strip() or digest(data) != lesson['sha256']:
            raise ValueError('lesson missing, empty or changed')
    elif 'lesson' in disposition:
        raise ValueError('only retained outcome may reference a lesson')
    payload = canonical(disposition)
    # IMMEDIATE serializes concurrent workers; exact retries are no-ops, differing decisions conflict.
    db.execute('BEGIN IMMEDIATE')
    try:
        old = db.execute('SELECT * FROM resolutions WHERE record_id=?', (identity,)).fetchone()
        if revisit and old is None:
            raise ValueError('revisit requires an existing deferred disposition')
        if old:
            if old['record_hash'] != sha:
                raise ValueError('resolution conflict: pending record changed')
            if old['disposition_json'] == payload:
                db.commit()
                return {'record_id': identity, 'outcome': disposition['outcome'], 'idempotent': True}
            if not revisit or json.loads(old['disposition_json'])['outcome'] != 'deferred':
                raise ValueError('resolution conflict: explicit revisit requires a prior deferred outcome')
            if disposition['outcome'] == 'deferred':
                raise ValueError('revisit must finish with retained or rejected')
            db.execute('INSERT INTO resolution_history(record_id,record_hash,record_json,disposition_json,resolved_at,revisited_at) VALUES (?,?,?,?,?,?)',
                       (identity, old['record_hash'], old['record_json'], old['disposition_json'],
                        old['resolved_at'], datetime.now(timezone.utc).isoformat()))
            db.execute('DELETE FROM resolutions WHERE record_id=?', (identity,))
        if digest(path.read_bytes()) != sha:
            raise ValueError('pending record changed during resolution')
        db.execute('INSERT INTO resolutions VALUES (?,?,?,?,?)',
                   (identity, sha, canonical(record), payload, datetime.now(timezone.utc).isoformat()))
        db.commit()
    except BaseException:
        db.rollback()
        raise
    return {'record_id': identity, 'outcome': disposition['outcome'], 'idempotent': False}


def pending(db, directory):
    results = []
    for path in sorted(directory.glob('*.json')):
        try:
            record, sha = read_record(path)
            # Listing remains usable when historical repositories are currently unavailable.
            identity = digest(canonical({'repo': str(Path(record['repo']).expanduser().resolve()), 'commit': record['commit']}).encode())
            old = db.execute('SELECT * FROM resolutions WHERE record_id=?', (identity,)).fetchone()
            results.append({'path': str(path), 'record': record, 'sha256': sha,
                            'resolution': json.loads(old['disposition_json']) if old else None,
                            'history': [json.loads(r[0]) for r in db.execute('SELECT disposition_json FROM resolution_history WHERE record_id=? ORDER BY sequence', (identity,))],
                            'conflict': bool(old and old['record_hash'] != sha)})
        except (OSError, ValueError, TypeError) as error:
            results.append({'path': str(path), 'error': str(error)})
    counts = {key: 0 for key in ('unresolved', 'retained', 'rejected', 'deferred', 'invalid', 'conflict')}
    for row in results:
        key = ('invalid' if 'error' in row else 'conflict' if row['conflict'] else
               row['resolution']['outcome'] if row['resolution'] else 'unresolved')
        counts[key] += 1
    return {'records': results, 'counts': counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['list', 'evidence', 'resolve'])
    parser.add_argument('record', nargs='?', help='pending record filename under the state pending directory')
    parser.add_argument('--revisit', action='store_true', help='Explicitly finish an earlier deferred disposition; archives its history')
    parser.add_argument('--decision', type=Path, help='JSON disposition file; required by resolve')
    parser.add_argument('--home', type=Path, default=Path(os.environ.get('GEMINI_HOME', Path.home()/'.gemini')))
    args = parser.parse_args()
    try:
        home = args.home.expanduser().resolve()
        state = home / '{{COMAD_STATE_REL}}'
        if not state.resolve().is_relative_to(home) or state.resolve().is_relative_to((Path.home()/'.claude').resolve()):
            raise ValueError('state must be Codex-owned and outside Claude home')
        directory = state / 'pending'
        ledger = state / 'learning/resolutions.sqlite'
        if not directory.resolve().is_relative_to(state.resolve()) or not ledger.resolve().is_relative_to(state.resolve()):
            raise ValueError('state path escapes Astra state')
        with closing(connect(ledger)) as db:
            if args.command == 'list':
                result = pending(db, directory)
            else:
                if not args.record or Path(args.record).name != args.record:
                    raise ValueError('record must be a filename, not a path')
                path = directory / args.record
                if args.command == 'evidence':
                    result = evidence(read_record(path)[0])
                else:
                    if args.decision is None:
                        raise ValueError('--decision required')
                    result = resolve(db, path, json.loads(args.decision.read_text()), args.revisit)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

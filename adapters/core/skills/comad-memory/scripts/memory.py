#!/usr/bin/env python3
"""File-first Comad memory cache. Claude sources are always read-only."""
from contextlib import closing
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
from datetime import datetime, timezone


def digest(value):
    return hashlib.sha256(value).hexdigest()


def metadata(text):
    text = text.replace('\r\n', '\n')
    fields = {}
    body = text
    if text.startswith('---\n') and '\n---\n' in text[4:]:
        raw, body = text[4:].split('\n---\n', 1)
        for line in raw.splitlines():
            if ':' in line and not line.startswith((' ', '\t')):
                key, value = line.split(':', 1)
                fields[key.strip()] = value.strip().strip('\"\'')
    return fields, body


def bridge(home):
    path = home / 'hooks/comad-gemini/memory_bridge.py'
    spec = importlib.util.spec_from_file_location('comad_memory_bridge', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sources(args):
    module = bridge(args.home)
    codex_home = getattr(args, 'codex_home', Path(os.environ.get('CODEX_HOME', Path.home() / '.codex'))).expanduser().resolve()
    info = module.discover(args.cwd, args.home, args.claude_home, codex_home, limit=None)
    directories = {}
    for item in info['sources']:
        if item['kind'] != 'handoff':
            directories[Path(item['path']).parent] = item['scope']
    for root in {Path(info['checkout']), Path(info['project'])}:
        directories[root / '.comad/memory'] = info['project']
    directories[args.home / '{{COMAD_STATE_REL}}/memory' / info['repo_key']] = info['project']
    if args.all_claude:
        for directory in (args.claude_home / 'projects').glob('*/memory'):
            directories[directory] = directory.parent.name
    files = {}
    for directory, project in directories.items():
        owners = [args.home, args.claude_home, codex_home, Path(info['checkout']), Path(info['project'])]
        owner = next((root for root in owners if directory.is_relative_to(root)), None)
        if owner is None or not directory.resolve().is_relative_to(owner.resolve()):
            raise ValueError('memory directory leaves its owning root: ' + str(directory))
        for path in directory.glob('*.md'):
            if (path.name != 'MEMORY.md' and path.is_file() and
                    path.resolve().is_relative_to(directory.resolve()) and not directory.is_symlink()):
                files[str(path.resolve())] = project
    # Cache is separated by exact source scope, including checkout and aliases.
    key = digest(json.dumps(sorted((str(p), v) for p, v in directories.items())).encode())[:24]
    return files, info, args.home / '{{COMAD_STATE_REL}}/memory-index' / (key + '.sqlite')


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError('cache must not be a symlink')
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript('''
    CREATE VIRTUAL TABLE IF NOT EXISTS facts USING fts5(
        fact_id UNINDEXED, project UNINDEXED, file_path UNINDEXED,
        type, name, description, body, sha256 UNINDEXED,
        tokenize='unicode61 remove_diacritics 2');
    CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
    ''')
    return db


def sync(db, files):
    existing = {r['file_path']: r['sha256'] for r in db.execute('SELECT file_path,sha256 FROM facts')}
    counts = dict(inserted=0, updated=0, unchanged=0, removed=0)
    live = set()
    # Read all before mutating. An unreadable source aborts, preserving the previous cache.
    records = []
    for filename, project in sorted(files.items()):
        path = Path(filename)
        data = path.read_bytes()
        if len(data) > 1024 * 1024:
            raise ValueError('memory exceeds 1 MiB: ' + filename)
        text = data.decode('utf-8')
        fields, body = metadata(text)
        if not text.strip():
            continue
        live.add(filename)
        sha = digest(data)
        if existing.get(filename) == sha:
            counts['unchanged'] += 1
            continue
        kind = fields.get('type', '') or path.stem.split('_', 1)[0]
        if kind not in {'feedback', 'project', 'reference', 'user'}:
            kind = 'note'
        records.append((digest(filename.encode())[:24], project, filename, kind,
                        fields.get('name', path.stem), fields.get('description', ''), body, sha))
        counts['updated' if filename in existing else 'inserted'] += 1
    with db:
        for record in records:
            db.execute('DELETE FROM facts WHERE file_path=?', (record[2],))
            db.execute('INSERT INTO facts VALUES (?,?,?,?,?,?,?,?)', record)
        for filename in existing.keys() - live:
            db.execute('DELETE FROM facts WHERE file_path=?', (filename,))
            counts['removed'] += 1
        db.execute("INSERT OR REPLACE INTO meta VALUES ('last_sync',?)",
                   (datetime.now(timezone.utc).isoformat(),))
    return counts


def search(db, query, kind=None, project=None, limit=10, raw=False):
    if not query.strip():
        raise ValueError('query must not be empty')
    expression = query if raw else ' AND '.join('"' + word.replace('"', '""') + '"' for word in query.split())
    where, values = ['facts MATCH ?'], [expression]
    for column, value in [('type', kind), ('project', project)]:
        if value:
            where.append(column + '=?')
            values.append(value)
    values.append(max(1, min(limit, 100)))
    return [dict(r) for r in db.execute('''SELECT fact_id,project,file_path,type,name,description,
        snippet(facts,6,'[',']','…',24) AS excerpt FROM facts WHERE ''' +
        ' AND '.join(where) + ' ORDER BY bm25(facts) LIMIT ?', values)]


def trace(db, fid, files):
    row = db.execute('SELECT * FROM facts WHERE fact_id=?', (fid,)).fetchone()
    if not row or row['file_path'] not in files:
        raise ValueError('fact not in current live scope; sync and search again')
    path = Path(row['file_path'])
    if path.is_symlink():
        raise ValueError('source changed to symlink; sync again')
    data = path.read_bytes()
    return {'fact_id': fid, 'file_path': str(path), 'project': row['project'],
            'changed_since_sync': digest(data) != row['sha256'], 'text': data.decode('utf-8')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['sync', 'search', 'trace', 'stats'])
    parser.add_argument('query', nargs='?')
    parser.add_argument('--cwd', type=Path, default=Path.cwd())
    parser.add_argument('--home', type=Path, default=Path(os.environ.get('GEMINI_HOME', Path.home() / '.gemini')))
    parser.add_argument('--claude-home', type=Path, default=Path.home() / '.claude')
    parser.add_argument('--codex-home', type=Path, default=Path(os.environ.get('CODEX_HOME', Path.home() / '.codex')))
    parser.add_argument('--all-claude', action='store_true', help='Explicitly include every Claude project memory directory')
    parser.add_argument('--type')
    parser.add_argument('--project', help='Exact project value returned by search')
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--fts', action='store_true', help='Use raw FTS5 expression instead of literal words')
    args = parser.parse_args()
    args.home = args.home.expanduser().resolve()
    args.claude_home = args.claude_home.expanduser().resolve()
    try:
        files, info, cache = sources(args)
        resolved_cache = cache.resolve()
        if (not resolved_cache.is_relative_to(args.home) or
                resolved_cache.is_relative_to(args.claude_home)):
            raise ValueError('cache must remain in Gemini home and outside Claude home')
        with closing(connect(cache)) as db:
            if args.command in {'sync', 'search'}:
                result = {'sync': sync(db, files)}
            else:
                result = {}
            if args.command == 'search':
                result['matches'] = search(db, args.query or '', args.type, args.project, args.limit, args.fts)
            elif args.command == 'trace':
                result.update(trace(db, args.query, files))
            elif args.command == 'stats':
                result['by_type'] = [dict(r) for r in db.execute('SELECT type,count(*) AS count FROM facts GROUP BY type')]
            result.update(cache=str(cache), source_files=len(files), indexed=db.execute('SELECT count(*) FROM facts').fetchone()[0],
                          last_sync=dict(db.execute('SELECT key,value FROM meta')).get('last_sync'), warnings=info['warnings'])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f'comad-memory: {error}\n')


if __name__ == '__main__':
    main()

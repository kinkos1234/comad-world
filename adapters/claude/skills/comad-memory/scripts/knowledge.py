#!/usr/bin/env python3
"""Agent-authored local-memory facts, citations and graph; never the external Brain."""
import argparse
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
import memory

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('local embedding provider redirect refused')


def local_open(request, timeout):
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=timeout)


KINDS = {'decision', 'preference', 'pattern', 'knowledge', 'constraint'}
RELATIONS = {'SUPPORTS', 'SUPERSEDES', 'CONTRADICTS', 'REFINES', 'RELATED', 'INFLUENCES'}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def fact_id(fact):
    """Stable content-addressed ID, including source version and exact citation."""
    return hashlib.sha256(canonical({k: v for k, v in fact.items() if k != 'id'}).encode()).hexdigest()


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError('cache must not be a symlink')
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript('''
        CREATE TABLE IF NOT EXISTS kb_facts(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS kb_edges(source TEXT REFERENCES kb_facts(id),
            target TEXT REFERENCES kb_facts(id), relation TEXT, rationale TEXT,
            PRIMARY KEY(source,target,relation));
        CREATE TABLE IF NOT EXISTS kb_vectors(id TEXT REFERENCES kb_facts(id),
            provider TEXT, vector TEXT, PRIMARY KEY(id,provider));
    ''')
    return db


def citation_status(fact, files):
    citation = fact['citation']
    path = Path(citation['path'])
    if str(path) not in files:
        return 'out_of_scope'
    try:
        if path.is_symlink():
            return 'changed'
        data = path.read_bytes()
        if memory.digest(data) != citation['sha256']:
            return 'changed'
        lines = data.decode('utf-8').splitlines()
        if '\n'.join(lines[citation['start_line']-1:citation['end_line']]) != citation['quote']:
            return 'changed'
        return 'current'
    except (OSError, UnicodeError):
        return 'missing'


def prepare_fact(raw, files):
    if not isinstance(raw, dict):
        raise ValueError('fact must be an object')
    fact = dict(raw)
    if set(fact) - {'id', 'kind', 'summary', 'body', 'citation'}:
        raise ValueError('unknown fact field')
    if fact.get('kind') not in KINDS or not isinstance(fact.get('summary'), str) or not fact['summary'].strip():
        raise ValueError('fact needs valid kind and summary')
    if 'body' in fact and not isinstance(fact['body'], str):
        raise ValueError('body must be text')
    c = fact.get('citation')
    if not isinstance(c, dict) or set(c) != {'path', 'sha256', 'start_line', 'end_line', 'quote'}:
        raise ValueError('citation needs path, sha256, start_line, end_line, quote')
    if not isinstance(c['path'], str) or str(Path(c['path']).resolve()) != c['path']:
        raise ValueError('citation path must be canonical absolute path')
    if (type(c['start_line']) is not int or type(c['end_line']) is not int or
            not 1 <= c['start_line'] <= c['end_line'] or not isinstance(c['quote'], str) or not c['quote'].strip()):
        raise ValueError('citation needs a nonempty quote and valid one-based line bounds')
    if not isinstance(c['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', c['sha256']):
        raise ValueError('citation sha256 must be full lowercase SHA-256')
    if citation_status(fact, files) != 'current':
        raise ValueError('citation is stale, missing, or outside current local-memory scope')
    if c['end_line'] > len(Path(c['path']).read_text().splitlines()):
        raise ValueError('citation line bounds exceed source')
    expected = fact_id(fact)
    if 'id' in fact and fact['id'] != expected:
        raise ValueError('fact ID does not match canonical payload')
    fact['id'] = expected
    return fact


def import_batch(db, batch, files):
    if not isinstance(batch, dict) or set(batch) - {'facts', 'edges'}:
        raise ValueError('batch must contain facts and optional edges')
    if not isinstance(batch.get('facts'), list) or not isinstance(batch.get('edges', []), list):
        raise ValueError('facts and edges must be arrays')
    facts = [prepare_fact(f, files) for f in batch['facts']]
    available = {r[0] for r in db.execute('SELECT id FROM kb_facts')} | {f['id'] for f in facts}
    edges = []
    for edge in batch.get('edges', []):
        if not isinstance(edge, dict) or set(edge) != {'source', 'target', 'relation', 'rationale'}:
            raise ValueError('edge needs source, target, relation, rationale')
        if any(not isinstance(edge[k], str) for k in edge):
            raise ValueError('edge fields must be strings')
        if edge['source'] not in available or edge['target'] not in available or edge['source'] == edge['target']:
            raise ValueError('edge needs two distinct existing or incoming fact IDs')
        if edge['relation'] not in RELATIONS or not edge['rationale'].strip():
            raise ValueError('edge needs valid relation and rationale')
        key = tuple(edge[k] for k in ('source', 'target', 'relation', 'rationale'))
        prior = db.execute('SELECT rationale FROM kb_edges WHERE source=? AND target=? AND relation=?', key[:3]).fetchone()
        if prior and prior[0] != key[3]:
            raise ValueError('conflicting edge rationale')
        if any(old[:3] == key[:3] and old[3] != key[3] for old in edges):
            raise ValueError('conflicting incoming edge rationale')
        edges.append(key)
    with db:
        db.execute('BEGIN IMMEDIATE')
        for edge in edges:
            prior = db.execute('SELECT rationale FROM kb_edges WHERE source=? AND target=? AND relation=?', edge[:3]).fetchone()
            if prior and prior[0] != edge[3]:
                raise ValueError('conflicting edge rationale')
        # Recheck immediately before mutation. Source files are authoritative, never overwritten.
        for fact in facts:
            if citation_status(fact, files) != 'current':
                raise ValueError('source changed during import')
        for fact in facts:
            db.execute('INSERT OR IGNORE INTO kb_facts VALUES (?,?)', (fact['id'], canonical(fact)))
        for edge in edges:
            db.execute('INSERT OR IGNORE INTO kb_edges VALUES (?,?,?,?)', edge)
    return {'fact_ids': [f['id'] for f in facts], 'edges': len(edges)}


def trace(db, fid, files):
    row = db.execute('SELECT payload FROM kb_facts WHERE id=?', (fid,)).fetchone()
    if row is None:
        raise ValueError('unknown fact ID')
    fact = json.loads(row[0])
    return {**fact, 'source_status': citation_status(fact, files),
            'edges': [dict(r) for r in db.execute('SELECT * FROM kb_edges WHERE source=? OR target=? ORDER BY source,target,relation', (fid, fid))]}


def query(db, text, files, limit=10):
    words = re.findall(r'\w+', text.casefold())
    if not words:
        raise ValueError('query needs words')
    matches = []
    for row in db.execute('SELECT id,payload FROM kb_facts ORDER BY id'):
        fact = json.loads(row['payload'])
        content = (fact['summary'] + ' ' + fact.get('body', '')).casefold()
        if all(word in content for word in words) and citation_status(fact, files) == 'current':
            matches.append(fact)
    return matches[:max(1, min(limit, 100))]


def traverse(db, fid, files, hops=2, limit=50, direction='both'):
    if type(hops) is not int or not 0 <= hops <= 5 or not 1 <= limit <= 200:
        raise ValueError('graph bounds: hops 0..5, limit 1..200')
    if direction not in {'both', 'outgoing', 'incoming'}:
        raise ValueError('invalid direction')
    start = trace(db, fid, files)
    if start['source_status'] != 'current':
        raise ValueError('start fact is not current in this scope')
    nodes, frontier, edges = {fid: start}, [fid], {}
    truncated = False
    for _ in range(hops):
        next_frontier = []
        for current in frontier:
            for edge in nodes[current]['edges']:
                if direction == 'outgoing' and edge['source'] != current:
                    continue
                if direction == 'incoming' and edge['target'] != current:
                    continue
                other = edge['target'] if edge['source'] == current else edge['source']
                if other not in nodes:
                    node = trace(db, other, files)
                    if node['source_status'] != 'current':
                        continue
                    if len(nodes) >= limit:
                        truncated = True
                        continue
                    nodes[other] = node
                    next_frontier.append(other)
                edges[(edge['source'], edge['target'], edge['relation'])] = edge
        frontier = next_frontier
    return {'nodes': [{k:v for k,v in node.items() if k != 'edges'} for node in nodes.values()],
            'edges': list(edges.values()), 'truncated': truncated}


def provider():
    """Only the existing loopback Ollama service; never start or pull anything."""
    with local_open('http://127.0.0.1:11434/api/tags', timeout=2) as response:
        models = json.load(response)['models']
    model = next((m for m in models if m['name'] == 'nomic-embed-text:latest'), None)
    if model is None:
        raise ValueError('semantic unavailable: installed nomic-embed-text:latest required')
    return 'ollama:nomic-embed-text:latest:' + model['digest']


def embed(text):
    request = urllib.request.Request('http://127.0.0.1:11434/api/embeddings',
        data=json.dumps({'model': 'nomic-embed-text:latest', 'prompt': text}).encode(),
        headers={'Content-Type': 'application/json'})
    with local_open(request, timeout=30) as response:
        vector = json.load(response)['embedding']
    if not vector or any(type(x) not in (float, int) or not math.isfinite(x) for x in vector):
        raise ValueError('provider returned invalid embedding')
    norm = math.sqrt(sum(x*x for x in vector))
    if not norm:
        raise ValueError('provider returned zero embedding')
    return [x/norm for x in vector]


def semantic(db, text, files, limit=10):
    if not text.strip():
        raise ValueError('query must not be empty')
    key, results = provider(), []
    q = embed('search_query: ' + text)
    updates = []
    for row in db.execute('SELECT id,payload FROM kb_facts ORDER BY id'):
        fact = json.loads(row['payload'])
        if citation_status(fact, files) != 'current':
            continue
        cached = db.execute('SELECT vector FROM kb_vectors WHERE id=? AND provider=?', (row['id'], key)).fetchone()
        vec = json.loads(cached[0]) if cached else embed('search_document: ' + fact['summary'] + '\n' + fact.get('body', ''))
        if len(vec) != len(q):
            raise ValueError('embedding dimension mismatch')
        if not cached:
            updates.append((row['id'], key, canonical(vec)))
        results.append({**fact, 'score': sum(a*b for a,b in zip(q, vec))})
    if provider() != key:
        raise ValueError('embedding model changed during query')
    with db:
        db.executemany('INSERT OR REPLACE INTO kb_vectors VALUES (?,?,?)', updates)
    return {'provider': key, 'matches': sorted(results, key=lambda r: -r['score'])[:max(1, min(limit, 100))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['import', 'prepare', 'query', 'trace', 'traverse', 'semantic', 'status'])
    parser.add_argument('value', nargs='?', help='JSON batch path, query text, or fact ID')
    parser.add_argument('--cwd', type=Path, default=Path.cwd())
    parser.add_argument('--home', type=Path, default=Path(os.environ.get('GEMINI_HOME', Path.home()/'.gemini')))
    parser.add_argument('--claude-home', type=Path, default=Path.home()/'.claude')
    parser.add_argument('--all-claude', action='store_true')
    parser.add_argument('--limit', type=int, default=50)
    parser.add_argument('--hops', type=int, default=2)
    parser.add_argument('--direction', choices=['both', 'outgoing', 'incoming'], default='both')
    args = parser.parse_args()
    try:
        args.home, args.claude_home = args.home.expanduser().resolve(), args.claude_home.expanduser().resolve()
        files, _, cache = memory.sources(args)
        cache = cache.with_name(cache.stem + '-knowledge.sqlite')
        if not cache.resolve().is_relative_to(args.home) or cache.resolve().is_relative_to(args.claude_home):
            raise ValueError('cache must remain in Gemini home and outside Claude home')
        with closing(connect(cache)) as db:
            if args.command in {'import', 'prepare'}:
                batch = json.loads(Path(args.value).read_text())
                result = (import_batch(db, batch, files) if args.command == 'import' else
                          {'facts': [prepare_fact(f, files) for f in batch['facts']], 'edges': batch.get('edges', [])})
            elif args.command == 'query':
                result = {'matches': query(db, args.value or '', files, args.limit)}
            elif args.command == 'trace':
                result = trace(db, args.value, files)
            elif args.command == 'traverse':
                result = traverse(db, args.value, files, args.hops, args.limit, args.direction)
            elif args.command == 'semantic':
                result = semantic(db, args.value or '', files, args.limit)
            else:
                try:
                    availability = {'available': True, 'provider': provider()}
                except (OSError, ValueError, KeyError):
                    availability = {'available': False, 'reason': 'existing local embedding provider/model unavailable'}
                result = {'facts': db.execute('SELECT count(*) FROM kb_facts').fetchone()[0], 'semantic': availability}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

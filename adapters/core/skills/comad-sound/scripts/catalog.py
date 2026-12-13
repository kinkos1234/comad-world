#!/usr/bin/env python3
"""Read compatible original catalogs or register local audio in an owned catalog."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import wave

SCHEMA = '''CREATE TABLE IF NOT EXISTS tracks (
id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
title TEXT NOT NULL, artist TEXT NOT NULL, source TEXT NOT NULL, source_url TEXT NOT NULL,
license TEXT NOT NULL, attribution_required INTEGER NOT NULL, duration_s REAL,
sample_rate INTEGER, channels INTEGER, sha256 TEXT NOT NULL, mood_tags TEXT, scene_tags TEXT);
CREATE TABLE IF NOT EXISTS astra_catalog (version INTEGER NOT NULL);'''


def query(db, kind='all', term='', min_dur=0, max_dur=None, no_attr=False):
    connection = sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)
    connection.row_factory = sqlite3.Row
    clauses, values = ['duration_s >= ?'], [min_dur]
    if kind != 'all':
        clauses.append('kind = ?')
        values.append(kind)
    if max_dur is not None:
        clauses.append('duration_s <= ?')
        values.append(max_dur)
    if no_attr:
        clauses.append('attribution_required = 0')
    for word in term.casefold().split():
        clauses.append("instr(lower(coalesce(title,'') || ' ' || coalesce(artist,'') || ' ' || coalesce(mood_tags,'') || ' ' || coalesce(scene_tags,'')), ?) > 0")
        values.append(word)
    try:
        return [dict(row) for row in connection.execute('SELECT * FROM tracks WHERE ' + ' AND '.join(clauses) + ' ORDER BY duration_s, id', values)]
    finally:
        connection.close()


def metadata(path):
    if path.suffix.lower() == '.wav':
        with wave.open(str(path), 'rb') as audio:
            return audio.getnframes() / audio.getframerate(), audio.getframerate(), audio.getnchannels()
    result = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,sample_rate,channels', '-of', 'json', str(path)], capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    stream = next(s for s in data['streams'] if s.get('codec_type') == 'audio')
    return float(data['format']['duration']), int(stream['sample_rate']), int(stream['channels'])


def register(db, path, record):
    db, path = db.resolve(), path.resolve(strict=True)
    if '.claude' in db.parts:
        raise ValueError('Original Claude catalogs are read-only')
    if record.get('kind') not in ('bgm', 'sfx'):
        raise ValueError('kind must be bgm or sfx')
    required = ('title', 'artist', 'source', 'source_url', 'license')
    if any(not isinstance(record.get(k), str) or not record[k].strip() for k in required):
        raise ValueError('Source, title, artist, source_url and license are required')
    if type(record.get('attribution_required')) not in (bool, int) or record['attribution_required'] not in (0, 1):
        raise ValueError('Explicit attribution_required 0 or 1 required')
    duration, rate, channels = metadata(path)
    if duration <= 0:
        raise ValueError('Empty audio')
    if db.exists():
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as check:
            if not check.execute("SELECT 1 FROM sqlite_master WHERE name='astra_catalog'").fetchone():
                raise ValueError('Refusing mutation of a foreign catalog')
    db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db)) as connection, connection:
        connection.executescript(SCHEMA)
        if not connection.execute('SELECT 1 FROM astra_catalog').fetchone():
            connection.execute('INSERT INTO astra_catalog VALUES (1)')
        fields = ['path', 'kind', *required, 'attribution_required', 'duration_s', 'sample_rate', 'channels', 'sha256', 'mood_tags', 'scene_tags']
        values = [str(path), record['kind'], *(record[k] for k in required), int(record['attribution_required']), duration, rate, channels, hashlib.sha256(path.read_bytes()).hexdigest(), record.get('mood_tags', ''), record.get('scene_tags', '')]
        connection.execute('INSERT INTO tracks (' + ','.join(fields) + ') VALUES (' + ','.join('?' for _ in fields) + ')', values)
    return {'path': str(path), 'duration_s': duration, 'sha256': values[-3]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    search = commands.add_parser('query')
    search.add_argument('--db', type=Path, required=True)
    search.add_argument('--kind', choices=['all', 'bgm', 'sfx'], default='all')
    search.add_argument('--term', default='')
    search.add_argument('--min-dur', type=float, default=0)
    search.add_argument('--max-dur', type=float)
    search.add_argument('--no-attr', action='store_true')
    add = commands.add_parser('register')
    add.add_argument('--db', type=Path, required=True)
    add.add_argument('--file', type=Path, required=True)
    add.add_argument('--metadata', type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == 'query':
            result = query(args.db, args.kind, args.term, args.min_dur, args.max_dur, args.no_attr)
        else:
            result = register(args.db, args.file, json.loads(args.metadata.read_text()))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError, wave.Error, KeyError, StopIteration) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()

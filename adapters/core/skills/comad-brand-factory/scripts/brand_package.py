#!/usr/bin/env python3
"""Scaffold a brief; package only checksum-bound, reviewed deliverables."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reject_symlinks(path):
    path = Path(path).absolute()
    for component in (*reversed(path.parents), path):
        if component.is_symlink():
            raise ValueError('Symlink scaffold component refused: ' + str(component))


def scaffold(root):
    root = Path(root).absolute()
    directories = ('assets/images', 'assets/cards', 'assets/video', 'assets/web', 'deliverables')
    defaults = {
        'brief.md': '# Brief\n\nBrand, audience, message, requested outputs, formats and constraints.\n',
        'brand-dna.md': '# Brand DNA\n\nDefine positioning, tone, audience, palette, typography and exclusions before production.\n',
        'DESIGN.md': '# Design tokens\n\nRecord exact colors, fonts, spacing, composition and channel specifications.\n',
        'brand-qa.json': json.dumps({'version': 1, 'assets': []}, indent=2) + '\n',
    }
    # Preflight every destination before creating anything, including dangling links.
    for path in (root, *(root / d for d in directories), *(root / n for n in defaults)):
        reject_symlinks(path)
    root.mkdir(parents=True, exist_ok=True)
    for directory in directories:
        reject_symlinks(root / directory)
        (root / directory).mkdir(parents=True, exist_ok=True)
    for name, content in defaults.items():
        path = root / name
        reject_symlinks(path)
        try:
            with path.open('x') as target:
                target.write(content)
        except FileExistsError:
            if path.is_symlink() or not path.is_file():
                raise ValueError('Scaffold default is not a regular file: ' + str(path))


def package(root, output):
    root = root.resolve()
    directory = root / 'deliverables'
    if directory.is_symlink():
        raise ValueError('deliverables must not be a symlink')
    files = sorted(p for p in directory.rglob('*') if p.is_file())
    if not files:
        raise ValueError('No deliverables')
    records = json.loads((root / 'brand-qa.json').read_text())['assets']
    indexed = {r['path']: r for r in records}
    if len(indexed) != len(records):
        raise ValueError('Duplicate QA paths')
    manifest = []
    blobs = {}
    for path in files:
        if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != root.parent):
            raise ValueError('Symlink deliverable refused')
        relative = path.relative_to(directory).as_posix()
        if relative in ('MANIFEST.json', 'INDEX.md'):
            raise ValueError('Reserved package filename: ' + relative)
        record = indexed.get(relative, {})
        blob = path.read_bytes()
        if not blob:
            raise ValueError('Empty deliverable: ' + relative)
        sha = hashlib.sha256(blob).hexdigest()
        if record.get('sha256') != sha or record.get('qa') != 'PASS' or record.get('taste') != 'PASS':
            raise ValueError('Missing, stale or failed QA: ' + relative)
        if any(not isinstance(record.get(k), str) or not record[k].strip() for k in ('evidence', 'usage')):
            raise ValueError('Evidence and usage required: ' + relative)
        manifest.append({'path': relative, 'bytes': len(blob), 'sha256': sha,
                         'usage': record['usage'], 'evidence': record['evidence']})
        blobs[relative] = blob
    if set(indexed) != set(blobs):
        raise ValueError('QA contains missing/unshipped assets')
    if output.resolve().is_relative_to(root):
        raise ValueError('Place archive outside project to avoid packaging itself')
    if output.exists():
        raise ValueError('Archive exists; choose a new output')
    blobs['MANIFEST.json'] = (json.dumps({'version': 1, 'assets': manifest}, ensure_ascii=False, indent=2) + '\n').encode()
    blobs['INDEX.md'] = ('# Deliverables\n\n' + '\n'.join('- ' + r['path'] + ': ' + r['usage'] for r in manifest) + '\n').encode()
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, blob in sorted(blobs.items()):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, blob)
    return {'archive': str(output), 'sha256': digest(output), 'assets': len(manifest)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['scaffold', 'package'])
    parser.add_argument('root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'scaffold':
            scaffold(args.root)
        elif args.output:
            print(json.dumps(package(args.root, args.output)))
        else:
            parser.error('package requires --output')
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()

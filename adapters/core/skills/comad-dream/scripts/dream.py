#!/usr/bin/env python3
"""Conservative, transactional maintenance for Codex-owned Markdown memory."""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import uuid
from urllib.parse import quote, unquote

MAX_FILES = 200
MAX_BYTES = 1024 * 1024
MAX_LINES = 8000
NAME = re.compile(r'^[\w][\w .-]*\.md$', re.UNICODE)
LINK = re.compile(r'(?<!!)\[[^\]\n]*\]\((<[^>\n]+>|[^\s)]+)(?:\s+"[^"\n]*")?\)')
WIKI = re.compile(r'\[\[([^\]#|\n]+)(#[^\]|\n]*)?(\|[^\]\n]*)?\]\]')
RUN_ID = re.compile(r'^\d{8}T\d{12}Z-[a-f0-9]{8}$')


class DreamError(ValueError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def no_symlinks(path):
    path = Path(os.path.abspath(os.path.expanduser(str(path))))
    for part in [*reversed(path.parents), path]:
        if part.is_symlink():
            raise DreamError('Symlinks are not allowed: ' + str(part))
    return path


def safe_directory(directory, home):
    home = no_symlinks(home)
    directory = no_symlinks(directory)
    if '.claude' in directory.parts or '.claude' in home.parts:
        raise DreamError('Claude-owned paths are forbidden')
    owned = home / '.comad' / 'astra' / 'memory'
    project = directory.name == 'memory' and directory.parent.name == '.comad'
    personal = directory.parent == owned and directory.name not in ('.', '..')
    if not (project or personal):
        raise DreamError('Directory must be project .comad/memory or Codex home {{COMAD_STATE_REL}}/memory/<key>')
    if not directory.is_dir():
        raise DreamError('Memory directory does not exist')
    return directory


def basename(name):
    if not isinstance(name, str) or not NAME.fullmatch(name) or '..' in name:
        raise DreamError('Unsafe Markdown basename: ' + repr(name))
    return name


def read_regular(path):
    no_symlinks(path)
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise DreamError('Not a bounded regular file: ' + str(path))
        with os.fdopen(fd, 'rb', closefd=False) as source:
            data = source.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise DreamError('File exceeds 1 MiB: ' + str(path))
        return data
    finally:
        os.close(fd)


def snapshot(directory):
    result = {}
    entries = sorted(directory.iterdir())
    for entry in entries:
        if entry.is_symlink():
            raise DreamError('Symlink entry rejected: ' + str(entry))
        if entry.suffix.lower() != '.md':
            continue
        if not entry.is_file():
            raise DreamError('Markdown entry is not a file: ' + entry.name)
        basename(entry.name)
        data = read_regular(entry)
        try:
            data.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise DreamError('Markdown must be UTF-8: ' + entry.name) from exc
        result[entry.name] = data
        if len(result) > MAX_FILES:
            raise DreamError('More than 200 live Markdown files')
    if sum(len(data.splitlines()) for data in result.values()) > MAX_LINES:
        raise DreamError('More than 8000 live Markdown lines')
    return result


def hashes(files):
    return {name: digest(data) for name, data in sorted(files.items())}


def local_target(target):
    target = target[1:-1] if target.startswith('<') and target.endswith('>') else target
    if target.startswith(('#', '/', '//')) or re.match(r'^[a-zA-Z][\w+.-]*:', target):
        return None
    path = unquote(target.split('#', 1)[0].split('?', 1)[0])
    return path if path.lower().endswith('.md') else None


def references(text):
    for match in LINK.finditer(text):
        yield match.group(1), match.start()
    for match in WIKI.finditer(text):
        target = match.group(1)
        if not target.lower().endswith('.md'):
            target += '.md'
        yield target + (match.group(2) or ''), match.start()


def describe(directory, files):
    groups = {}
    dangling = []
    for name, data in files.items():
        if name != 'MEMORY.md':
            groups.setdefault(data, []).append(name)
        text = data.decode('utf-8')
        for destination, position in references(text):
            target = local_target(destination)
            if target:
                path = no_symlinks(directory / target)
                # Outside links are reported, never traversed or read.
                inside = path == directory or directory in path.parents
                if not inside or not path.is_file():
                    dangling.append({'file': name, 'target': destination,
                                     'line': text[:position].count('\n') + 1})
    duplicates = [sorted(names) for names in groups.values() if len(names) > 1]
    return {'files': {name: {'sha256': digest(data), 'linecount': len(data.splitlines()), 'bytes': len(data)}
                      for name, data in sorted(files.items())},
            'duplicate_groups': sorted(duplicates), 'dangling_links': dangling,
            'review_needed': ([{'file': name, 'reason': 'long_file', 'linecount': len(data.splitlines())}
                               for name, data in sorted(files.items()) if name != 'MEMORY.md' and len(data.splitlines()) > 150]
                              + [{'file': item['file'], 'reason': 'dangling_link', 'target': item['target']} for item in dangling]),
            'long_files': [name for name, data in sorted(files.items()) if name != 'MEMORY.md' and len(data.splitlines()) > 150],
            'stats': {'files': len(files), 'lines': sum(len(x.splitlines()) for x in files.values()),
                      'duplicate_groups': len(duplicates), 'duplicate_files': sum(len(g) - 1 for g in duplicates),
                      'dangling_links': len(dangling)}}


def atomic_write(path, data):
    no_symlinks(path)
    if path.exists() and not path.is_file():
        raise DreamError('Refusing non-file write: ' + str(path))
    fd, temporary = tempfile.mkstemp(prefix='.dream-tmp-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        parent_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(parent_fd)
        finally:
            os.close(parent_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def json_write(path, value):
    atomic_write(path, (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))


def state_directory(directory):
    state = no_symlinks(directory / '.dream')
    state.mkdir(exist_ok=True, mode=0o700)
    runs = no_symlinks(state / 'runs')
    runs.mkdir(exist_ok=True, mode=0o700)
    return state


@contextlib.contextmanager
def locked(directory):
    state = state_directory(directory)
    lock = no_symlinks(state / 'lock')
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise DreamError('Lock must be a regular file')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise DreamError('Another memory maintenance operation is running') from exc
        yield state
    finally:
        os.close(fd)


def journals(state):
    found = []
    for path in sorted((state / 'runs').iterdir()):
        no_symlinks(path)
        if not path.is_dir() or not RUN_ID.fullmatch(path.name):
            raise DreamError('Unexpected maintenance run entry: ' + str(path))
        manifest = path / 'manifest.json'
        if not manifest.exists():
            found.append({'run': path.name, 'status': 'incomplete_backup'})
            continue
        value = json.loads(read_regular(manifest))
        if value.get('status') not in ('applied', 'restored', 'rolled_back'):
            found.append({'run': path.name, 'status': value.get('status', 'unknown')})
    return found


def rewrite_links(text, redirects):
    def replace(match):
        original = match.group(1)
        target = local_target(original)
        if target is None:
            return match.group(0)
        normalized = os.path.normpath(target)
        if normalized not in redirects:
            return match.group(0)
        raw = original[1:-1] if original.startswith('<') else original
        suffix_match = re.search(r'[?#]', raw)
        suffix = raw[suffix_match.start():] if suffix_match else ''
        replacement = quote(redirects[normalized], safe='/') + suffix
        offset = match.start(1) - match.start()
        return match.group(0)[:offset] + replacement + match.group(0)[offset + len(original):]
    def replace_wiki(match):
        target = match.group(1)
        normalized = os.path.normpath(target if target.lower().endswith('.md') else target + '.md')
        if normalized not in redirects:
            return match.group(0)
        return '[[' + redirects[normalized] + (match.group(2) or '') + (match.group(3) or '') + ']]'
    return WIKI.sub(replace_wiki, LINK.sub(replace, text))


def index_repair(files):
    text = files.get('MEMORY.md', b'').decode('utf-8')
    linked = {os.path.normpath(t) for destination, _ in references(text) if (t := local_target(destination))}
    missing = [name for name in sorted(files) if name != 'MEMORY.md' and name not in linked]
    if missing:
        text += ('\n' if text and not text.endswith('\n') else '') + '\n'
        text += '\n'.join('- [' + name[:-3] + '](' + quote(name, safe='') + ')' for name in missing) + '\n'
        files['MEMORY.md'] = text.encode('utf-8')
    return len(missing)


def load_plan(plan):
    if plan is None:
        return None
    if isinstance(plan, (str, Path)):
        plan = json.loads(read_regular(Path(plan)))
    if not isinstance(plan, dict) or set(plan) - {'expected', 'writes', 'archives', 'remap', 'index_edits'}:
        raise DreamError('Plan must contain only expected, writes, archives, remap, index_edits')
    if not isinstance(plan.get('expected'), dict) or not isinstance(plan.get('writes', {}), dict) or not isinstance(plan.get('archives', []), list):
        raise DreamError('Invalid plan structure')
    return plan


def desired_files(before, report, run_id, plan):
    after = dict(before)
    redirects = {}
    archived = {}
    if plan is None:
        for group in report['duplicate_groups']:
            keep = group[0]
            for name in group[1:]:
                archived[name] = after.pop(name)
                redirects[name] = keep
    else:
        expected = plan['expected']
        for name in expected:
            basename(name)
        if expected != hashes(before):
            raise DreamError('Plan expected hashes must match every live input file exactly; rescan and replan')
        archive_names = plan.get('archives', [])
        if len(archive_names) != len(set(archive_names)):
            raise DreamError('Duplicate archive names')
        for name in archive_names:
            basename(name)
            if name == 'MEMORY.md' or name not in before:
                raise DreamError('Cannot archive index or missing file: ' + name)
            if name in plan.get('writes', {}):
                raise DreamError('Cannot both archive and write a file: ' + name)
            archived[name] = after.pop(name)
            redirects[name] = 'archives/' + run_id + '/' + name
        for name, content in plan.get('writes', {}).items():
            basename(name)
            if name == 'MEMORY.md':
                raise DreamError('MEMORY.md prose is preserved; it cannot be replaced by a plan')
            if not isinstance(content, str):
                raise DreamError('Plan writes must be text')
            after[name] = content.encode('utf-8')
            if name in before and before[name] != after[name]:
                archived[name] = before[name]
        remap = plan.get('remap', {})
        if not isinstance(remap, dict):
            raise DreamError('Plan remap must be an object')
        for old, new in remap.items():
            basename(old)
            basename(new)
            if old not in archive_names or new not in after:
                raise DreamError('Remap must connect an archived file to a surviving file')
            redirects[old] = new
        edits = plan.get('index_edits', [])
        if not isinstance(edits, list):
            raise DreamError('index_edits must be an array')
        for edit in edits:
            if not isinstance(edit, dict) or set(edit) != {'old', 'new'}:
                raise DreamError('index_edits entries require old and new')
            old, new = edit['old'], edit['new']
            if not isinstance(old, str) or not isinstance(new, str) or not old:
                raise DreamError('index_edits require a nonempty old string and text new value')
            if not (LINK.fullmatch(old) or WIKI.fullmatch(old)) or (new and not (LINK.fullmatch(new) or WIKI.fullmatch(new))):
                raise DreamError('index_edits may only replace or remove complete Markdown or wiki links')
            index = after.get('MEMORY.md', b'').decode('utf-8')
            if index.count(old) != 1:
                raise DreamError('index_edits old link must occur exactly once')
            after['MEMORY.md'] = index.replace(old, new, 1).encode('utf-8')
            if 'MEMORY.md' in before and before['MEMORY.md'] != after['MEMORY.md']:
                archived['MEMORY.md'] = before['MEMORY.md']
    for name in list(after):
        after[name] = rewrite_links(after[name].decode('utf-8'), redirects).encode('utf-8')
    added = index_repair(after)
    if len(after) > MAX_FILES or any(len(data) > MAX_BYTES for data in after.values()) or sum(len(data.splitlines()) for data in after.values()) > MAX_LINES:
        raise DreamError('Result exceeds bounded scan limits')
    return after, archived, added


def verify_snapshot(directory, expected):
    if hashes(snapshot(directory)) != expected:
        raise DreamError('Live files changed since scan; no overwrite permitted')


def assert_current(directory, name, expected):
    path = no_symlinks(directory / name)
    present = path.exists()
    if (expected is None and present) or (expected is not None and (not present or read_regular(path) != expected)):
        raise DreamError('Concurrent modification before mutation: ' + name)


def apply_content(directory, previous, desired):
    for name in sorted(desired):
        if previous.get(name) != desired[name]:
            assert_current(directory, name, previous.get(name))
            atomic_write(directory / name, desired[name])
    for name in sorted(set(previous) - set(desired)):
        assert_current(directory, name, previous[name])
        (directory / name).unlink()


def rollback_content(directory, before, after):
    # Refuse to clobber unrelated changes even while recovering a normal error.
    current = snapshot(directory)
    for name in set(before) | set(after) | set(current):
        if current.get(name) not in (before.get(name), after.get(name)):
            raise DreamError('Concurrent change prevents rollback: ' + name)
    apply_content(directory, current, before)
    verify_snapshot(directory, hashes(before))


def run(directory, home=None, plan=None, apply=False):
    home = home or os.environ.get('GEMINI_HOME', str(Path.home() / '.gemini'))
    directory = safe_directory(directory, home)
    with locked(directory) as state:
        interrupted = journals(state)
        before = snapshot(directory)
        report = describe(directory, before)
        report.update({'directory': str(directory), 'mode': 'apply' if apply else 'scan', 'interrupted_journals': interrupted})
        if not apply:
            return report
        if interrupted:
            raise DreamError('Interrupted journal requires inspection before applying: ' + json.dumps(interrupted))
        plan = load_plan(plan)
        run_id = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '-' + uuid.uuid4().hex[:8]
        after, archived, index_added = desired_files(before, report, run_id, plan)
        changed = [name for name in sorted(after) if after[name] != before.get(name)]
        report['stats'].update({'written_files': len(changed), 'archived_files': len(archived), 'index_links_added': index_added})
        if before == after:
            report.update({'status': 'unchanged', 'run': None})
            return report
        verify_snapshot(directory, hashes(before))
        run_dir = state / 'runs' / run_id
        run_dir.mkdir(mode=0o700)
        backup = run_dir / 'backup'
        backup.mkdir(mode=0o700)
        for name, data in before.items():
            atomic_write(backup / name, data)
            if read_regular(backup / name) != data:
                raise DreamError('Backup verification failed')
        manifest = {'version': 1, 'run': run_id, 'directory': str(directory), 'status': 'prepared',
                    'before': hashes(before), 'after': hashes(after), 'archived': {}, 'written': changed}
        if archived:
            archive_root = no_symlinks(directory / 'archives')
            archive_root.mkdir(exist_ok=True)
            archive_dir = archive_root / run_id
            archive_dir.mkdir()
            for name, data in archived.items():
                atomic_write(archive_dir / name, data)
                if read_regular(archive_dir / name) != data:
                    raise DreamError('Archive verification failed')
                manifest['archived'][name] = {'path': 'archives/' + run_id + '/' + name, 'sha256': digest(data), 'source': name}
            json_write(archive_dir / 'provenance.json', {'run': run_id, 'files': manifest['archived']})
        json_write(run_dir / 'manifest.json', manifest)
        verify_snapshot(directory, hashes(before))
        try:
            apply_content(directory, before, after)
            verify_snapshot(directory, hashes(after))
            manifest['status'] = 'applied'
            json_write(run_dir / 'manifest.json', manifest)
        except Exception:
            rollback_content(directory, before, after)
            manifest['status'] = 'rolled_back'
            json_write(run_dir / 'manifest.json', manifest)
            raise
        post_report = describe(directory, after)
        report.update({'status': 'applied', 'run': run_id, 'backup': str(backup), 'after': post_report, 'review_needed': post_report['review_needed']})
        return report


def restore(directory, home, run_id):
    directory = safe_directory(directory, home)
    if not RUN_ID.fullmatch(run_id):
        raise DreamError('Invalid run ID')
    with locked(directory) as state:
        manifest_path = no_symlinks(state / 'runs' / run_id / 'manifest.json')
        manifest = json.loads(read_regular(manifest_path))
        if manifest.get('directory') != str(directory) or manifest.get('run') != run_id or manifest.get('version') != 1:
            raise DreamError('Invalid manifest identity')
        if manifest.get('status') != 'applied':
            raise DreamError('Only a completed apply can be restored; interrupted journals require inspection')
        for name in set(manifest['before']) | set(manifest['after']):
            basename(name)
        verify_snapshot(directory, manifest['after'])
        before = {name: read_regular(manifest_path.parent / 'backup' / name) for name in manifest['before']}
        if hashes(before) != manifest['before']:
            raise DreamError('Backup integrity mismatch')
        current = snapshot(directory)
        manifest['status'] = 'restoring'
        json_write(manifest_path, manifest)
        try:
            verify_snapshot(directory, manifest['after'])
            apply_content(directory, current, before)
            verify_snapshot(directory, manifest['before'])
            manifest['status'] = 'restored'
            json_write(manifest_path, manifest)
        except Exception:
            rollback_content(directory, current, before)
            manifest['status'] = 'applied'
            json_write(manifest_path, manifest)
            raise
        return {'status': 'restored', 'run': run_id, 'directory': str(directory), 'stats': {'restored_files': sum(current.get(name) != data for name, data in before.items()), 'removed_created_files': len(set(current) - set(before))}, 'archives_retained': True, 'backup_retained': True}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('scan', 'apply', 'restore'))
    parser.add_argument('--directory', required=True)
    parser.add_argument('--home', default=os.environ.get('GEMINI_HOME', str(Path.home() / '.gemini')))
    parser.add_argument('--plan', help='JSON plan; expected must cover all live Markdown files')
    parser.add_argument('--run', help='Completed run ID to restore')
    args = parser.parse_args(argv)
    try:
        if args.command == 'restore':
            if not args.run or args.plan:
                raise DreamError('Restore requires --run and does not accept --plan')
            result = restore(args.directory, args.home, args.run)
        else:
            if args.run or (args.plan and args.command != 'apply'):
                raise DreamError('--run is restore-only; --plan is apply-only')
            result = run(args.directory, args.home, args.plan, args.command == 'apply')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'status': 'error', 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())

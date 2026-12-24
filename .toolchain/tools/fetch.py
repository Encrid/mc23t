# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import fnmatch
import hashlib
import http.client
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import dependencies
import shared
from shared import die, expand, located

if os.name == 'nt':
    import msvcrt
else:
    import fcntl


STAMP = 'fetched.txt'
MIRRORS = 'zig-mirrors.txt'
RENAMING = 60


def zig_found(zig):
    folder = shared.zig_folder(zig)
    stamp = folder / STAMP
    pinned = {archive['sha256'] for archive in zig['archives'].values()}
    if not stamp.is_file() or stamp.read_text(encoding='utf-8') not in pinned:
        return None
    found = [p for p in folder.glob('*/zig*') if p.name in ('zig', 'zig.exe')]
    version = found and subprocess.run([str(found[0]), 'version'], capture_output=True, text=True).stdout.strip()
    return found[0].as_posix() if version == zig['version'] else None


def llvm_folder(llvm):
    return shared.HERE / llvm['folder'].format(version=llvm['version'])


def llvm_found(llvm):
    folder = llvm_folder(llvm)
    stamp = folder / STAMP
    pinned = {archive['sha256'] for archive in llvm['archives'].values()}
    if not stamp.is_file() or stamp.read_text(encoding='utf-8') not in pinned:
        return None
    found = [path for path in folder.glob('*/bin/clang*') if path.name in ('clang', 'clang.exe')]
    return found[0].parent.as_posix() if found else None


def fetch_llvm(config, home):
    llvm = config['llvm']
    archive = llvm['archives'].get(home) or die('LLVM is pinned for %s only' % ', '.join(llvm['archives']))
    url = llvm['url'].format(version=llvm['version'], file=archive['file'])
    folder = llvm_folder(llvm)
    with one_run(folder):
        if not llvm_found(llvm):
            made_whole(url, archive['sha256'], folder, config['fetch'], lambda: llvm_found(llvm), llvm['keep'])
    return llvm_found(llvm) or die('the archive holds no clang %s' % llvm['version'])


def archive_folder(fetch):
    asked = ['git', 'rev-parse', '--path-format=absolute', '--show-toplevel', '--git-common-dir']
    said = subprocess.run(asked, cwd=shared.HERE, capture_output=True, text=True) if shutil.which('git') else None
    top, common = (said.stdout.split('\n') + ['', ''])[:2] if said and said.returncode == 0 else ('', '')
    own = top and Path(top).resolve() == shared.HERE.resolve()
    return (Path(common).parent if own else shared.HERE) / fetch['archives']


def fetched(url, digest, folder, fetch, keep=None, mirrors=None):
    archive = shared_archive(url, digest, archive_folder(fetch) / digest, fetch, mirrors)
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    unpacked(archive, folder, keep)


@contextlib.contextmanager
def one_run(folder):
    folder.parent.mkdir(parents=True, exist_ok=True)
    with open(folder.with_name(folder.name + '.lock'), 'a+b') as lock:
        lock_file(lock)
        yield


def made_whole(url, digest, folder, fetch, found, keep=None, mirrors=None):
    archive = shared_archive(url, digest, archive_folder(fetch) / digest, fetch, mirrors)
    fresh, old = (folder.with_name(folder.name + end) for end in ('.new', '.old'))
    for left in (fresh, old):
        if left.exists():
            shutil.rmtree(left)
    if is_whole(archive, folder, keep):
        part = folder / (STAMP + '.part')
        part.write_text(digest, encoding='utf-8')
        part.replace(folder / STAMP)
        if found():
            return
    fresh.mkdir()
    unpacked(archive, fresh, keep)
    (fresh / STAMP).write_text(digest, encoding='utf-8')
    if folder.exists():
        given_name(folder, old)
    given_name(fresh, folder)
    shutil.rmtree(old, ignore_errors=True)


def is_whole(archive, folder, keep):
    return folder.is_dir() and all(has_size(folder / name, size) for name, size in packed_files(archive)
                                   if wanted(name, keep))


def has_size(path, size):
    return os.path.lexists(path) if size is None else path.is_file() and path.stat().st_size == size


def packed_files(archive):
    if archive.suffix != '.zip':
        with tarfile.open(archive) as packed:
            return [(member.name, member.size if member.isreg() else None) for member in packed if not member.isdir()]
    with zipfile.ZipFile(archive) as zipped:
        return [(member.filename, member.file_size) for member in zipped.infolist() if not member.is_dir()]


def given_name(folder, new):
    end = time.monotonic() + RENAMING
    while True:
        try:
            return folder.rename(new)
        except PermissionError:
            if time.monotonic() > end:
                die('%s cannot get the name %s: a program uses a file of it, or you cannot '
                    'write there. Stop that program or change the rights, and run fetch again'
                    % (folder.as_posix(), new.name))
        time.sleep(0.2)


def shared_archive(url, digest, folder, fetch, mirrors=None):
    path = folder / url.rsplit('/', 1)[1]
    part = path.with_name(path.name + '.part')
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / 'lock', 'a+b') as lock:
        lock_file(lock)
        if path.is_file() and digest_of(path) != digest:
            path.unlink()
            print('%s in the archives has a different sha256: downloading it again' % path.name, file=sys.stderr,
                  flush=True)
        if mirrors and not path.is_file():
            any(mirrored(address, path, digest, fetch) for address in mirrors())
        kept = size_of(part) > 0
        while not path.is_file():
            had = size_of(part)
            print('downloading %s from byte %d' % (path.name, had), file=sys.stderr, flush=True)
            if not downloaded(url, part, had, fetch['timeout']):
                now = size_of(part)
                if now == had:
                    die('%s stops at %d bytes: run fetch again' % (path.name, now))
                continue
            found = digest_of(part)
            if found != digest:
                part.unlink()
                if kept:
                    kept = False
                    continue
                die('%s is not what the maker publishes: its sha256 is %s' % (path.name, found))
            part.replace(path)
    return path


def size_of(path):
    return path.stat().st_size if path.is_file() else 0


def mirrors_of(zig, fetch, file):
    kept = archive_folder(fetch) / MIRRORS
    if not kept.is_file() or time.time() - kept.stat().st_mtime > fetch['mirrors_age']:
        kept.parent.mkdir(parents=True, exist_ok=True)
        part = kept.with_name('%s.%d.part' % (kept.name, os.getpid()))
        try:
            if mirror_gives(zig['mirrors'], part, 0, fetch) and mirror_lines(part):
                part.replace(kept)
            part.unlink(missing_ok=True)
        except OSError as error:
            print('the list of the mirrors stays as it is: %s' % error, file=sys.stderr, flush=True)
    lines = mirror_lines(kept)
    return ['%s/%s?source=%s' % (line, file, zig['source']) for line in random.sample(lines, len(lines))]


def mirror_lines(path):
    try:
        lines = path.read_text(encoding='utf-8', errors='replace').split()
    except OSError:
        return []
    return [line for line in lines if line.startswith('https://') and line.isascii()]


def mirrored(url, path, digest, fetch):
    part = path.with_name(path.name + '.part')
    had = size_of(part)
    print('downloading %s from byte %d' % (url, had), file=sys.stderr, flush=True)
    if not mirror_gives(url, part, had, fetch):
        print('the mirror does not give %s' % path.name, file=sys.stderr, flush=True)
        return False
    if digest_of(part) == digest:
        part.replace(path)
        return True
    part.unlink()
    print('the mirror gives %s with a different sha256' % path.name, file=sys.stderr, flush=True)
    return had > 0 and mirrored(url, path, digest, fetch)


def mirror_gives(url, part, had, fetch):
    try:
        return downloaded(url, part, had, fetch['mirror_timeout'], fetch['mirror_rate'], fetch['mirror_size'])
    except (urllib.error.HTTPError, ValueError):
        return False


def digest_of(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def downloaded(url, part, had, timeout, rate=0, most=0):
    asked = urllib.request.Request(url, headers={'Range': 'bytes=%d-' % had} if had else {})
    try:
        with urllib.request.urlopen(asked, timeout=timeout) as got, open(part,
                                                                         'ab' if got.getcode() == 206 else 'wb') as f:
            return copied(got, f, timeout, rate, most)
    except urllib.error.HTTPError as error:
        if error.code != 416 or not had:
            raise
        return True
    except (OSError, http.client.HTTPException):
        return False


def copied(got, out, grace, rate, most):
    start, size = time.monotonic(), 0
    while block := got.read1(1 << 16):
        out.write(block)
        size, spent = size + len(block), time.monotonic() - start
        if getattr(got, 'length', None) == 0:
            return True
        if (most and size > most) or (spent > grace and size < rate * spent):
            return False
    return not getattr(got, 'length', 0)


def lock_file(lock):
    if os.name != 'nt':
        return fcntl.flock(lock, fcntl.LOCK_EX)
    lock.seek(0)
    while True:
        try:
            return msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        except OSError:
            pass


def wanted(name, keep):
    inner = name.split('/', 1)[1] if '/' in name else ''
    return keep is None or any(fnmatch.fnmatchcase(inner, glob) for glob in keep)


def unpacked(path, folder, keep=None):
    if path.suffix != '.zip':
        with tarfile.open(path) as packed:
            try:
                return packed.extractall(folder, members=(member for member in packed if wanted(member.name, keep)),
                                         filter='data')
            except tarfile.FilterError as error:
                die('%s: %s' % (path.name, error))
    with zipfile.ZipFile(path) as zipped:
        for member in zipped.infolist():
            made = Path(zipped.extract(member, folder))
            if member.external_attr >> 16 & 0o111:
                made.chmod(made.stat().st_mode | member.external_attr >> 16 & 0o111)


def fetch_zig(config, home):
    zig = config['zig']
    archive = zig['archives'].get(home) or die('zig is fetched on a machine that runs a target')
    url = zig['url'].format(version=zig['version'], host=archive['host'], format=archive['format'])
    folder = shared.zig_folder(zig)
    with one_run(folder):
        if not zig_found(zig):
            made_whole(url, archive['sha256'], folder, config['fetch'], lambda: zig_found(zig),
                       mirrors=lambda: mirrors_of(zig, config['fetch'], url.rsplit('/', 1)[1]))
    return zig_found(zig) or die('the archive holds no zig %s' % zig['version'])


def hunk_lines(bodies, counts):
    old, new, ends, last = [], [], [False, False], 'x'
    for body in bodies:
        if body.startswith('\\'):
            ends = [ends[0] or last in ' -', ends[1] or last in ' +']
            continue
        if (len(old), len(new)) == counts or body[:1] not in ('', ' ', '-', '+'):
            break
        last = body[:1] or ' '
        old += [body[1:]] if last in ' -' else []
        new += [body[1:]] if last in ' +' else []
    whole = (len(old), len(new)) == counts
    return old + [''] * (ends[1] and not ends[0]), new + [''] * (ends[0] and not ends[1]), whole


def hunks(part):
    lines = part.split('\n')
    lines = lines[:-1] if lines[-1:] == [''] else lines
    for at, line in enumerate(lines):
        m = re.match(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@', line)
        if m:
            old, new, whole = hunk_lines(lines[at + 1:], (int(m.group(2) or 1), int(m.group(3) or 1)))
            yield int(m.group(1)) - (0 if m.group(2) == '0' else 1), old, new, whole


def patched(tree, patch):
    for part in re.split(r'(?m)^diff --git ', patch.read_text(encoding='utf-8').replace('\r\n', '\n'))[1:]:
        name = re.search(r'(?m)^\+\+\+ b/(.+)$', part).group(1)
        lines, shift = (tree / name).read_bytes().decode('utf-8').split('\n'), 0
        for at, old, new, whole in hunks(part):
            if not whole:
                die('%s has a hunk of %s that ends before its lines' % (patch.as_posix(), name))
            if lines[at + shift:at + shift + len(old)] != old:
                die('%s does not apply to %s' % (patch.as_posix(), name))
            lines[at + shift:at + shift + len(old)] = new
            shift += len(new) - len(old)
        (tree / name).write_bytes('\n'.join(lines).encode('utf-8'))


def sources(config, values, fetching):
    for source in config.get('source', []):
        shared.known(source, 'source', 'a source')
        into, patches = located(source['into'], values), [located(p, values) for p in source.get('patches', [])]
        tree, stamp = into / expand(source.get('top', ''), values), expand(source['sha256'], values)
        values[source['name']] = tree.as_posix()
        stamp = ' '.join([stamp] + [shared.sha256(patch.read_bytes()) for patch in patches]
                         + [expand(source.get('top', ''), values)] * bool(patches and '{' in source.get('top', '')))
        if (into / 'fetched.txt').is_file() and (into / 'fetched.txt').read_text(encoding='utf-8') == stamp:
            continue
        if not fetching:
            die('%s is not fetched as project.toml states: run fetch' % source['name'])
        url = expand(source['url'], values)
        fetched(url if '://' in url else located(url, values).as_uri(), stamp.split(' ')[0], into, config['fetch'])
        if 'top' in source and not tree.is_dir():
            die('%s: the archive has no folder %s' % (source['name'], expand(source['top'], values)))
        for patch in patches:
            patched(tree, patch)
        (into / 'fetched.txt').write_text(stamp, encoding='utf-8')


MARK = 'mc23t: project.py fetch writes this hook, which checks the message of each commit with commits.py.'
HOOK = """#!/bin/sh
# %s
# -E and -s keep the variables and the site of the user out of Python. -I would also take the folder of commits.py
# out of the path, and commits.py needs it for its imports.
python=%s
tool="$(git rev-parse --show-toplevel)/.toolchain/tools/commits.py"
if [ ! -f "$tool" ]; then
    echo "commit message not checked: the worktree has no .toolchain/tools/commits.py" >&2
    exit 0
fi
mode=--hook
if ! grep -q -F -e "'--hook'" "$tool"; then
    mode=--message
fi
if ! grep -q -e --message "$tool"; then
    echo "commit message not checked: the commits.py of the worktree has no --message" >&2
    exit 0
fi
if [ ! -f "$python" ]; then
    echo "the Python of fetch is gone: run project.py fetch again" >&2
    exit 1
fi
exec "$python" -E -s "$tool" "$mode" "$1"
"""


def git_path(root, *more):
    done = subprocess.run(['git', '-C', str(root), 'rev-parse', '--path-format=absolute'] + list(more),
                          capture_output=True, text=True)
    return None if done.returncode else Path(done.stdout.strip()).resolve()


def hooked(root):
    if not shared.repository(root):
        return
    folder, common = git_path(root, '--git-path', 'hooks'), git_path(root, '--git-common-dir')
    if not (folder and common):
        return
    if not folder.is_relative_to(common):
        print('the hook commit-msg is not written: core.hooksPath names a folder outside the repository, and each '
              'repository that uses that folder would run it')
        return
    hook, text = folder / 'commit-msg', HOOK % (MARK, shlex.quote(Path(sys.executable).as_posix()))
    if hook.is_file() and MARK not in hook.read_text(encoding='utf-8', errors='replace'):
        print('the hook commit-msg is not the hook of mc23t: it stays, and git checks no commit message')
        return
    hook.parent.mkdir(parents=True, exist_ok=True)
    if not hook.is_file() or hook.read_text(encoding='utf-8', errors='replace') != text:
        hook.write_text(text, encoding='utf-8', newline='\n')
    hook.chmod(0o755)
    print('the hook commit-msg checks each commit message')


def main():
    args = shared.arguments(toolchain='--toolchain', llvm='--llvm')
    config = shared.config_of(args.root, args.toolchain)
    home = shared.this_target(config['targets']) or die('fetch runs on a machine of a target')
    if args.llvm:
        return print(llvm_found(config['llvm']) or fetch_llvm(config, home))
    zig = zig_found(config['zig']) or fetch_zig(config, home)
    print(zig)
    target = args.target or home
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target, ' '.join(config['targets'])))
    values = shared.variables(config, args, target, zig)
    sources(config, values, True)
    dependencies.take(config, values)
    hooked(args.root)


if __name__ == '__main__':
    main()

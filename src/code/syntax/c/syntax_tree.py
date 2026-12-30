# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""syntax_tree makes the syntax trees of the sources with clang, keeps them, and
gives each tree to the tool that asks.

Most variants of a file differ by a -D that the file never reads. So 1 tree
serves all the commands with the same key.

CODE_ONLY       Flags that change the code, and never the tree.
HOLDERS         In C++, a header of the system declares its functions inside of
                these.
MACROS          Flags that define a macro. They count only if a file names it.
PROBES          If a file asks for a header with these, each folder counts.
UNSCANNED       The mark of a key that cannot name all its files. Its tree is
                made again in each run.
SLIM            The fields that stay in a kept tree. A tree with the headers
                of Windows has 20 MB.
CHUNK           The bytes of 1 read. A tree can be larger than the memory.
WHEN            The seconds between 2 lines of the progress.
UNREAD_DAYS     A tree that no run read for so many days goes.
SLOTS           The trees that the whole machine makes at the same time.
layout_sizes    clang writes the layout of each type before the tree. So the
                size of a type is the size that the compiler gives it.
dumped          zig can fail to move an output that a tree does not have, and
                says FileNotFound. The tree is good then. Each other error,
                and each other status than 0, stops the run.
tree_key        The sha256 of the source, of each file and of each flag that
                can change the tree.
kept_tree       2 runs that need the same tree make it 1 time.
stored_at       Windows replaces no file that another run reads. The tree is in
                memory, so this run goes on, and a later one keeps it.
dumps           A source in failed can fail: its reason goes there, and it has
                no tree. Each other one stops the run.
kept_use        Keeps the small result that a tool takes from a large tree.
"""
import concurrent.futures
import contextlib
import hashlib
import json
import os
import posixpath
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from core import locks, time_limits
from core.report import die
from core.tool_commands import compiler_env, status
from syntax.c import included_files
from syntax.c.possible_names import can_name

TOPS = ('src/', 'include/')
KEPT = TOPS + ('tests/',)
DECLARED = ('FunctionDecl', 'VarDecl', 'TypedefDecl')
HOLDERS = ('LinkageSpecDecl', 'NamespaceDecl')
SLIM = ('id', 'kind', 'name', 'type', 'isImplicit', 'loc', 'range')
CHUNK = 1 << 24
WHEN = 30
CODE_ONLY = ('-fvisibility=', '-falign-functions', '-falign-loops')
MACROS = {'-fPIC': ('__PIC__', '__pic__'), '-fpic': ('__PIC__', '__pic__'),
          '-fPIE': ('__PIE__', '__pie__', '__PIC__', '__pic__'), '-fpie': ('__PIE__', '__pie__', '__PIC__', '__pic__')}
OWN = hashlib.sha256(Path(__file__).read_bytes() + included_files.OWN).digest()
PROBES = ('__has_include', '__has_include_next', 'include_next', '__has_embed')
UNSCANNED = 'unscanned-'
UNREAD_DAYS = 14
SLOTS = [1]
LAID = re.compile(r' +0 \| (?:struct|union|class) (.+?)\r?\n')
TAGS = re.compile(r'\b(?:struct|union|class|enum) ')
SIZE = re.compile(r' +\| \[sizeof=(\d+),')
BETWEEN = re.compile(r'[\s,]*')


def file_of_location(item, state):
    if 'offset' in item or 'spellingLoc' in item or 'expansionLoc' in item:
        state[0] = item.get('file', state[0])
        item['_file'] = state[0]
    return item


def is_ours(node, root):
    sides = [node.get('loc')] + list(node.get('range', {}).values())
    return any(isinstance(side, dict) and (project_path(side, root, KEPT) or project_path(side.get('expansionLoc', {}),
                                                                                          root, KEPT))
               for side in sides)


def top_nodes(node, root):
    if is_ours(node, root):
        return [node]
    if node.get('kind') in HOLDERS:
        return [one for inner in node.get('inner', []) if isinstance(inner, dict) for one in top_nodes(inner, root)]
    if node.get('kind') not in DECLARED:
        return []
    slim = {key: node[key] for key in SLIM if key in node}
    slim['inner'] = [{'kind': one['kind'], 'type': one.get('type', {})} for one in node.get('inner', [])
                     if isinstance(one, dict) and one.get('kind') == 'ParmVarDecl']
    return [slim]


def layout_sizes(file):
    sizes, name = {}, None
    for line in file:
        if line.startswith('{'):
            return sizes, line
        name = name or LAID.match(line)
        size = SIZE.match(line)
        if size and name:
            sizes[TAGS.sub('', name.group(1))] = int(size.group(1))
        name = None if size else name
    return sizes, ''


def parsed(path, root):
    state = [None]
    decoder = json.JSONDecoder(object_hook=lambda item: file_of_location(item, state))
    with open(path, encoding='utf-8', newline='') as file:
        sizes, text = layout_sizes(file)
        text += file.read(CHUNK)
        at = text.index('[', text.index('"inner"')) + 1
        top = dict(json.loads(text[:at] + ']}'), sizes=sizes)
        while True:
            at = BETWEEN.match(text, at).end()
            if at < len(text) and text[at] == ']':
                return top
            was = state[0]
            try:
                node, at = decoder.raw_decode(text, at)
            except ValueError:
                state[0] = was
                more = file.read(max(CHUNK, len(text) - at))
                if not more:
                    raise
                text, at = text[at:] + more, 0
                continue
            top['inner'] += top_nodes(node, root)
            if at > CHUNK:
                text, at = text[at:], 0


def is_macro(loc):
    return isinstance(loc, dict) and 'expansionLoc' in loc


def project_path(loc, root, tops=TOPS):
    path = (loc.get('_file') or '').replace('\\', '/')
    whole = root.as_posix() + '/'
    if path.lower().startswith(whole.lower()):
        path = path[len(whole):]
    if '/../' in path or '/./' in path or path.startswith('./'):
        path = posixpath.normpath(path)
    return path if tops is None or path.startswith(tops) else None


def launched(command, work):
    if '-cc1' not in command:
        return command
    at, words = command.index('-cc1') + 1, Path(work + '.words')
    words.write_text('\n'.join('"%s"' % re.sub(r'([\\"])', r'\\\1', one) for one in command[at:]), encoding='utf-8')
    return [*command[:at], '@' + words.as_posix()]


def dumped(command, root):
    folder = (Path(root) / command[command.index('-o') + 1]).parent
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder, suffix='.tree', delete=False) as out:
        done = subprocess.run(launched(command, out.name), cwd=root, stdout=out, stderr=subprocess.PIPE,
                              env=compiler_env())
    top, said = Path(out.name), done.stderr.decode('utf-8', 'replace').splitlines()
    errors = [line for line in said if ' error: ' in line and not line.endswith('FileNotFound')]
    if done.returncode and not errors and not any(line.endswith('FileNotFound') for line in said):
        errors = said or ['the compiler ended with %s and said nothing' % status(done.returncode)]
    try:
        if errors:
            die('the tree of %s cannot be read:\n%s' % (command[-1], '\n'.join(errors)))
        hits = parsed(top, Path(root))
    except ValueError:
        bad, size = top.with_suffix('.bad'), top.stat().st_size
        top.replace(bad)
        die('the tree of %s is not JSON: zig ended with %s and wrote %d bytes, kept in %s. Its last lines:\n%s'
            % (command[-1], status(done.returncode), size, bad.as_posix(), '\n'.join(said[-5:])))
    except MemoryError:
        die('the tree of %s needs more memory than this machine has free' % command[-1])
    finally:
        top.unlink(missing_ok=True)
        top.with_name(top.name + '.words').unlink(missing_ok=True)
    return hits


def key_counted(flag, files, memo, zig=None):
    if flag.startswith(CODE_ONLY):
        return False
    if flag.startswith(('-I', '-isystem')):
        return any(included_files.macro_used('-D' + name, files, memo) for name in PROBES)
    if flag in MACROS:
        return any(included_files.macro_used('-D' + name, files, memo) for name in MACROS[flag])
    return not flag.startswith(('-D', '-U')) or included_files.macro_used(flag, files, memo) \
        or included_files.system_read(flag, zig)


def tree_key(root, command, memo):
    at = command.index('-o')
    dirs, flags, forced, embeds = included_files.split(root, command[:at])
    starts = [included_files.full(root / command[-1])] + forced
    missing = [one for one in starts if not one.is_file()]
    if missing:
        die('the dump of %s needs %s, and it is not there' % (command[-1], missing[0].as_posix()))
    hits = [included_files.reached(one, dirs, memo, embeds) for one in starts]
    if None in hits or included_files.unscannable(starts, dirs, flags, memo, embeds):
        text = included_files.facts(starts[0], memo)[1]
        return UNSCANNED + hashlib.sha256(OWN + '\0'.join(command[:at] + command[at + 2:]).encode() + text).hexdigest()
    files = tuple(sorted({path for one in hits for path in one}))
    read = included_files.read_files(starts, dirs, memo, embeds)
    named = [one for one in flags if key_counted(one, read, memo, command[0])]
    whole = hashlib.sha256(OWN + '\0'.join([command[-1]] + named).encode())
    for path in files:
        whole.update(b'\0' + path.as_posix().encode() + b'\0' + included_files.digest(path, memo))
    for name, paths in sorted({pair for one in starts
                               for pair in memo.get(('looked', one, tuple(dirs), tuple(embeds)), ())}):
        whole.update(b'\1' + '\0'.join([name] + [path.as_posix() for path in paths]).encode())
    whole.update(b'\2' + '\0'.join(path.as_posix() for path in forced).encode())
    return whole.hexdigest()


class Told:
    def __init__(self, total):
        self.total, self.done, self.stop, self.gate = total, 0, threading.Event(), threading.Lock()
        self.thread = threading.Thread(target=self.ticks, daemon=True)

    def ticks(self):
        while not self.stop.wait(WHEN):
            with self.gate:
                print('the trees: %d of %d made' % (self.done, self.total), flush=True)

    def one(self):
        with self.gate:
            self.done += 1


def read_tree(path, key):
    if key.startswith(UNSCANNED):
        return None
    try:
        stored = json.loads(path.read_text(encoding='utf-8'))
        os.utime(path)
    except (FileNotFoundError, PermissionError, ValueError):
        return None
    return stored


def pruned(folder, keys):
    if not folder.is_dir():
        return 0
    old, gone = time.time() - UNREAD_DAYS * 86400, 0
    for path in folder.glob('*.json'):
        with contextlib.suppress(OSError):
            if path.stem not in keys and path.stat().st_mtime < old:
                path.unlink()
                gone += 1
    return gone


def kept_tree(root, folder, key, command):
    path = folder / (key + '.json')
    stored = read_tree(path, key)
    if stored is not None:
        return stored
    with locks.uses_locked(['trees.' + key[-2:]], 'the trees', folder / 'locks'):
        stored = read_tree(path, key)
        if stored is not None:
            return stored
        with locks.one_of('dumps', SLOTS[0], 'the trees'):
            hits = dumped(command, root)
        stored_at(path, hits)
    return hits


def stored_at(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    out = tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, suffix='.part', delete=False)
    try:
        with out:
            json.dump(value, out)
        os.replace(out.name, path)
    except OSError as error:
        os.unlink(out.name)
        if not isinstance(error, PermissionError):
            raise


def kept_use(root, folder, key, job, use, mark):
    if mark is None:
        return use(root, job[0], kept_tree(root, folder, key, job[1]))
    path, stored = folder / ('%s.%s.json' % (key, mark)), None
    with contextlib.suppress(OSError):
        stored = read_tree(path, key)
    if stored is None:
        stored = json.loads(json.dumps(use(root, job[0], kept_tree(root, folder, key, job[1]))))
        if not key.startswith(UNSCANNED):
            with contextlib.suppress(OSError):
                stored_at(path, stored)
    return stored


@contextlib.contextmanager
def dumping(jobs, told, kept, width):
    SLOTS[0], before = width, locks.WAITED[0]
    print('the trees: %d jobs need %d trees, %d of them kept from a run before, %d at a time'
          % (jobs, told.total, kept, width), flush=True)
    with time_limits.starting('the progress of the trees'):
        told.thread.start()
    try:
        yield
    finally:
        told.stop.set()
        told.thread.join()
    print('the trees: waited %.1f s for other runs' % (locks.WAITED[0] - before), flush=True)


def nameless(root, folder, job, mark, names, memo):
    key, (_, command) = job
    stored = [folder / (key + '.json'), folder / ('%s.%s.json' % (key, mark))]
    return names is not None and not key.startswith(UNSCANNED) and not any(path.is_file() for path in stored) \
        and not can_name(root, command, names, memo)


def dumps(root, jobs, width, folder, use, mark=None, names=None, failed=None, key_of=None):
    memo = {}
    keys = [key_of(command) if '-cc1' in command else tree_key(root, command, memo) for _, command in jobs]
    first = dict(reversed(list(zip(keys, jobs))))
    bare = {key for key in first if nameless(root, folder, (key, first[key]), mark, names, memo)}
    told = Told(len(first) - len(bare))

    def made(key):
        if key in bare:
            return key, use(root, first[key][0], {})
        try:
            hits = kept_use(root, folder, key, first[key], use, mark)
        except SystemExit as stop:
            if first[key][0] not in (failed or ()):
                raise
            failed[first[key][0]], hits = str(stop), None
        told.one()
        return key, hits
    if bare:
        print('the trees: %d sources can name no call, and need no tree' % len(bare), flush=True)
    kept = sum((folder / (key + '.json')).is_file() for key in first if not key.startswith(UNSCANNED))
    with dumping(len(jobs), told, kept, width), concurrent.futures.ThreadPoolExecutor(width) as pool:
        with time_limits.starting('a tree'):
            made_now = pool.map(made, first)
        results = dict(made_now)
    gone = pruned(folder, set(first))
    if gone:
        print('the trees: removed %d trees that no run read for %d days' % (gone, UNREAD_DAYS), flush=True)
    return keys, results

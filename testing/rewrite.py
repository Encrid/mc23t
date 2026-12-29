# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import concurrent.futures
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from building import build
from core import locks, shared, watch
from core.shared import HERE, die, expanded, split_top, status
from syntax.c import scan

TOPS = ('src/', 'include/')
RUNTIME = (HERE / 'testing' / 'runtime').as_posix()
TESTED = ('program', 'library', 'archive')
EVERY = 'every kind'
KEPT = TOPS + ('tests/',)
DECLARED = ('FunctionDecl', 'VarDecl', 'TypedefDecl')
SLIM = ('id', 'kind', 'name', 'type', 'isImplicit', 'loc', 'range')
CHUNK = 1 << 24
WHEN = 30
CODE_ONLY = ('-fvisibility=', '-falign-functions', '-falign-loops')
MACROS = {'-fPIC': ('__PIC__', '__pic__'), '-fpic': ('__PIC__', '__pic__'),
          '-fPIE': ('__PIE__', '__pie__', '__PIC__', '__pic__'), '-fpie': ('__PIE__', '__pie__', '__PIC__', '__pic__')}
OWN = hashlib.sha256(Path(__file__).read_bytes() + scan.OWN).digest()
SHARED = hashlib.sha256(Path(shared.__file__).read_bytes()).hexdigest()
PROBES = ('__has_include', '__has_include_next', 'include_next', '__has_embed')
UNSCANNED = 'unscanned-'
UNREAD_DAYS = 14
SLOTS = [1]
OPENS = ('if', 'ifdef', 'ifndef')
BETWEEN = re.compile(r'[\s,]*')
DIRECTIVE = re.compile(rb'[ \t]*#[ \t]*(\w+)')
POINTER = re.compile(r'(.+?)\(\s*\*\s*\)\s*\((.*)\)')
NULLABILITY = re.compile(r'\b_(?:Nonnull|Nullable_result|Nullable|Null_unspecified)\b'
                         r'|__attribute__\(\((?:cdecl|stdcall|fastcall|thiscall)\)\)')
RENAME = '''[[maybe_unused]] static typeof(*%(n)s) %(p)s%(n)s;
#pragma push_macro("%(n)s")
#undef %(n)s
#define %(n)s %(p)s%(n)s
'''
WRITER = r'''#ifndef __wasm__
#include "%(runtime)s/counts.h"
[[gnu::destructor]] static void %(p)swrite(void)
{
    static char %(p)sline[C23_COUNTS_ROOM(%(length)du, %(slots)du)];
    long long %(p)scounts[%(slots)d];

    for (unsigned %(p)si = 0; %(p)si < %(slots)du; %(p)si++)
        %(p)scounts[%(p)si] = %(p)s%(kept)s[%(p)si];
    (void)c23_counts_keep(%(p)sline, "%(name)s", %(p)scounts, %(slots)du);
}
#ifdef __APPLE__
typedef struct {
    const char *dli_fname;
    void *dli_fbase;
    const char *dli_sname;
    void *dli_saddr;
} %(p)sinfo_t;
extern int %(p)sdladdr(const void *at, %(p)sinfo_t *info) __asm__("_dladdr");
extern void *%(p)sdlopen(const char *path, int mode) __asm__("_dlopen");
[[gnu::constructor]] static void %(p)skeep(void)
{
    %(p)sinfo_t %(p)sinfo;

    if (%(p)sdladdr((const void *)%(p)s%(kept)s, &%(p)sinfo) && %(p)sinfo.dli_fname)
        (void)%(p)sdlopen(%(p)sinfo.dli_fname, 0x1 | 0x10 | 0x80);
}
#endif
#endif
'''
AREA = r"""[[gnu::weak]] extern unsigned char __start_c23b[];
[[gnu::weak]] extern unsigned char __stop_c23b[];
[[gnu::weak]] extern unsigned char __start_c23l[];
[[gnu::weak]] extern unsigned char __stop_c23l[];
char c23b_plan[256];
struct {
    unsigned version;
    unsigned char *branches;
    unsigned char *branches_end;
    unsigned char *counts;
    unsigned char *counts_end;
    char *plan;
    unsigned room;
} c23b_branches = { 1u, __start_c23b, __stop_c23b, __start_c23l, __stop_c23l, c23b_plan, sizeof(c23b_plan) };
"""


def tree(values, run):
    return Path(values['build']) / run / 'tree'


def new_tree(values, run):
    return Path(values['build']) / run / 'tree.new'


def settled(values, run):
    fresh, where = new_tree(values, run), tree(values, run)
    kept = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_file()}
    folders = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_dir()}
    for path in sorted(where.rglob('*'), reverse=True) if where.is_dir() else []:
        name = path.relative_to(where).as_posix()
        if path.is_file() and name not in kept:
            path.unlink()
        elif path.is_dir() and name not in folders and not any(path.iterdir()):
            path.rmdir()
    for name in sorted(folders):
        (where / name).mkdir(parents=True, exist_ok=True)
    for name in sorted(kept):
        old, new = where / name, fresh / name
        if old.is_dir():
            shutil.rmtree(old)
        if old.is_file() and old.read_bytes() == new.read_bytes():
            continue
        old.parent.mkdir(parents=True, exist_ok=True)
        os.replace(new, old)
    shutil.rmtree(fresh)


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


def top_node(node, root):
    if is_ours(node, root):
        return node
    if node.get('kind') not in DECLARED:
        return None
    slim = {key: node[key] for key in SLIM if key in node}
    slim['inner'] = [{'kind': one['kind'], 'type': one.get('type', {})} for one in node.get('inner', [])
                     if isinstance(one, dict) and one.get('kind') == 'ParmVarDecl']
    return slim


def parsed(path, root):
    state = [None]
    decoder = json.JSONDecoder(object_hook=lambda item: file_of_location(item, state))
    with open(path, encoding='utf-8', newline='') as file:
        text = file.read(CHUNK)
        at = text.index('[', text.index('"inner"')) + 1
        top = json.loads(text[:at] + ']}')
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
            node = top_node(node, root)
            if node:
                top['inner'].append(node)
            if at > CHUNK:
                text, at = text[at:], 0


def is_macro(loc):
    return isinstance(loc, dict) and 'expansionLoc' in loc


def project_path(loc, root, tops=TOPS):
    path = (loc.get('_file') or '').replace('\\', '/')
    whole = root.as_posix() + '/'
    if path.lower().startswith(whole.lower()):
        path = path[len(whole):]
    while path.startswith('./'):
        path = path[2:]
    return path if tops is None or path.startswith(tops) else None


def dumped(command, root):
    folder = (Path(root) / command[command.index('-o') + 1]).parent
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder, suffix='.tree', delete=False) as out:
        done = subprocess.run(command, cwd=root, stdout=out, stderr=subprocess.PIPE)
    top, said = Path(out.name), done.stderr.decode('utf-8', 'replace').splitlines()
    errors = [line for line in said if ' error: ' in line and not line.endswith('FileNotFound')]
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
    return hits


def dumped_rows(config, values, tests):
    rows = []
    for artifact in build.artifacts(config):
        if 'target' in artifact:
            continue
        kind, mine = build.planned(config, values, artifact)
        if 'each' not in kind:
            continue
        tops = ('src/', 'tests/') if tests and (tests == EVERY or artifact['kind'] in TESTED) \
            else ('src/',)
        rows.append((artifact, kind, mine, [source for source in mine['sources']
                                            if source.startswith(tops) and source.endswith('.c')]))
    return rows


def input_files(config, values, artifact):
    return [Path(file).resolve() for file in build.read(artifact, build.planned(config, values, artifact)[1])]


def makers_needed(config, values, needing):
    rows = build.artifacts(config)
    outputs = {build.output_of(config, values, artifact)[1].resolve(): index for index, artifact in enumerate(rows)}
    edges = [[outputs[file] for file in input_files(config, values, artifact) if file in outputs] for artifact in rows]
    for artifact in needing:
        for file in input_files(config, values, artifact):
            if file not in outputs:
                die('the dumps of %s need %s, and no step of the build makes it'
                    % (name_of(config, values, artifact), file.as_posix()))
    chosen = set()
    for start in {index for artifact in needing for index in edges[rows.index(artifact)]}:
        path, stack = [], [(start, False)]
        while stack:
            index, done = stack.pop()
            if done:
                path.remove(index)
                chosen.add(index)
            elif index in path:
                die('the made inputs of the dumps form a cycle: %s' % ', '.join(
                    name_of(config, values, rows[at]) for at in path[path.index(index):] + [index]))
            elif index not in chosen:
                path.append(index)
                stack += [(index, True)] + [(after, False) for after in edges[index]]
    return [rows[index] for index in sorted(chosen)]


def name_of(config, values, artifact):
    return build.output_of(config, values, artifact)[0]['name']


def inputs_made(config, values, needing):
    makers = makers_needed(config, values, needing)
    try:
        build.graphed(config, values, makers)
    except SystemExit:
        print('the build of a made input of the dumps stopped: %s'
              % ', '.join(name_of(config, values, artifact) for artifact in makers), file=sys.stderr)
        raise


def copied_inputs(values, files):
    folders = []
    for file in files:
        folder = Path(values['out']) / 'obj' / 'inputs' / hashlib.sha256(file.as_posix().encode()).hexdigest()[:16]
        folder.mkdir(parents=True, exist_ok=True)
        if file.is_file():
            shutil.copyfile(file, folder / file.name)
        folders.append(folder.as_posix())
    return build.searched(dict.fromkeys(folders))


def dump_jobs(config, values, tests=False, shipped=None):
    jobs, parts, narrow = {}, {}, config.get('dumped', config)
    rows = dumped_rows(narrow, values, tests)
    inputs_made(narrow, values, [artifact for artifact, _, _, sources in rows if sources])
    for artifact, kind, mine, sources in rows:
        Path(mine['work']).parent.mkdir(parents=True, exist_ok=True)
        if sources:
            mine['inputs'] = copied_inputs(values, input_files(narrow, values, artifact))
        for source in sources:
            command = expanded(kind.get('dump', config['rewrite']['dump']), dict(mine, source=source))
            at = command.index('-o')
            key = source, tuple(command[:at] + command[at + 2:])
            jobs.setdefault(key, (command, parts.setdefault(source, set())))
            if shipped is not None and not artifact.get('test'):
                shipped.add(key)
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    for artifact, _, mine, _ in dumped_rows(config, values, tests) if 'dumped' in config else []:
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    return jobs


def key_counted(flag, files, memo, zig=None):
    if flag.startswith(CODE_ONLY):
        return False
    if flag.startswith('-I'):
        return any(scan.macro_used('-D' + name, files, memo) for name in PROBES)
    if flag in MACROS:
        return any(scan.macro_used('-D' + name, files, memo) for name in MACROS[flag])
    return not flag.startswith(('-D', '-U')) or scan.macro_used(flag, files, memo) or scan.system_read(flag, zig)


def tree_key(root, command, memo):
    at = command.index('-o')
    dirs, flags, forced, embeds = scan.split(root, command[:at])
    starts = [scan.full(root / command[-1])] + forced
    missing = [one for one in starts if not one.is_file()]
    if missing:
        die('the dump of %s needs %s, and it is not there' % (command[-1], missing[0].as_posix()))
    hits = [scan.reached(one, dirs, memo, embeds) for one in starts]
    if None in hits or scan.unscannable(starts, dirs, flags, memo, embeds):
        text = scan.facts(starts[0], memo)[1]
        return UNSCANNED + hashlib.sha256(OWN + '\0'.join(command[:at] + command[at + 2:]).encode() + text).hexdigest()
    files = tuple(sorted({path for one in hits for path in one}))
    read = scan.read_files(starts, dirs, memo, embeds)
    named = [one for one in flags if key_counted(one, read, memo, command[0])]
    whole = hashlib.sha256(OWN + '\0'.join([command[-1]] + named).encode())
    for path in files:
        whole.update(b'\0' + path.as_posix().encode() + b'\0' + scan.digest(path, memo))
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
    except (FileNotFoundError, ValueError):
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
    except OSError:
        os.unlink(out.name)
        raise


def mark_of(names, callbacks=()):
    return hashlib.sha256(json.dumps([SHARED, sorted(names), sorted(callbacks)]).encode()).hexdigest()[:16]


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
    with watch.starting('the progress of the trees'):
        told.thread.start()
    try:
        yield
    finally:
        told.stop.set()
        told.thread.join()
    print('the trees: waited %.1f s for other runs' % (locks.WAITED[0] - before), flush=True)


def dumps(root, jobs, width, folder, use, mark=None):
    memo = {}
    keys = [tree_key(root, command, memo) for _, command in jobs]
    first = dict(reversed(list(zip(keys, jobs))))
    told = Told(len(first))

    def made(key):
        hits = kept_use(root, folder, key, first[key], use, mark)
        told.one()
        return key, hits
    kept = sum((folder / (key + '.json')).is_file() for key in first if not key.startswith(UNSCANNED))
    with dumping(len(jobs), told, kept, width), concurrent.futures.ThreadPoolExecutor(width) as pool:
        with watch.starting('a tree'):
            made_now = pool.map(made, first)
        results = dict(made_now)
    gone = pruned(folder, set(first))
    if gone:
        print('the trees: removed %d trees that no run read for %d days' % (gone, UNREAD_DAYS), flush=True)
    return keys, results


def each(config, values, use, tests=False, ships=None, picked=None, mark=None):
    root, shipped = Path(values['root']), set()
    jobs = [job for job in dump_jobs(config, values, tests, shipped).items()
            if picked is None or picked(job[0][0], job[1][0])]
    if ships is not None:
        ships += [job in shipped for job, _ in jobs]
    keys, trees = dumps(root, [(source, command) for (source, _), (command, _) in jobs], values['jobs'],
                        Path(values['build']) / 'trees', use, mark)
    return [(trees[key], sorted(parts)) for key, (_, (_, parts)) in zip(keys, jobs)]


def united(files):
    hits = {}
    for (path, used, declared, ends), parts in files:
        _, was, known, at, _ = hits.get(path, (path, [], {}, {}, parts))
        hits[path] = path, sorted(set(was) | set(used)), {**declared, **known}, {**ends, **at}, parts
    return [(one[:4], one[4]) for one in hits.values()]


def copy_area(root, where, more=()):
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    (where / 'c23b_area.c').write_text(AREA, encoding='utf-8')
    for top in ('src', 'include'):
        if (root / top).is_dir():
            shutil.copytree(root / top, where / top)
    for folder in sorted({Path(path).parent.as_posix() for path in more if not path.startswith(TOPS)}):
        shutil.copytree(root / folder, where / folder, dirs_exist_ok=True)


def plain(kind):
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def spelled(text):
    return ' '.join(NULLABILITY.sub('', text).split())


def declaration(node, typedefs):
    whole = plain(node.get('type', {}))
    returned = whole.split('(', 1)[0].strip()
    parameters = [one.get('type', {}) for one in node.get('inner', [])
                  if isinstance(one, dict) and one.get('kind') == 'ParmVarDecl']
    return (typedefs.get(returned, returned), [plain(one) for one in parameters], '...' in whole,
            [spelled(one.get('qualType', '')) for one in parameters])


def pointed(node):
    match = POINTER.fullmatch(spelled(plain(node.get('type', {}))))
    if not match:
        return None
    parameters = [part.strip() for part in split_top(match.group(2), ',') if part.strip() not in ('', 'void')]
    return (match.group(1).strip(), parameters, '...' in parameters, parameters)


def found(root, path, top, names, callbacks=()):
    used, defined, declared, ends, typedefs = set(), set(), {}, {}, {}

    def walk(node):
        kind, name = node.get('kind'), node.get('name')
        if kind == 'DeclRefExpr':
            referenced = node.get('referencedDecl', {})
            name = referenced.get('name') if referenced.get('kind') in ('FunctionDecl', 'VarDecl') else None
            if referenced.get('kind') == 'VarDecl' and name not in declared:
                name = None
            if name in names and project_path(node.get('range', {}).get('begin', {}), root, None) == path:
                used.add(name)
        elif kind == 'TypedefDecl':
            typedefs.setdefault(name, plain(node.get('type', {})))
        elif kind == 'VarDecl' and name in names and pointed(node):
            declared.setdefault(name, pointed(node))
        elif kind == 'FunctionDecl' and name in names and not node.get('isImplicit'):
            declared.setdefault(name, declaration(node, typedefs))
            body = any(isinstance(one, dict) and one.get('kind') == 'CompoundStmt' for one in node.get('inner', []))
            if body and project_path(node.get('loc', {}), root, None) == path:
                defined.add(name)
                end = node.get('range', {}).get('end', {})
                ends[name] = (end['expansionLoc'] if is_macro(end) else end).get('offset', 0)
        for one in node.get('inner', []):
            if isinstance(one, dict) and one:
                walk(one)
    walk(top)
    named = used - (defined - set(callbacks))
    return path, sorted(named), declared, {name: ends[name] for name in named & defined}


def directive(line):
    match = DIRECTIVE.match(line)
    if match:
        return match.group(1).decode('ascii', 'replace')
    return '' if not line.strip() else None


def included(text):
    lines = text.split(b'\n')
    marks = [directive(line) for line in lines]
    end = max((n for n, mark in enumerate(marks) if mark == 'include'), default=-1)
    closes, opened = {}, []
    for n, mark in enumerate(marks):
        if mark in OPENS:
            opened.append(n)
        elif mark == 'endif':
            closes[opened.pop()] = n
    for start in sorted((start for start, close in closes.items() if start < end < close), reverse=True):
        if None in marks[start:closes[start]]:
            break
        end = closes[start]
    return sum(len(line) + 1 for line in lines[:end + 1])


def signed(name, declared, prefix):
    _, _, variadic, parameters = declared
    if variadic:
        die('%s takes a list of arguments of no fixed length' % name)
    arguments = ', '.join('typeof(%s) a%d' % (one, n) for n, one in enumerate(parameters)) or 'void'
    call = '(%s)(%s)' % (name, ', '.join('a%d' % n for n in range(len(parameters))))
    result = '((typeof(*%s) *)nullptr)(%s)' % (name, ', '.join('(%s){}' % one for one in parameters))
    return 'static typeof(%s) %s%s(%s)\n{\n' % (result, prefix, name, arguments), call


def placing(text, at):
    return text.count(b'\n', 0, at) + 1, at - (text.rfind(b'\n', 0, at) + 1) + 1


def writer(values):
    return WRITER % dict(values, runtime=RUNTIME)

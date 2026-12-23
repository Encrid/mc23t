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

import build
import locks
from shared import HERE, die, expanded, split_top

TOPS = ('src/', 'include/')
RUNTIME = (HERE / '.toolchain' / 'runtime').as_posix()
TESTED = ('program', 'library', 'archive')
KEPT = TOPS + ('tests/',)
DECLARED = ('FunctionDecl', 'VarDecl', 'TypedefDecl')
SLIM = ('id', 'kind', 'name', 'type', 'isImplicit', 'loc', 'range')
CHUNK = 1 << 24
WHEN = 30
CODE_ONLY = ('-fvisibility=', '-falign-functions', '-falign-loops')
MACROS = {'-fPIC': ('__PIC__', '__pic__'), '-fpic': ('__PIC__', '__pic__'),
          '-fPIE': ('__PIE__', '__pie__', '__PIC__', '__pic__'), '-fpie': ('__PIE__', '__pie__', '__PIC__', '__pic__')}
OWN = hashlib.sha256(Path(__file__).read_bytes()).digest()
PROBES = ('__has_include', '__has_include_next', 'include_next')
UNSCANNED = 'unscanned-'
FOLDERS = ('-I', '-isystem', '-iquote')
SLOTS = [1]
INCLUDE = re.compile(rb'^[ \t]*(?:#|%:)[ \t]*include(?:_next)?\b[ \t]*(?:([<"])([^>"\n]+)[>"])?', re.M)
SPLICE = re.compile(rb'\\\r?\n')
PROBED = re.compile(rb'\b__has_include(?:_next)?[ \t]*\([ \t]*(?:([<"])([^>"\n]+)[>"])?')
WORD = re.compile(rb'[A-Za-z_][A-Za-z0-9_]*')
PASTE = re.compile(rb'([A-Za-z0-9_]*)[ \t]*##[ \t]*([A-Za-z0-9_]*)')
DEFINE = re.compile(rb'[ \t]*#[ \t]*define[ \t]+[A-Za-z0-9_]+\(([^)]*)\)')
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
    unsigned char *outcomes;
    unsigned char *outcomes_end;
    unsigned char *counts;
    unsigned char *counts_end;
    char *plan;
    unsigned room;
} c23b_outcomes = { 1u, __start_c23b, __stop_c23b, __start_c23l, __stop_c23l, c23b_plan, sizeof(c23b_plan) };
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
    top = Path(out.name)
    errors = [line for line in done.stderr.decode('utf-8', 'replace').splitlines()
              if ' error: ' in line and not line.endswith('FileNotFound')]
    try:
        if errors:
            die('the tree of %s cannot be read:\n%s' % (command[-1], '\n'.join(errors)))
        hits = parsed(top, Path(root))
    except ValueError:
        die('the tree of %s is not JSON' % command[-1])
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
        tops = ('src/', 'tests/') if tests and artifact['kind'] in TESTED else ('src/',)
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


def dump_jobs(config, values, tests=False):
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
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    for artifact, _, mine, _ in dumped_rows(config, values, tests) if 'dumped' in config else []:
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    return jobs


def full(path):
    return Path(os.path.normpath(os.path.abspath(path)))


def split(root, flags):
    dirs, kept, forced, at = [], [], [], 0
    while at < len(flags):
        one = flags[at]
        if one in ('-I', '-D', '-U', '-include', '-isystem', '-iquote') and at + 1 < len(flags):
            one, at = one + ('' if one in ('-I', '-D', '-U') else ' ') + flags[at + 1], at + 1
        if one.startswith('-I'):
            dirs.append(full(root / one[2:]))
        if one.startswith(('-isystem', '-iquote')):
            dirs.append(full(root / one.removeprefix('-isystem').removeprefix('-iquote').strip()))
        if one.startswith('-include '):
            forced.append(full(root / one[len('-include '):]))
        if not one.startswith('--embed-dir='):
            kept.append(one)
        at += 1
    return dirs, kept, forced


def pastes(text):
    starts, ends = set(), set()
    for line in text.replace(b'\\\n', b' ').splitlines():
        if b'##' not in line:
            continue
        head = DEFINE.match(line)
        names = {one.strip() for one in head.group(1).split(b',')} | {b'__VA_ARGS__'} if head else set()
        for left, right in PASTE.findall(line):
            if not left or not right or (left in names and right in names):
                return None
            starts |= {left} - names
            ends |= {right} - names
    return starts, ends


def facts(path, memo):
    if path not in memo:
        text = path.read_bytes()
        memo[path] = text, hashlib.sha256(text).digest(), set(WORD.findall(text)), pastes(text)
    return memo[path]


def reached(source, dirs, memo):
    known = ('reached', source, tuple(dirs))
    if known not in memo:
        memo[known] = scanned(source, dirs, memo)
    return memo[known]


def scanned(source, dirs, memo):
    seen, todo, looked = set(), [source], set()
    memo[('twice', source, tuple(dirs))] = False
    while todo:
        one = todo.pop()
        if one in seen:
            continue
        seen.add(one)
        text = SPLICE.sub(b'', facts(one, memo)[0])
        for match, read in [(hit, True) for hit in INCLUDE.finditer(text)] + \
                [(hit, False) for hit in PROBED.finditer(text)]:
            if not match.group(1):
                return None
            name = match.group(2).decode('utf-8', 'replace')
            places = ([one.parent] if match.group(1) == b'"' else []) + dirs
            files = located_in(name, places, memo)
            looked.add((name, tuple(files)))
            if read:
                memo[('twice', source, tuple(dirs))] |= len(set(files)) > 1
                todo += files
    memo[('looked', source, tuple(dirs))] = looked
    return seen


def located_in(name, places, memo):
    hits = []
    for place in places:
        known = ('file', place, name)
        if known not in memo:
            memo[known] = full(place / name) if (place / name).is_file() else None
        if memo[known]:
            hits.append(memo[known])
    return hits


def macro_used(flag, files, memo):
    known = ('used', flag, files)
    if known not in memo:
        memo[known] = macro_named(flag, files, memo)
    return memo[known]


def macro_named(flag, files, memo):
    name = flag[2:].split('=', 1)[0].encode()
    for path in files:
        _, _, words, made = facts(path, memo)
        if name in words or made is None or any(name.startswith(one) for one in made[0]) \
                or any(name.endswith(one) for one in made[1]):
            return True
    return False


def key_counted(flag, files, memo):
    if flag.startswith(CODE_ONLY):
        return False
    if flag.startswith('-I'):
        return any(macro_used('-D' + name, files, memo) for name in PROBES)
    if flag in MACROS:
        return any(macro_used('-D' + name, files, memo) for name in MACROS[flag])
    return not flag.startswith(('-D', '-U')) or macro_used(flag, files, memo)


def tree_key(root, command, memo):
    at = command.index('-o')
    dirs, flags, forced = split(root, command[:at])
    hits = [reached(one, dirs, memo) for one in [full(root / command[-1])] + forced]
    if None in hits:
        text = facts(full(root / command[-1]), memo)[1]
        return UNSCANNED + hashlib.sha256(OWN + '\0'.join(command[:at] + command[at + 2:]).encode() + text).hexdigest()
    files = tuple(sorted({path for one in hits for path in one}))
    twice = any(memo.get(('twice', one, tuple(dirs))) for one in [full(root / command[-1])] + forced)
    named = [one for one in flags if key_counted(one, files, memo) or (twice and one.startswith(FOLDERS))]
    whole = hashlib.sha256(OWN + '\0'.join([command[-1]] + named).encode())
    for path in files:
        whole.update(b'\0' + path.as_posix().encode() + b'\0' + facts(path, memo)[1])
    for name, paths in sorted({pair for one in [full(root / command[-1])] + forced
                               for pair in memo.get(('looked', one, tuple(dirs)), ())}):
        whole.update(b'\1' + '\0'.join([name] + [path.as_posix() for path in paths]).encode())
    return whole.hexdigest()


class Told:
    def __init__(self, total):
        self.total, self.done, self.last, self.gate = total, 0, time.monotonic(), threading.Lock()

    def one(self):
        with self.gate:
            self.done += 1
            if time.monotonic() - self.last >= WHEN:
                self.last = time.monotonic()
                print('the trees: %d of %d made' % (self.done, self.total), flush=True)


def kept_tree(root, folder, key, command):
    path = folder / (key + '.json')
    if path.is_file() and not key.startswith(UNSCANNED):
        return json.loads(path.read_text(encoding='utf-8'))
    with locks.uses_locked(['trees.' + key[-2:]], 'the trees', folder / 'locks'):
        if path.is_file() and not key.startswith(UNSCANNED):
            return json.loads(path.read_text(encoding='utf-8'))
        with locks.one_of('dumps', SLOTS[0], 'the trees'):
            hits = dumped(command, root)
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=folder, suffix='.part', delete=False) as out:
            json.dump(hits, out)
        os.replace(out.name, path)
    return hits


@contextlib.contextmanager
def dumping(jobs, trees, kept, width):
    SLOTS[0], before = width, locks.WAITED[0]
    print('the trees: %d jobs need %d trees, %d of them kept from a run before, %d at a time'
          % (jobs, trees, kept, width), flush=True)
    yield
    print('the trees: waited %.1f s for other runs' % (locks.WAITED[0] - before), flush=True)


def dumps(root, jobs, width, folder, use):
    memo = {}
    keys = [tree_key(root, command, memo) for _, command in jobs]
    first = dict(reversed(list(zip(keys, jobs))))
    told = Told(len(first))

    def made(key):
        hits = use(root, first[key][0], kept_tree(root, folder, key, first[key][1]))
        told.one()
        return key, hits
    kept = sum((folder / (key + '.json')).is_file() for key in first)
    with dumping(len(jobs), len(first), kept, width), concurrent.futures.ThreadPoolExecutor(width) as pool:
        return keys, dict(pool.map(made, first))


def each(config, values, use, tests=False):
    root = Path(values['root'])
    jobs = list(dump_jobs(config, values, tests).items())
    keys, trees = dumps(root, [(source, command) for (source, _), (command, _) in jobs], values['jobs'],
                        Path(values['build']) / 'trees', use)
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

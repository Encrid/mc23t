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
VALUES          Of an enumeration of others, only its type and the numbers of
                its names stay. scope has the names that stand around it.
given_value     The compiler counts a constant and writes it. In a template it
                can have none, and a number inside of its text is not its
                value.
triple          The processor and the system of a tree, since they decide the
                size of some types.
files_forced    The headers that a precompiled header holds, with their states
                at the time of its key. A file beside it has them.
hidden_enums    A tree does not show what a precompiled header holds. So 1 more
                tree for each such header gives its enumerations.
enums_of        The tree of such a header can have 10 GB. So this reads it as a
                text, and holds only 1 part of it. The spaces before a line
                show which scopes are open.
MACROS          Flags that define a macro. They count only if a file names it.
PROBES          If a file asks for a header with these, each folder counts.
UNSCANNED       The mark of a key that cannot name all its files. Its tree is
                made again in each run.
SLIM            The fields that stay in a kept tree. A tree with the headers
                of Windows has 20 MB.
TREE            The words of clang that write a tree. The first one is enough
                for a compile alone.
CHUNK           The bytes of 1 read. A tree can be larger than the memory.
WHEN            The seconds between 2 lines of the progress.
UNREAD_DAYS     A tree that no run read for so many days goes.
SLOTS           The trees that the whole machine makes at the same time.
layout_sizes    clang writes the layout of each type before the tree. So the
                size of a type is the size that the compiler gives it.
placed          clang keeps the parts of a node in `inner`. But if an array has
                more places than values, all of them stand in array_filler,
                and the value for the free places comes first.
KNOWN           Each name of a list in a tree. The names besides the 2 with
                parts have only references, types, comments, and what the
                compiler counts for a template. Another name stops the run, so
                no code can hide in it.
dumped          Reads the tree while clang writes it, so no file holds the
                whole text. An error of clang stops the run, and so does each
                other status than 0.
tree_key        The sha256 of the source, of each file and of each flag that
                can change the tree. With it come the files that it holds: a
                tree stays only if none of them changed before clang ended.
kept_tree       2 runs that need the same tree make it 1 time.
stored_at       json.dump writes with Python, and takes 8 times as long as
                json.dumps.
stored_text     Windows replaces no file that another run reads. The tree is in
                memory, so this run goes on, and a later one keeps it.
kept_use        Keeps the small result that a tool takes from a large tree.
"""
import codecs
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
from core.file_states import Held
from core.files import old_removed, read_whole, stored_text
from core.own_writes import cleared, need_at
from core.report import die
from core.tool_commands import compiler_env, status
from syntax.c import front_commands, included_files
from syntax.c.front_commands import Fronts, launched
from syntax.c.possible_names import can_name

TOPS = ('src/', 'include/')
KEPT = TOPS + ('tests/',)
DECLARED = ('FunctionDecl', 'VarDecl', 'TypedefDecl')
HOLDERS = ('LinkageSpecDecl', 'NamespaceDecl')
TRUTHS, WHOLE = {'true': 1, 'false': 0}, re.compile(r'-?\d+')
AROUND = ('ConstantExpr', 'ImplicitCastExpr', 'ParenExpr')
VALUES, ENUM = 'EnumValues', ('name', 'fixedUnderlyingType')
RECORDS = ('CXXRecordDecl', 'ClassTemplateDecl', 'ClassTemplateSpecializationDecl')
SCOPED = re.compile(rb'"kind": "(Enum|Namespace|%s)Decl"' % '|'.join(
    one.removesuffix('Decl') for one in RECORDS).encode())
FACT = rb'\n {%d}"(name|isInline)": (?:"([^"]*)")?'
KNOWN = frozenset(('inner', 'array_filler', 'lookups', 'bases', 'cleanups', 'path', 'exceptionTypes', 'args', 'attrs',
                   'positions', 'explicitTemplateArgs', 'templateArgsAsWritten', 'previous', 'inherited from'))
LIST, FIELD = re.compile(r'"([\w ]+)": \['), 80
SLIM = ('id', 'kind', 'name', 'type', 'isImplicit', 'loc', 'range')
CHUNK = 1 << 24
TREE = ['-fsyntax-only', '-fdump-record-layouts-complete', '-ast-dump=json']
WHEN = 30
CODE_ONLY = ('-fvisibility=', '-falign-functions', '-falign-loops')
MACROS = {'-fPIC': ('__PIC__', '__pic__'), '-fpic': ('__PIC__', '__pic__'),
          '-fPIE': ('__PIE__', '__pie__', '__PIC__', '__pic__'), '-fpie': ('__PIE__', '__pie__', '__PIC__', '__pic__')}
OWN = hashlib.sha256(Path(__file__).read_bytes() + front_commands.OWN + included_files.OWN).digest()
PROBES = ('__has_include', '__has_include_next', 'include_next', '__has_embed')
UNSCANNED = 'unscanned-'
UNREAD_DAYS = 14
SLOTS = [1]
LAID = re.compile(r' +0 \| (?:struct|union|class) (.+?)\r?\n')
TAGS = re.compile(r'\b(?:struct|union|class|enum) ')
SIZE = re.compile(r' +\| \[sizeof=(\d+),')
BETWEEN = re.compile(r'[\s,]*')


def children(node):
    return [one for one in node.get('inner', []) if isinstance(one, dict) and one.get('kind')]


def is_ours(node, root):
    sides = [node.get('loc')] + list(node.get('range', {}).values())
    return any(isinstance(side, dict) and (project_path(side, root, KEPT) or project_path(side.get('expansionLoc', {}),
                                                                                          root, KEPT))
               for side in sides)


def written_number(node):
    text = str(node.get('value', '')).lower()
    return TRUTHS[text] if text in TRUTHS else int(text) if WHOLE.fullmatch(text) else None


def given_value(node):
    while 'value' not in node and len(children(node)) == 1 and node['kind'] in AROUND:
        node = children(node)[0]
    return written_number(node)


def enum_values(node):
    found, last = {}, -1
    for one in children(node):
        if one['kind'] == 'EnumConstantDecl':
            start = [part for part in children(one) if not part['kind'].endswith(('Attr', 'Comment'))]
            value = given_value(start[0]) if start else None if last is None else last + 1
            found[one['id']], last = [one['name'], value], value
    return found


def inner_scope(node, scope):
    name = node.get('name') if node['kind'] in RECORDS or node['kind'] == 'NamespaceDecl' else None
    return scope + name + '::' if name and not node.get('isInline') and node['kind'] != 'ClassTemplateDecl' else scope


def enums_in(node, scope):
    left, found = [(node, scope)], []
    while left:
        node, scope = left.pop()
        if node.get('kind') == 'EnumDecl':
            kept = {key: node[key] for key in ENUM if key in node}
            found.append(dict(kept, kind=VALUES, scope=scope, values=enum_values(node)))
        elif node.get('kind') in ('RecordDecl', *RECORDS):
            left += [(one, inner_scope(node, scope)) for one in reversed(children(node))]
    return found


def end_of(depth):
    return b'\n' + b' ' * (depth - 2) + b'}'


def open_scopes(text, around, to):
    kept = [(depth, name) for depth, name, since in around if text.find(end_of(depth), since, to) < 0]
    return [(depth, name, to) for depth, name in kept]


def enums_of(file, _):
    found, around, text, at, got = [], [], b'', 0, True
    while got:
        got = file.read(CHUNK)
        text, around = text[at:] + got, [(depth, name, 0) for depth, name, _ in open_scopes(text, around, at)]
        at = max(0, text.rfind(b'{'))
        for m in SCOPED.finditer(text, 0, at):
            depth = m.start() - text.rfind(b'\n', 0, m.start()) - 1
            end = text.find(end_of(depth), m.end())
            head = text.find(b'\n' + b' ' * depth + b'"inner"', m.end(), end if end > 0 else len(text))
            if end < 0 and got and (head < 0 or m[1] == b'Enum'):
                at = text.rfind(b'{', 0, m.start())
                break
            around = open_scopes(text, around, m.start())
            scope = ''.join(name for _, name, _ in around)
            if m[1] == b'Enum':
                node = json.loads(text[text.rfind(b'{', 0, m.start()):end + depth])
                found += [one for one in enums_in(node, scope) if one['values']]
            else:
                facts = dict(re.findall(FACT % depth, text[m.end():head if head > 0 else end]))
                node = {'kind': m[1].decode() + 'Decl', 'name': facts.get(b'name', b'').decode(),
                        'isInline': b'isInline' in facts}
                around.append((depth, inner_scope(node, ''), m.start()))
    return found


def top_nodes(top, root):
    left, found = [(top, '')], []
    while left:
        node, scope = left.pop()
        if node.get('kind') in HOLDERS and not is_ours(node, root):
            left += [(one, inner_scope(node, scope)) for one in reversed(node.get('inner', []))
                     if isinstance(one, dict)]
        else:
            found += [node] if is_ours(node, root) else kept_nodes(node, scope)
    return found


def kept_nodes(node, scope):
    if node.get('kind') not in DECLARED:
        return enums_in(node, scope)
    slim = {key: node[key] for key in SLIM if key in node}
    slim['inner'] = [{'kind': one['kind'], 'type': one.get('type', {})} for one in node.get('inner', [])
                     if isinstance(one, dict) and one.get('kind') == 'ParmVarDecl']
    return [slim]


def layout_sizes(file):
    sizes, name = {}, None
    for line in map(bytes.decode, file):
        if line.startswith('{'):
            return sizes, line
        name = name or LAID.match(line)
        size = SIZE.match(line)
        if size and name:
            sizes[TAGS.sub('', name.group(1))] = int(size.group(1))
        name = None if size else name
    return sizes, ''


def refuse_unknown(text):
    unknown = sorted({*LIST.findall(text)} - KNOWN)
    if unknown:
        die('clang writes a list of parts under a name that this tool does not read: %s' % ', '.join(unknown))


def parsed(file, root):
    state = [None]

    def placed(item):
        if 'offset' in item or 'spellingLoc' in item or 'expansionLoc' in item:
            state[0] = item['_file'] = item.get('file', state[0])
        if 'array_filler' in item:
            item['inner'] = item.pop('array_filler')
            item['inner'].append(item['inner'].pop(0))
        return item
    decoder = json.JSONDecoder(object_hook=placed)
    sizes, text = layout_sizes(file)
    letters = codecs.getincrementaldecoder('utf-8')()
    text += letters.decode(file.read(CHUNK))
    refuse_unknown(text)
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
            text, at = text[at:] + letters.decode(more), 0
            refuse_unknown(text[-len(more) - FIELD:])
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


def check_ended(command, said, ended):
    wrong = [line for line in said if ' error: ' in line]
    if wrong or ended:
        die('the tree of %s cannot be read:\n%s' % (command[-1], '\n'.join(wrong or said or [
            'the compiler ended with %s and said nothing' % status(ended)])))


def run_alone(command, root, folder, names=None):
    alone = [word for word in command if word not in TREE[1:]]
    with launched(names.told_in(alone) if names else alone, folder) as words:
        ran = subprocess.run(words, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=compiler_env())
    check_ended(command, ran.stderr.decode('utf-8', 'replace').splitlines(), ran.returncode)


def read_through(read, command, root, folder):
    folder.mkdir(parents=True, exist_ok=True)
    hits, why = None, None
    with tempfile.TemporaryFile(dir=folder) as errors, launched(command, folder) as words:
        with subprocess.Popen(words, cwd=root, stdout=subprocess.PIPE, stderr=errors, env=compiler_env()) as ran:
            try:
                hits = read(ran.stdout, Path(root))
            except ValueError as error:
                why = 'the tree of %s is not JSON: %s' % (command[-1], error)
            except MemoryError:
                why = 'the tree of %s needs more memory than this machine has free' % command[-1]
        need_at(errors, 0)
        said = errors.read().decode('utf-8', 'replace').splitlines()
    check_ended(command, said, ran.returncode if not why else 0)
    return hits if not why else die('%s. clang ended with %s. Its last lines:\n%s' % (
        why, status(ran.returncode), '\n'.join(said[-5:])))


def files_forced(made):
    states = {path: state and tuple(state) for path, state in json.loads(read_whole(made.with_suffix('.files')))}
    return Held(tuple(states), states)


def hidden_enums(command, root, folder):
    at = command.index('-include-pch')
    made, words = Path(command[at + 1]), [word for word in command[:at] + command[at + 2:] if word != TREE[1]]
    path = made.with_suffix('.%s.enums' % OWN.hex()[:16])
    while '-include' in words:
        del words[words.index('-include'):words.index('-include') + 2]
    words[-1] = made.with_name(made.name.partition('.')[0] + '.h').as_posix()
    words[len(words) - 1 - words[::-1].index('-x') + 1] += '-header'
    with locks.uses_locked(['enums.' + path.name[:2]], 'the enumerations of the headers that a build forces',
                           folder / 'locks'):
        stored = read_tree(path, path.name)
        if stored is None:
            stored = read_through(enums_of, words, root, folder)
            files_forced(made).sure()
            stored_at(path, stored)
    return stored


def dumped(command, root, folder, names=None):
    whole = read_through(parsed, names.told_in(command) if names else command, root, folder)
    whole['triple'] = command[command.index('-triple') + 1]
    if '-include-pch' in command:
        whole['inner'] = hidden_enums(command, root, folder) + whole['inner']
    return whole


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
        whole = hashlib.sha256(OWN + '\0'.join(command[:at] + command[at + 2:]).encode() + text)
        return UNSCANNED + whole.hexdigest(), included_files.files_held(starts[:1], (), dirs, memo)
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
    return whole.hexdigest(), included_files.files_held(files, starts, dirs, memo, embeds)


class Told:
    def __init__(self, total):
        self.total, self.done, self.stop, self.gate = total, 0, threading.Event(), threading.Lock()
        self.thread = threading.Thread(target=self.ticks, daemon=True)

    def ticks(self):
        while not self.stop.wait(WHEN):
            with self.gate:
                print('the trees: %d of %d made' % (self.done, self.total), flush=True)

    def begin_ticks(self):
        with time_limits.starting('the progress of the trees'):
            self.thread.start()

    def end_ticks(self):
        self.stop.set()
        self.thread.join()

    def one(self):
        with self.gate:
            self.done += 1


def read_tree(path, key):
    if key.startswith(UNSCANNED):
        return None
    try:
        stored = json.loads(read_whole(path))
        os.utime(path)
    except (FileNotFoundError, PermissionError, ValueError):
        return None
    return stored


def pruned(folder, keys):
    old, gone = time.time() - UNREAD_DAYS * 86400, 0
    for place in (folder, *folder.glob('*/')):
        old_removed(place)
    for path in (*folder.glob('*.json'), *folder.glob('*.facts')):
        with contextlib.suppress(OSError):
            if path.stem not in keys and path.stat().st_mtime < old:
                cleared(path)
                gone += 1
    if gone:
        print('the trees: removed %d trees that no run read for %d days' % (gone, UNREAD_DAYS), flush=True)


def kept_tree(folder, key, make):
    path = folder / (key + '.json')
    stored = read_tree(path, key)
    if stored is not None:
        return stored
    with locks.uses_locked(['trees.' + key[-2:]], 'the trees', folder / 'locks'):
        stored = read_tree(path, key)
        if stored is not None:
            return stored
        with locks.one_of('dumps', SLOTS[0], 'the trees'):
            hits = make()
        stored_at(path, hits)
    return hits


def stored_at(path, value):
    stored_text(path, json.dumps(value))


def kept_use(root, folder, key, source, make, use, mark):
    if mark is None:
        return use(root, source, kept_tree(folder, key, make))
    path, stored = folder / ('%s.%s.json' % (key, mark)), None
    with contextlib.suppress(OSError):
        stored = read_tree(path, key)
    if stored is None:
        stored = json.loads(json.dumps(use(root, source, kept_tree(folder, key, make))))
        if not key.startswith(UNSCANNED):
            with contextlib.suppress(OSError):
                stored_at(path, stored)
    return stored


@contextlib.contextmanager
def dumping(jobs, told, kept, width):
    SLOTS[0], before = width, locks.WAITED[0]
    print('the trees: %d jobs need %d trees, %d of them kept from a run before, %d at a time'
          % (jobs, told.total, kept, width), flush=True)
    told.begin_ticks()
    try:
        yield
    finally:
        told.end_ticks()
    print('the trees: waited %.1f s for other runs' % (locks.WAITED[0] - before), flush=True)


def nameless(root, folder, job, mark, names, memo):
    key, (_, command) = job
    stored = [folder / (key + '.json'), folder / ('%s.%s.json' % (key, mark))]
    return names is not None and not key.startswith(UNSCANNED) and not any(path.is_file() for path in stored) \
        and not can_name(root, command, names, memo)


def dumps(root, jobs, width, folder, use, mark=None, names=None):
    memo, front = {}, Fronts(root, width)
    rows = [tree_key(root, command, memo) for _, command in jobs]
    keys, files = [key for key, _ in rows], dict(rows)
    first = dict(reversed(list(zip(keys, jobs))))
    bare = {key for key in first if nameless(root, folder, (key, first[key]), mark, names, memo)}
    told = Told(len(first) - len(bare))

    def made(key):
        if key in bare:
            return key, use(root, first[key][0], {})
        source, command = first[key]

        def sure(answer):
            files[key].sure()
            return answer
        hits = kept_use(root, folder, key, source, lambda: sure(dumped(front.of(command), root, folder)),
                        lambda *given: sure(use(*given)), mark)
        told.one()
        return key, hits
    if bare:
        print('the trees: %d sources can name no call, and need no tree' % len(bare), flush=True)
    kept = sum((folder / (key + '.json')).is_file() for key in first if not key.startswith(UNSCANNED))
    with dumping(len(jobs), told, kept, width), concurrent.futures.ThreadPoolExecutor(width) as pool:
        with time_limits.starting('a tree'):
            made_now = pool.map(made, first)
        results = dict(made_now)
    pruned(folder, set(first))
    return keys, results

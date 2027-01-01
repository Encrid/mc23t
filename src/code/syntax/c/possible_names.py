# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""possible_names tells if a source can name one of some functions, with no run
of the compiler. A source that cannot needs no syntax tree.

It can say yes for a source that names none. That costs a tree, and never
hides a call.

can_name      The names of the source, with those of each macro that it can
              expand, also through other macros.
header_code   A function in a header of the project can make the call too. The
              macros there count only if somebody expands them.
joins         A macro can make a name from parts with ##.
unknown_header
              A header that is neither found here nor a header of zig. Nobody
              knows its macros, so the answer is yes.
system_folders
              The headers of zig for the system of the target. If none has its
              name, all of them count.
Kept          The macros of these headers, 1 line for each, in the order of
              their names. So a search finds a name, and nobody makes a table.
macros_kept   To read all headers takes seconds, and each run would do it. So
              the lines stay in a file beside the headers.
SCAN          Only a change of this file makes the kept lines old, since no
              other code finds the macros.
headers_read  fetch makes the files, so that no later run has to.
"""
import bisect
import contextlib
import hashlib
import re
import threading
from pathlib import Path

from core.files import only_newest, read_whole, write_whole
from core.own_writes import is_own
from syntax.c import included_files

SPLICED = re.compile(rb'\\[ \t]*\r?\n')
TOKEN = re.compile(rb'[A-Za-z0-9_]+')
BODY = re.compile(rb'(?:#|%:)(?:[ \t]|/\*.*?\*/)*define(?:[ \t]|/\*.*?\*/)+([A-Za-z_]\w*)'
                  rb'((?:/\*.*?\*/|[^\n/]+|/)*)', re.S)
PASTED = (b'##', b'%:%:')
SYSTEM, GATE = {}, threading.Lock()
PROJECT = ('src', 'include', 'tests')
SCAN = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
HEADERS = b'\n\n'


class Kept:
    def __init__(self, text):
        self.lines = text.split(b'\n')

    def get(self, name, _=()):
        mark = name + b' '
        at, found = bisect.bisect_left(self.lines, mark), []
        while at < len(self.lines) and self.lines[at].startswith(mark):
            found.append(self.lines[at][len(mark):])
            at += 1
        return found


def bodies_of(texts):
    found = {}
    for text in texts:
        for match in BODY.finditer(SPLICED.sub(b'', text)):
            found.setdefault(match.group(1), []).append(match.group(2))
    return found


def system_folders(lib, target):
    system = (target.split('-') + [''])[1].split('.')[0]
    every = sorted((path for path in (lib / 'libc' / 'include').glob('*') if path.is_dir()), key=Path.as_posix)
    mine = [path for path in every if (path.name.split('-') + [''])[1] == system]
    general = [path for path in every if path.name.startswith('generic-')]
    return [lib / 'include'] + (sorted({*mine, *general}, key=Path.as_posix) if mine else every)


def system_macros(zig, target):
    lib = Path(zig).parent / 'lib'
    if Path(zig).stem != 'zig' or not (lib / 'include').is_dir():
        return None
    with GATE:
        if (lib, target) not in SYSTEM:
            headers, _, lines = macros_kept(lib, target).partition(HEADERS)
            SYSTEM[lib, target] = Kept(lines), set(headers.decode().split('\n'))
    return SYSTEM[lib, target]


def macros_kept(lib, target):
    folders = system_folders(lib, target)
    systems = hashlib.sha256(' '.join(path.name for path in folders).encode()).hexdigest()[:8]
    kept = lib.parent / ('macros-%s-%s.txt' % (SCAN, systems))
    if kept.is_file():
        with contextlib.suppress(OSError):
            return read_whole(kept)
    places = [(top, path) for top in folders for path in top.rglob('*') if path.is_file()]
    bodies = bodies_of(path.read_bytes() for _, path in places)
    lines = sorted({name + b' ' + body.replace(b'\n', b' ') for name, every in bodies.items() for body in every})
    headers = '\n'.join(sorted({path.relative_to(top).as_posix() for top, path in places})).encode()
    text = headers + HEADERS + b'\n'.join(lines).decode('ascii', 'replace').encode()
    if is_own(kept):
        with contextlib.suppress(OSError):
            write_whole(kept, text.decode())
            only_newest(lib.parent.glob('macros-*-%s.txt' % systems), included_files.VERSIONS)
    return text


def headers_read(zig, targets):
    return None not in [included_files.system_names(zig), *(system_macros(zig, target) for target in targets)]


def unknown_header(files, headers, memo):
    ends = ['/' + path.as_posix() for path in files]
    names = {hit.group(2).decode('utf-8', 'replace') for path in files
             for hit in included_files.INCLUDE.finditer(SPLICED.sub(b'', included_files.facts(path, memo)[0]))
             if hit.group(2)}
    return any(not any(end.endswith('/' + name) for end in ends) for name in names - headers)


def header_code(root, path, memo):
    if not any(path.is_relative_to(root / top) for top in PROJECT):
        return b''
    if ('code', path) not in memo:
        text = SPLICED.sub(b'', included_files.facts(path, memo)[0])
        plain = included_files.COMMENT.sub(lambda match: match.group(1) or b' ', text)
        memo['code', path] = BODY.sub(b' ', plain)
    return memo['code', path]


def reached_names(root, source, files, flags, macros, memo):
    for path in files:
        if ('bodies', path) not in memo:
            memo['bodies', path] = bodies_of([included_files.facts(path, memo)[0]])
    given = bodies_of(b'#define ' + flag[2:].replace('=', ' ', 1).encode() for flag in flags if flag.startswith('-D'))
    tables = [given, macros] + [memo['bodies', path] for path in files]
    text = SPLICED.sub(b'', included_files.facts(source, memo)[0])
    text = b' '.join([text, *(header_code(root, path, memo) for path in files if path != source)])
    todo, seen, pasted = set(TOKEN.findall(text)), set(), any(mark in text for mark in PASTED)
    while todo:
        one = todo.pop()
        seen.add(one)
        for body in (body for table in tables for body in table.get(one, ())):
            todo |= set(TOKEN.findall(body)) - seen
            pasted = pasted or any(mark in body for mark in PASTED)
    return seen, pasted


def joins(name, tokens):
    ends = {0}
    for end in range(1, len(name) + 1):
        if any(name[start:end] in tokens for start in ends):
            ends.add(end)
    return len(name) in ends


def can_name(root, command, names, memo):
    dirs, flags, forced, embeds = included_files.split(root, command[:command.index('-o')])
    source = included_files.full(root / command[-1])
    files = included_files.read_files([source] + forced, dirs, memo, embeds)
    system = system_macros(command[0], command[command.index('-target') + 1] if '-target' in command else '')
    if system is None or unknown_header(files, system[1], memo):
        return True
    found, pasted = reached_names(included_files.full(root), source, files, flags, system[0], memo)
    wanted = {name.encode() for name in names}
    return not found.isdisjoint(wanted) or pasted and any(joins(name, found) for name in wanted)

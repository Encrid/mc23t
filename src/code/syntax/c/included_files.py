# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""included_files finds the files that a compile reads and the macros that they
name, with no run of the compiler. The key of a compile and of a syntax tree
come from it.

It can find more files than the compile reads, since it follows each branch of
#if. That costs a compile, and never gives an old result. When it cannot know
a file, it says so, and the caller keeps the whole command.

PRECOMPILED     A precompiled header names its own files, which no scan sees.
FORCED          These flags start like those of PRECOMPILED. Look for the
                longer ones first.
split           Gives 2 spellings of a flag 1 form, so they have 1 key. It
                drops --embed-dir, since the found files are in the key.
pastes          A name can come from 2 parts with ##. If both parts are
                parameters, each name is possible, and it gives nothing.
reached         For each name it takes the file in each folder. So the order
                of the folders cannot give a file that the key does not hold.
imported_in     A language whose row states imports reads them from its text.
macro_files     #include NAME reads the values of NAME in the same file.
unscannable     The compile can read a file that the scan did not find.
read_files      The scanned files, without those that are only embedded.
system_names    Each name in the headers of zig. A -D of such a name stays in
                the key, because the scan does not read these headers.
names_kept      The first scan reads 127 MB in about 4 seconds, so the names
                stay in a file beside the headers.
SYSTEM_READ     The names to keep when the compiler is not zig.
OWN             The sha256 of this file. A change of the scan makes each kept
                result old.
"""
import contextlib
import hashlib
import os
import re
import tempfile
import threading
from pathlib import Path

from core.files import read_whole
from core.languages import LANGUAGES, language_module, language_named
from core.own_writes import cleared, put_whole

INCLUDE = re.compile(rb'^[ \t]*(?:#|%:)[ \t]*include(?:_next)?\b[ \t]*(?:([<"])([^>"\n]+)[>"])?', re.M)
EMBED = re.compile(rb'^[ \t]*(?:#|%:)[ \t]*embed\b[ \t]*(?:([<"])([^>"\n]+)[>"])?', re.M)
SPLICE = re.compile(rb'\\\r?\n')
PROBED = re.compile(rb'\b__has_(include(?:_next)?|embed)[ \t]*\([ \t]*(?:([<"])([^>"\n]+)[>"])?')
COMMENT = re.compile(rb'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|\b[0-9](?:\'?[\w.])*)|/\*.*?\*/|//[^\n]*', re.S)
LITERAL = re.compile(rb'"[^"\n]+"|<[^>\n]+>')
DEFINED = re.compile(rb'^[ \t]*(?:#|%:)[ \t]*define[ \t]+([A-Za-z_][A-Za-z0-9_]*)\b[ \t]*(.*?)[ \t\r]*$', re.M)
WORD = re.compile(rb'[A-Za-z_][A-Za-z0-9_]*')
PASTE = re.compile(rb'([A-Za-z0-9_]*)[ \t]*##[ \t]*([A-Za-z0-9_]*)')
DEFINE = re.compile(rb'[ \t]*#[ \t]*define[ \t]+[A-Za-z0-9_]+\(([^)]*)\)')
FORCED = ('-include', '-imacros')
FORCED_LONG = ('--include', '--imacros')
PRECOMPILED = ('-include-pch', '-include-pth')
FOLDERS = ('-isystem', '-iquote', '-idirafter')
VALUED = ('-I', '-D', '-U') + FORCED + FORCED_LONG + FOLDERS + ('--embed-dir',)
SYSTEM_READ = ('NDEBUG',)
OWN = hashlib.sha256(Path(__file__).read_bytes()).digest()
NAMES = {}
NAMED = threading.Lock()


def full(path):
    return Path(os.path.normpath(os.path.abspath(path)))


def joined(flags, at):
    one = flags[at]
    if one in VALUED and at + 1 < len(flags):
        return one + ('' if one in ('-I', '-D', '-U') else '=') + flags[at + 1], at + 1
    return one, at


def forced_in(root, dirs, value):
    near = list(dict.fromkeys(full(folder / value) for folder in [root] + dirs))
    return [path for path in near if path.is_file()] or near[:1]


def split(root, flags):
    dirs, kept, forced, embeds, at = [], [], [], [], 0
    while at < len(flags):
        one, at = joined(flags, at)
        long = next((name for name in FORCED_LONG + ('--embed-dir',) if one.startswith(name + '=')), None)
        short = next((name for name in FORCED + FOLDERS if one.startswith(name)), None) \
            if not long and not one.startswith(PRECOMPILED) else None
        value = one[len(long) + 1:] if long else one[len(short):].removeprefix('=') if short else None
        if one.startswith('-I'):
            dirs.append(full(root / one[2:]))
        elif short in FOLDERS:
            dirs.append(full(root / value))
        elif long == '--embed-dir':
            embeds.append(full(root / value))
        elif short or long:
            forced.append(value)
            one = (short or long).lstrip('-').join(('-', ' ')) + value
        if long != '--embed-dir':
            kept.append(one)
        at += 1
    return dirs, kept, [path for value in forced for path in forced_in(root, dirs, value)], embeds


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


def reached(source, dirs, memo, embeds=()):
    known = ('reached', source, tuple(dirs), tuple(embeds))
    if known not in memo:
        memo[known] = scanned(source, dirs, memo, embeds)
    return memo[known]


def asks_of(path, memo):
    known = ('asks', path)
    if known not in memo:
        text = SPLICE.sub(b'', facts(path, memo)[0])
        found = [(hit, 'read', 1) for hit in INCLUDE.finditer(text)] + \
            [(hit, 'embed', 1) for hit in EMBED.finditer(text)]
        memo[known] = text, found + [(hit, 'probe', 2) for hit in PROBED.finditer(text)], imported_in(path, text)
    return memo[known]


def scanned(source, dirs, memo, embeds=()):
    seen, todo, looked, embedded, macros = set(), [source], set(), set(), {}
    dirs_key = (source, tuple(dirs), tuple(embeds))
    while todo:
        one = todo.pop()
        if one in seen:
            continue
        seen.add(one)
        text, asks, imported = asks_of(one, memo)
        for match, how, at in asks:
            spelled = [match.group(at, at + 1)] if match.group(at) else macro_files(one, text, match, how, macros, memo)
            if spelled is None:
                return None
            embed = how == 'embed' or how == 'probe' and match.group(1) == b'embed'
            for mark, raw in spelled:
                name = raw.decode('utf-8', 'replace')
                places = ([one.parent] if mark == b'"' else []) + (list(embeds) if embed else []) + dirs
                files = located_in(name, places, memo)
                looked.add((name, tuple(files)))
                if how == 'read':
                    todo += files
                elif embed:
                    embedded.update(files)
        for name in imported:
            files = located_in(name, [one.parent] + dirs, memo)
            looked.add((name, tuple(files)))
            todo += files
    memo[('looked',) + dirs_key] = looked
    memo[('macros',) + dirs_key] = macros
    memo[('read',) + dirs_key] = seen
    return seen | embedded


def imported_in(path, text):
    language = language_named(path.name)
    if not language or not LANGUAGES[language].get('imports'):
        return []
    rules = language_module(language, 'text_rules')
    return [file for name in rules.names_in(text.decode('utf-8', 'replace')) for file in rules.files_of(name)]


def macro_files(one, text, match, how, macros, memo):
    name = WORD.match(text, match.end()) if how == 'read' else None
    if name is None:
        return None
    values = {value for value in values_of(name.group(), one, memo) if LITERAL.fullmatch(value)}
    macros.setdefault(name.group(), set()).add(frozenset(values))
    return [(value[:1], value[1:-1]) for value in sorted(values)]


def values_of(name, path, memo):
    known = ('defines', path)
    if known not in memo:
        bare = COMMENT.sub(lambda match: match.group(1) or b' ', SPLICE.sub(b'', facts(path, memo)[0]))
        found = {}
        for match in DEFINED.finditer(bare):
            found.setdefault(match.group(1), []).append(match.group(2))
        memo[known] = found
    return memo[known].get(name, [])


def unscannable(starts, dirs, flags, memo, embeds=()):
    known = ('unscannable', tuple(starts), tuple(dirs), tuple(flags), tuple(embeds))
    if known not in memo:
        memo[known] = unscannable_now(starts, dirs, flags, memo, embeds)
    return memo[known]


def unscannable_now(starts, dirs, flags, memo, embeds=()):
    if any(flag.startswith(PRECOMPILED) for flag in flags):
        return True
    names = {}
    for one in starts:
        for name, owns in memo.get(('macros', one, tuple(dirs), tuple(embeds)), {}).items():
            names.setdefault(name, set()).update(owns)
    given = [WORD.match(flag[2:].encode()) for flag in flags if flag.startswith('-D')]
    if names.keys() & {one.group() for one in given if one}:
        return True
    files = read_files(starts, dirs, memo, embeds)
    return any(not set(values_of(name, path, memo)) <= own
               for name, owns in names.items() for own in owns for path in files)


def read_files(starts, dirs, memo, embeds=()):
    return tuple(sorted({path for one in starts for path in memo.get(('read', one, tuple(dirs), tuple(embeds)), ())}))


def digest(path, memo):
    if path in memo:
        return memo[path][1]
    known = ('digest', path)
    if known not in memo:
        memo[known] = hashlib.sha256(path.read_bytes()).digest()
    return memo[known]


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


def system_names(zig):
    lib = Path(zig).parent / 'lib' if zig and Path(zig).stem == 'zig' else None
    if lib is None or not (lib / 'include').is_dir():
        return None
    with NAMED:
        if lib not in NAMES:
            NAMES[lib] = names_kept(lib)
    return NAMES[lib]


def names_kept(lib):
    kept = lib.parent / ('mc23t-names-%s.txt' % OWN.hex()[:16])
    if kept.is_file():
        with contextlib.suppress(OSError):
            return read_whole(kept)

    words = set()
    for top in (lib / 'include', lib / 'libc' / 'include'):
        for path in top.rglob('*') if top.is_dir() else []:
            if path.is_file():
                words.update(WORD.findall(path.read_bytes()))
    names = b'\n' + b'\n'.join(sorted(words)) + b'\n'
    part = None
    try:
        with tempfile.NamedTemporaryFile('wb', dir=lib.parent, suffix='.part', delete=False) as out:
            part = out.name
            out.write(names)
        put_whole(part, kept)
    except OSError:
        if part:
            with contextlib.suppress(OSError):
                cleared(part)
        return names
    for old in lib.parent.glob('mc23t-names-*.txt'):
        if old != kept:
            with contextlib.suppress(OSError):
                cleared(old)
    return names


def system_read(flag, zig):
    name = flag[2:].split('=', 1)[0]
    if name.startswith('_'):
        return True
    names = system_names(zig)
    if names is None:
        return name in SYSTEM_READ
    known = (zig, name)
    if known not in NAMES:
        NAMES[known] = b'\n' + name.encode() + b'\n' in names
    return NAMES[known]

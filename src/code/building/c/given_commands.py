# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""given_commands reads the compile commands of a build that my_toolchain does
not run. The key commands of an artifact names their file, a
compile_commands.json, which most build tools can write.

words_of      A command as text has the form of the system that wrote it. A
              folder with the letter of a drive shows Windows.
driver        The clang that reads the flags of the compiler of the build. The
              folder of cl names the machine that it compiles for.
VALUED        What clang tells itself about the output, with a value: it has
              no effect on the tree.
ALONE         The same with no value. With a delayed template, clang leaves
              the body of a template out of the tree.
FOLDERS       The flags with a path, which the command can state from its own
              folder.
Command       1 command. files has our sources that it compiles: a source of
              the build can include them, to compile them together. folder is
              where the command runs.
plain_flags   clang turns a precompiled header into the header that it was
              made from. A forced header that is not in the folder of the
              command is one that clang looks for.
commands_given  The commands that compile a source of the artifact. A source
              can have more than 1, for example for 2 configurations.
digests_beside  The digests of the headers that the build read, in the form
              that sha256sum writes, in a file beside the commands.
old_header    With no digests the time decides. It is weak: a checkout gives a
              new time to a file that it writes, so this can ask for a build
              with no need. Only a copy with an old time hides a change.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

from core.c.includes import INCLUDE
from core.file_states import held_now
from core.languages import HEADERS
from core.own_code import code_mark
from core.tool_commands import compiler_env
from core.variables import expand
from syntax.c.front_commands import ASKS, FRONT, shown_words
from syntax.c.syntax_tree import read_tree, stored_at

VALUED = ('-main-file-name', '-o', '-dependency-file', '-MT', '-MQ', '-dumpdir', '-ferror-limit',
          '-header-include-file', '-fdiagnostics-format', '-serialize-diagnostic-file', '-stack-usage-file')
ALONE = re.compile(r'-emit-.*|-sys-header-deps|-M[PGV]|-W.*|-fdelayed-template-parsing|-pch-through-header=.*'
                   r'|-object-file-name=.*|-coverage-.*|-building-pch-with-obj|-f(debug|coverage)-compilation-dir=.*')
FOLDERS = ('-I', '-isystem', '-iquote', '-idirafter', '-internal-isystem', '-internal-externc-isystem', '-isysroot',
           '-iframework', '-F', '-resource-dir')
CACHES = 'ccache', 'sccache'
MACHINES = {'x64': 'x86_64', 'x86': 'i686', 'arm64': 'aarch64'}
INNER = r'\\+(?!["\\])|(?:\\\\)*\\"|(?:\\\\)+(?=")'
APART = re.compile(r'(?:[^\s"\\]|%s|"(?:[^"\\]|%s)*")+' % (INNER, INNER))
OWN = code_mark('building')
LANGUAGE = {'c': 'c', 'cxx': 'c++'}


class NotGiven(Exception):
    pass


class Command:
    def __init__(self, source, flags, forced, language, files, folder):
        self.source, self.flags, self.forced, self.language = source, flags, forced, language
        self.files, self.folder = files, folder


def windows_word(text):
    return re.sub(r'(\\*)"', lambda m: '\\' * (len(m[1]) // 2) + '"' * (len(m[1]) % 2), text)


def words_of(entry):
    if 'arguments' in entry:
        return entry['arguments']
    if re.match(r'[A-Za-z]:', entry['directory']):
        return [windows_word(word) for word in APART.findall(entry['command'])]
    return shlex.split(entry['command'])


def driver(zig, words):
    path = Path(words[0].replace('\\', '/'))
    while path.name.lower().removesuffix('.exe') in CACHES:
        words = words[1:]
        path = Path(words[0].replace('\\', '/'))
    name = path.name.lower().removesuffix('.exe')
    if name == 'zig':
        return [zig, words[1], *ASKS, *words[2:]]
    if name in ('cl', 'clang-cl'):
        machine = MACHINES.get(path.parent.name.lower())
        return [zig, 'clang', '--driver-mode=cl', ASKS[0],
                *(['--target=%s-pc-windows-msvc' % machine] if machine else []), *words[1:]]
    return [zig, 'clang', '--driver-mode=' + ('g++' if '++' in name else 'gcc'), ASKS[0], *words[1:]]


def full_path(folder, path):
    return Path(os.path.normpath(os.path.join(folder, path))).as_posix()


def plain_flags(words, folder):
    flags, forced, language, at = [], [], None, 0
    while at < len(words):
        word, value = words[at], words[at + 1] if at + 1 < len(words) else ''
        at += 1
        if word in VALUED or word in FOLDERS or word in ('-include', '-include-pch', '-x'):
            at += 1
        if word == '-x':
            language = value.removesuffix('-header')
        elif word in FOLDERS:
            flags += [word, full_path(folder, value)]
        elif word in ('-include', '-include-pch'):
            path = full_path(folder, value if word == '-include' else re.sub(r'\.[pg]ch$', '', value))
            path = path if word == '-include-pch' or Path(path).is_file() else value
            forced += [path] if path not in forced and (word == '-include' or Path(path).is_file()) else []
        elif word not in VALUED and not ALONE.fullmatch(word):
            flags.append(word)
    return ['-w', *flags], forced, language


def shown_command(zig, words, folder, store):
    held = held_now([Path(folder, word[1:]) for word in words if word.startswith('@')])
    digest = hashlib.sha256(json.dumps([OWN, zig, folder, words, [one.is_file() and hashlib.sha256(
        one.read_bytes()).hexdigest() for one in held.files]]).encode()).hexdigest()
    path = store / 'commands' / (digest + '.json')
    stored = path.is_file() and read_tree(path, digest)
    if stored:
        return stored
    done = subprocess.run(driver(zig, words), cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env=compiler_env())
    said = done.stderr.decode('utf-8', 'replace')
    found = shown_words(said)
    if not found:
        raise NotGiven('clang cannot read this command: %s' % next(
            (line for line in said.splitlines() if 'error:' in line), said[-200:] or ' '.join(words)[:200]))
    held.sure()
    stored_at(path, found)
    return found


def tracked_files(root, paths):
    return {os.path.normcase(os.path.normpath(root / path)): path for path in paths}


def compiled_by(source, ours):
    own = ours.get(os.path.normcase(source))
    if own or not Path(source).is_file():
        return {own} - {None}
    text = Path(source).read_text(encoding='utf-8', errors='replace')
    found = {ours.get(os.path.normcase(full_path(Path(source).parent, quoted or angled)))
             for quoted, angled in INCLUDE.findall(text)}
    return {path for path in found - {None} if not path.endswith(HEADERS)}


def rows_in(path):
    if not path.is_file():
        raise NotGiven('%s is not there: run the build that writes it' % path.as_posix())
    try:
        rows = json.loads(path.read_text(encoding='utf-8-sig'))
        return [(row['directory'], row['file'], words_of(row)) for row in rows]
    except (ValueError, KeyError, TypeError) as error:
        raise NotGiven('%s is no file of compile commands: %s' % (path.as_posix(), error)) from error


def commands_given(artifact, mine, values, ours):
    path = Path(values['root'], expand(artifact['commands'], mine))
    found, sources = [], set(mine['sources'])
    for given, file, words in rows_in(path):
        folder = full_path(values['root'], given)
        source = full_path(folder, file)
        files = compiled_by(source, ours)
        if files & sources:
            shown = shown_command(values['zig'], words, folder, Path(values['build']) / 'trees')
            flags, forced, language = plain_flags(shown[shown.index(FRONT) + 1:-1], folder)
            found.append(Command(source, flags, forced, language, files, folder))
    return path, found


def digests_beside(path):
    beside = path.with_name(path.name + '.sha256')
    if not beside.is_file():
        return None
    rows = [line.split(maxsplit=1) for line in beside.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    if any(len(row) != 2 or not re.fullmatch('[0-9a-f]{64}', row[0]) for row in rows):
        raise NotGiven('%s is no list of sha256sum' % beside.as_posix())
    return {os.path.normcase(full_path(path.parent, name.lstrip('*'))): digest for digest, name in rows}


def is_changed(header, path, digests):
    if digests is None:
        return header.stat().st_mtime > path.stat().st_mtime
    return digests.get(os.path.normcase(header.as_posix())) != hashlib.sha256(header.read_bytes()).hexdigest()


def old_header(root, header, path, digests, folders, ours):
    if not is_changed(root / header, path, digests):
        return None
    text = (root / header).read_text(encoding='utf-8', errors='replace')
    top = os.path.normcase(os.path.normpath(root)) + os.sep
    for name in dict.fromkeys(quoted or angled for quoted, angled in INCLUDE.findall(text)):
        path = next((one for one in (full_path(folder, name) for folder in folders) if Path(one).is_file()), '')
        if os.path.normcase(os.path.normpath(path)).startswith(top) and os.path.normcase(
                os.path.normpath(path)) not in ours:
            return Path(path).relative_to(root).as_posix() if Path(path).is_relative_to(root) else path
    return None

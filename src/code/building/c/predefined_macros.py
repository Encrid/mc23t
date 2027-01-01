# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""predefined_macros asks the compilers which macros they give with no header.

A list of such macros would be old with the next version of a compiler.

Macros       targets has those of each target, with the flags that a build, a
             debug build and --sanitize add. others has those of the compilers
             of OTHERS. featured has those of a processor with all features,
             which a flag of a project can ask.
OTHERS       Code of ours can be compiled for these too: a build of others with
             the headers of the system, and a wasm module.
NO_LIBRARY   zig cc demands the library of such a system, and clang does not.
features_of  zig tells the features of each architecture.
macros_given The answers depend on the compiler, its flags and the environment,
             and on no file of the project. So those of a compiler of the store
             stay in the store, and all projects share them. A compiler of a
             person gives no file there: its answers stay beside the trees. It
             can change at its place, so its time and its size are in the key.
             If this run cannot write the store, it uses the answers and keeps
             none.
WORDS        zig and clang read words of the environment with such a start, and
             1 of them can give a macro.
FREE_WORDS   The places of the caches and the number of a pipe give none, and
             they change with each run.
KEPT         So many of the newest answers stay.
"""
import concurrent.futures
import contextlib
import dataclasses
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from core.files import old_removed, only_newest
from core.folders import store_folder
from core.own_code import code_mark
from core.own_writes import text_written
from core.tool_commands import compiler_env
from syntax.c.syntax_tree import read_tree, stored_at

FRONTS = (('cc', '.c'), ('c++', '.cpp'))
OTHERS = ('x86_64-pc-windows-msvc', 'aarch64-pc-windows-msvc', 'x86_64-freestanding', 'aarch64-freestanding',
          'wasm32-freestanding')
NO_LIBRARY = '-msvc'
DEFINED = re.compile(r'^#define (\w+)', re.M)
FEATURES = re.compile(r'\n {4}\.cpu_features = \.\{\n(.*?)\n {4}\}', re.S)
OF_ONE, WORD = re.compile(r'^ {8}\.(\w+) = \.\{\n(.*?)\n {8}\}', re.S | re.M), re.compile(r'"([^"]+)"')
KEPT, WORDS = 64, ('ZIG_', 'CCC_', 'CLANG_')
FREE_WORDS = 'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR', 'ZIG_PROGRESS'
OWN = code_mark('building')


@dataclasses.dataclass
class Macros:
    targets: dict
    others: dict
    featured: set

    def known(self):
        return self.featured.union(*self.targets.values(), *self.others.values())


def macros_given(values, rows):
    trees, zig = Path(values['build']) / 'trees', Path(values['zig'])
    folder, compiler = store_folder() / 'macros' if zig.is_relative_to(store_folder()) else trees, zig.stat()
    words = sorted(one for one in os.environ.items() if one[0].startswith(WORDS) and one[0] not in FREE_WORDS)
    asked = [(name, end, [values['zig'], 'clang' if name.endswith(NO_LIBRARY) else front, '-target', name, *words])
             for name, words in rows for front, end in FRONTS]
    key = hashlib.sha256(json.dumps([asked, words, compiler.st_mtime_ns, compiler.st_size, OWN]).encode()).hexdigest()
    stored = read_tree(folder / (key + '.json'), key)
    if stored is None:
        stored = macros_told(trees, asked, values['jobs'])
        with contextlib.suppress(OSError):
            stored_at(folder / (key + '.json'), stored)
            if folder != trees:
                old_removed(folder)
                only_newest(folder.glob('*.json'), KEPT)
    return {name: set(names) for name, names in stored.items()}


def macros_told(folder, asked, jobs):
    folder.mkdir(parents=True, exist_ok=True)
    for _, end in FRONTS:
        text_written(folder / ('empty' + end), '')
    commands = [[*words, '-E', '-dM', (folder / ('empty' + end)).as_posix()] for _, end, words in asked]
    found = {}
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        for (name, _, _), text in zip(asked, pool.map(said_by, commands)):
            found[name] = sorted({*found.get(name, ()), *DEFINED.findall(text)})
    return found


def said_by(command):
    return subprocess.run(command, stdout=subprocess.PIPE, check=True, env=compiler_env()).stdout.decode()


def predefined(config, values):
    flags, rows = [[], config['variables']['optimize'], config['debug']['optimize']], []
    for one in config['targets'].values():
        rows += [(one['triple'], ['-mcpu=' + one['cpu'], *more]) for more in (*flags, one['sanitize'])]
    return macros_given(values, rows)


def features_of(values):
    found = FEATURES.search(said_by([values['zig'], 'targets']).replace('\r\n', '\n'))
    return {name: WORD.findall(text) for name, text in OF_ONE.findall(found.group(1))}


def all_macros(config, values):
    features, triples = features_of(values), [one['triple'] for one in config['targets'].values()]
    wide = {triple.partition('-')[0]: triple for triple in (*OTHERS[-1:], *triples)}
    rows = [(triple, ['-mcpu=' + '+'.join(['baseline', *features[name]])]) for name, triple in wide.items()]
    return Macros(predefined(config, values), macros_given(values, [(name, []) for name in OTHERS]),
                  set().union(*macros_given(values, rows).values()))

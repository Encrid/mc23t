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
macros_given The answers stay beside the trees, with the commands as the key.
"""
import concurrent.futures
import dataclasses
import hashlib
import json
import re
import subprocess
from pathlib import Path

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
OWN = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


@dataclasses.dataclass
class Macros:
    targets: dict
    others: dict
    featured: set

    def known(self):
        return self.featured.union(*self.targets.values(), *self.others.values())


def macros_given(values, rows):
    folder, commands = Path(values['build']) / 'trees', []
    folder.mkdir(parents=True, exist_ok=True)
    for name, words in rows:
        for front, end in FRONTS:
            empty = folder / ('empty' + end)
            text_written(empty, '')
            words_of = [values['zig'], 'clang' if name.endswith(NO_LIBRARY) else front, '-target', name, *words]
            commands.append((name, [*words_of, '-E', '-dM', empty.as_posix()]))
    key = hashlib.sha256(json.dumps([commands, OWN]).encode()).hexdigest()
    stored = read_tree(folder / (key + '.json'), key)
    if stored is None:
        with concurrent.futures.ThreadPoolExecutor(values['jobs']) as pool:
            texts = list(pool.map(lambda one: said_by(one[1]), commands))
        stored = {}
        for (name, _), text in zip(commands, texts):
            stored[name] = sorted({*stored.get(name, ()), *DEFINED.findall(text)})
        stored_at(folder / (key + '.json'), stored)
    return {name: set(names) for name, names in stored.items()}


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

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""intrinsic_names asks the compiler which names a header of the intrinsics
gives.

Such a name can look like an extension of the compiler. A list of them would
lack the next one, and the header knows each of them.

INTRINSICS     The headers for the instructions of a family of processors.
OF_WINDOWS     The guide of C++ does not list this header, so the include is a
               fault. Its names are not a second one. clang has it for Linux
               too, where it includes a header that is not there.
lines_for      A line for each name stops if the name is no function, no type
               and no macro. The compiler tells the number of that line.
NEVER          No compiler and no header has this name. If it does not stop the
               compiler, then the compiler did not read the names.
LIBRARY        A header of the intrinsics includes some of these. Their names
               are none of an instruction.
BUILT_IN       What the compiler says of a function that it has with no header.
               If only 1 family of processors has it, it is an instruction. But
               the header has the public name of a `__builtin_`.
intrinsics_in  A name counts if it stops the compiler with LIBRARY alone, and
               does not stop it with the header too. The headers show each
               instruction only to a processor with all features. 1 header at a
               time, since a target lacks most of them.
FLAGS          With no `-c`, zig builds the library of C for that processor
               too. This fails, and mixes its text with that of clang.
"""
import concurrent.futures
import hashlib
import itertools
import json
import re
import subprocess
from pathlib import Path

from building.c.predefined_macros import features_of
from core.own_code import code_mark
from core.own_writes import text_written
from core.report import die
from core.tool_commands import compiler_env
from syntax.c.syntax_tree import read_tree, stored_at

INTRINSICS = re.compile(r'(?:[a-z]*mmintrin|x86intrin|cpuid|arm_\w+|wasm_simd128)\.h')
OF_WINDOWS = 'intrin.h'
ONLY = {OF_WINDOWS: 'defined(_WIN32) && '}
ASKED = '#ifndef %s\ntypeof(%s) *asked_%d;\n#endif\n'
NEVER = '__asked_never'
LIBRARY = ('stddef.h', 'stdint.h', 'limits.h', 'stdlib.h', 'string.h', 'errno.h')
READ = '#if %s__has_include(<%s>)\n#include <%s>\n#endif\n'
FLAGS = ('-c', '-std=c23', '-fsyntax-only', '-ferror-limit=0', '-w')
STOPPED = re.compile(r'(?m)^(?:.*[/\\])?intrinsics_\d+\.c:(\d+):\d+: error: (.*)')
BUILT_IN, OF_COMPILER = 'builtin functions must be directly called', '__builtin_'
WASM = 'wasm32-freestanding'
OWN = code_mark('building')


def lines_for(names, headers):
    return ''.join([READ % (ONLY.get(one, ''), one, one) for one in headers]
                   + [ASKED % (name, name, at) for at, name in enumerate(names)])


def names_known(command, names, headers):
    said = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, env=compiler_env())
    text = said.stdout.decode('utf-8', 'replace').replace('\r', '')
    stopped = {int(line): why for line, why in reversed(STOPPED.findall(text))}
    first = READ.count('\n') * len(headers) + 2
    said_of = {name: stopped.get(first + at * ASKED.count('\n')) for at, name in enumerate(names)}
    if not said_of[NEVER]:
        die('clang does not tell which names a header gives: %s' % (text[-900:] or 'it says nothing'))
    return {name for name, why in said_of.items() if why is None}, {
        name for name, why in said_of.items() if why == BUILT_IN and not name.startswith(OF_COMPILER)}


def names_of_all(targets):
    known = {name for (alone, _), *others in targets for more, _ in others for name in more - alone}
    built = [found for (_, found), *_ in targets]
    return known | set().union(*built) - set.intersection(*built)


def intrinsics_in(config, values, names, headers):
    names = [*sorted(names), NEVER]
    headers = sorted(one for one in headers if one == OF_WINDOWS or INTRINSICS.fullmatch(one))
    if not names[1:] or not headers:
        return set()
    folder, features, commands = Path(values['build']) / 'trees', features_of(values), []
    folder.mkdir(parents=True, exist_ok=True)
    texts = [LIBRARY, *((*LIBRARY, header) for header in headers)]
    for number, read in enumerate(texts):
        text_written(folder / ('intrinsics_%d.c' % number), lines_for(names, read))
    for triple in (*(one['triple'] for one in config['targets'].values()), WASM):
        wide = '-mcpu=' + '+'.join(['baseline', *features[triple.partition('-')[0]]])
        commands += [([values['zig'], 'cc', '-target', triple, wide, *FLAGS, (folder / (
            'intrinsics_%d.c' % number)).as_posix()], read) for number, read in enumerate(texts)]
    key = hashlib.sha256(json.dumps([commands, names, OWN]).encode()).hexdigest()
    stored = read_tree(folder / (key + '.json'), key)
    if stored is None:
        with concurrent.futures.ThreadPoolExecutor(values['jobs']) as pool:
            known = list(pool.map(lambda one: names_known(one[0], names, one[1]), commands))
        stored = dict.fromkeys(sorted(names_of_all(list(itertools.batched(known, len(texts))))), True)
        stored_at(folder / (key + '.json'), stored)
    return set(stored)

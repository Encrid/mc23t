# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""system_names finds which names belong to the library of a system.

Such a name looks like an extension of the compiler. But its repair is another
one: the system has a public function for the same value.

system_query The compiler tells if it knows a name itself. The questions stand
             before the headers, since a header can make a macro of the name.
             _GNU_SOURCE opens the names that Linux gives only on demand.
shown_by     A header that stops the compiler still shows what comes before it.
macros_inside
             All macros that such a header gives.
names_inside The other names that a header of a target holds. The headers are
             those that the code includes with `<`. A target can lack one.
"""
import concurrent.futures
import re
import subprocess
from pathlib import Path

from building.c.predefined_macros import DEFINED
from core.own_writes import text_written
from core.tool_commands import compiler_env

SHOWS = ('-D_GNU_SOURCE', '-E', '-dD')
FRONTS = (('cc', '.c'), ('c++', '.cpp'))
WORD, FREE = re.compile(r'\b__\w+'), 'c23b_free_%d'
ASKED = '#if !__has_builtin(%s) && __is_identifier(%s)\n' + FREE + '\n#endif\n'
READ = '#if __has_include(<%s>)\n#include <%s>\n#endif\n'


def system_query(names, headers):
    return ''.join([ASKED % (name, name, at) for at, name in enumerate(names)] + [READ % (one, one) for one in headers])


def shown_by(command):
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False, env=compiler_env())
    return done.stdout.decode('utf-8', 'replace')


def texts_shown(config, values, names, headers):
    folder, commands = Path(values['build']) / 'trees', []
    folder.mkdir(parents=True, exist_ok=True)
    for front, end in FRONTS:
        source = folder / ('system_names' + end)
        text_written(source, system_query(names, headers))
        commands += [[values['zig'], front, '-target', one['triple'], '-mcpu=' + one['cpu'], *SHOWS, source.as_posix()]
                     for one in config['targets'].values()]
    with concurrent.futures.ThreadPoolExecutor(values['jobs']) as pool:
        return list(pool.map(shown_by, commands))


def macros_inside(config, values, headers):
    return {name for text in texts_shown(config, values, [], sorted(headers)) for name in DEFINED.findall(text)}


def names_inside(config, values, names, headers):
    names, found = sorted(names), set()
    for text in texts_shown(config, values, names, sorted(headers)) if names and headers else ():
        words = set(WORD.findall(text))
        found.update(name for at, name in enumerate(names) if name in words and FREE % at + '\n' in text)
    return found

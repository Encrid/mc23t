# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""languages tells what my_toolchain has for each language. [languages] in the
settings of the tools states a part. The modules with the language in their
path are the other part. A tool goes through both, and names no language.

HEADERS          A compiler reads such a file only as a part of a source.
MODULES          The folder of each module that a language can have. No setting
                 names a module: its path does.
unstated         A module that is not there must be in lacks, and one that is
                 there must not. So a language that misses something says it.
                 A language with its own tools has tool_values, and one that
                 reads the headers of others has taken_headers.
OF_A_KEY         The key of the row that says that a module is there.
language_module  None: the language lacks it.
hide_variables   A program must do the same for each person. So no program of a
                 run gets a variable that starts like a word in `hides`. Then
                 only the files of the tools state how it runs. Windows gives
                 each name in capital letters.
language_named   The end of the name decides. None: no language has it.
"""
import functools
import importlib
import os

from core.folders import SOURCE
from core.report import die
from core.settings import tools_table

LANGUAGES = tools_table()['languages']
HEADERS = tuple(end for row in LANGUAGES.values() for end in row.get('headers', []))
ENDINGS = {end: name for name, row in LANGUAGES.items() for end in row['endings']}
MODULES = {'text_rules': 'syntax', 'file_uses': 'building', 'tool_values': 'fetching',
           'changed_copy': 'instrumenting', 'first_files': 'setup', 'taken_headers': 'building'}
OF_A_KEY = {'tool_values': 'fetch', 'taken_headers': 'includes'}


def unstated():
    for name, row in LANGUAGES.items():
        there = {module: SOURCE / folder / name / (module + '.py') for module, folder in MODULES.items()}
        there['checks'] = SOURCE / 'checks' / name
        lacks = row['lacks'] + [module for module, key in OF_A_KEY.items() if key not in row]
        for module, path in there.items():
            if path.exists() == (module in lacks):
                die('toolchain.toml: [languages.%s] lacks %s, and %s is there: correct one of the 2'
                    % (name, module if path.exists() else 'nothing of ' + module,
                       path.name if path.exists() else 'no ' + path.name))


@functools.cache
def language_module(language, module):
    unstated()
    row = LANGUAGES[language]
    if module in row['lacks'] or OF_A_KEY.get(module, 'lacks') not in row:
        return None
    return importlib.import_module('%s.%s.%s' % (MODULES[module], language, module))


def hide_variables():
    starts = tuple(start for row in LANGUAGES.values() for start in row.get('hides', []))
    for name in [name for name in os.environ if name.upper().startswith(starts)]:
        del os.environ[name]


def language_named(path):
    last = path.rpartition('/')[2]
    return ENDINGS.get(last[last.rfind('.'):]) if '.' in last else None


def title_of(name):
    return LANGUAGES[name]['title']


def lacking(language, what):
    reason = LANGUAGES[language].get('nothing', {}).get(what)
    return '%s has no %s%s' % (title_of(language), what, ', since ' + reason if reason else '')

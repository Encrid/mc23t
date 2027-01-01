# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""text_rules reads what a shader imports, and says that it reads no variable of
the environment.

ENVIRONMENT  A shader runs where no environment is, so nothing fits this.
PASCAL       None: a file of Slang has its name in snake_case.
NAMED        An import, or a part of the same module, as a name or as a text.
             It also takes each comment and each other text, so an import in
             one of them is none.
passed_on    An `__exported import` gives the names of the module to each file
             that imports this one, and so does a part of the module.
files_of     The compiler reads a `_` of a name as a `_` or as a `-`.
"""
import re

ENVIRONMENT = re.compile(r'(?!)')
PASCAL = None
END = '.slang'
NAMED = re.compile(r'\b(?:import|__include)\s+(?:"([^"\n]+)"|([A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*))\s*;'
                   r'|/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"', re.S)


def module_named(found):
    return found.group(1) or '/'.join(re.split(r'\s*\.\s*', found.group(2) or ''))


def names_in(text):
    return [name for name in dict.fromkeys(module_named(found) for found in NAMED.finditer(text)) if name]


def passed_on(text):
    return {module_named(found) for found in NAMED.finditer(text) if module_named(found)
            and (found.group().startswith('__include') or text[:found.start()].endswith('__exported '))}


def files_of(name):
    whole = name if name.endswith(END) else name + END
    return list(dict.fromkeys((whole, whole.replace('_', '-'))))

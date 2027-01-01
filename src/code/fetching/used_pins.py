# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""used_pins gets the tools that only the start of a program needs, if a command
uses them.

A language states their names in tests, and each name is a variable of the
commands. A build and a check never need such a tool. A case needs it, and a
package that starts its programs.

start_tools    The names of these tools for the languages of the project.
variables_in   A variable can hold other variables, so each of them counts too.
with_pins  A tool that is not there stops the run with its reason. So no case
           is left out for it.
"""
from pathlib import Path

from core.file_classes import languages_in
from core.languages import LANGUAGES
from core.variables import NAME, strings
from fetching.pins import fetch_pin


def variables_in(item, values):
    found, waiting = set(), strings(item)
    while waiting:
        for name in {match.group(1) for match in NAME.finditer(waiting.pop())} - found:
            found.add(name)
            waiting += strings(values.get(name, ''))
    return found


def start_tools(root):
    return {name for language in languages_in(Path(root)) for name in LANGUAGES[language].get('tests', [])}


def with_pins(config, values, commands):
    stated = start_tools(values['root'])
    used = stated & variables_in(commands, values) if stated else ()
    return dict(values, **{name: fetch_pin(config, name, values['home']).as_posix() for name in sorted(used)})

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_pins gets the tools that only a test needs, if a chosen case uses them.

A language states their names in tests, and each name is a variable of the
cases. A build, a check and a package never need such a tool.

variables_in   A variable can hold other variables, so each of them counts too.
with_pins  A tool that is not there stops the run with its reason. So no case
           is left out for it.
"""
from pathlib import Path

from core.file_classes import languages_in
from core.languages import LANGUAGES
from core.variables import NAME
from fetching.pins import fetch_pin
from testing.cases import strings


def variables_in(item, values):
    found, waiting = set(), strings(item)
    while waiting:
        for name in {match.group(1) for match in NAME.finditer(waiting.pop())} - found:
            found.add(name)
            waiting += strings(values.get(name, ''))
    return found


def with_pins(config, values, groups):
    stated = {name for language in languages_in(Path(values['root'])) for name in LANGUAGES[language].get('tests', [])}
    used = stated & variables_in([cases for _, cases in groups], values) if stated else ()
    return dict(values, **{name: fetch_pin(config, name, values['home']).as_posix() for name in sorted(used)})

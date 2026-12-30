# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copies makes the changed copy of the sources for 1 run: a call fails, a
resource is counted, or a branch is measured.

Each language writes its own files: changed_copy in its folder. A language with
no such module is told, since its code runs as it is. A run that reads no code
is a fault.

Change   What the run asks of each language. kinds is empty if the run counts
         nothing. first is the first free place in the results.
"""
import dataclasses
from pathlib import Path

from core.file_classes import CODE, taken
from core.languages import LANGUAGES, language_module, title_of
from core.report import die
from instrumenting.branch_places import gets_probes, parts
from instrumenting.copied_trees import begun
from instrumenting.failing_calls import failing_calls
from instrumenting.resource_leaks import counted_kinds

TOPS = ('src/', 'include/')


@dataclasses.dataclass(frozen=True)
class Change:
    run: str
    calls: dict
    kinds: list
    measures: bool
    claimed: object
    phases: object = None
    first: int = 0


def writers(root):
    found, unread = [], {}
    for language, row in LANGUAGES.items():
        files = [path for path in taken(root, (CODE,), (language,)) if path.startswith(TOPS)]
        module = language_module(language, 'changed_copy')
        if module and module.HOLD == ('hold' in row['lacks']):
            die('toolchain.toml: [languages.%s] lacks and HOLD of its changed_copy.py say different things' % language)
        if files and module:
            found.append(module)
        elif files:
            unread[title_of(language)] = len(files)
    return found if found else die('this run reads no code. ' + unread_said(unread)), unread


def unread_said(unread):
    return 'not measured: %s' % (', '.join('%d files of %s' % (count, title) for title, count in unread.items())
                                 or 'the project has no code in src or include')


def copies_made(config, values, run, counts=False, measures=False, named=(), claimed=None, phases=None):
    change = Change(run, failing_calls(config, values), counted_kinds(config, values) if counts else [], measures,
                    lambda path: gets_probes(config, path, named, claimed), phases)
    modules, unread = writers(Path(values['root']))
    found = {'probes': {}, 'gaps': {}, 'counting': [], 'kinds': change.kinds, 'unread': unread}
    begun(values, run)
    for module in modules:
        probes, gaps, counting = module.changed_copy(config, values, change)
        found['probes'].update(probes)
        found['gaps'].update(gaps)
        found['counting'] += counting
        change = dataclasses.replace(change, first=parts(probes, change.first)[1])
    if phases:
        phases.done('the rewrite')
    return found

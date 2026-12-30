# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copies makes the changed copy of the sources for 1 run: a call fails, a
resource is counted, or a branch is measured.

Each language writes its own files: changed_copy in its folder. A language with
no such module is told, since its code runs as it is. A run that reads no code
is a fault.

writers  A language can state in nothing why a run finds nothing in its code.
         The run says it, and that is an answer. A language with no module has
         no answer. So a run is red if that is all that it can read.
FAIL     A case asks for a call that fails. If no code has a call, the case
         asks for what cannot be, and the run stops.
places_settled
         Some places of a branch are known only after the build of the copy.
         The probes of another language have their places then, and keep them.
Change   What the run asks of each language. kinds is empty if the run counts
         nothing. first is the first free place in the results.
"""
import dataclasses
from pathlib import Path

from core.file_classes import CODE, taken
from core.languages import LANGUAGES, language_module, language_named, title_of
from core.report import die
from instrumenting.branch_places import gets_probes, parts
from instrumenting.copied_trees import begun
from instrumenting.failing_calls import failing_calls
from instrumenting.resource_leaks import counted_kinds

TOPS, FAIL = ('src/', 'include/'), 'fail'


@dataclasses.dataclass(frozen=True)
class Change:
    run: str
    calls: dict
    kinds: list
    measures: bool
    claimed: object
    phases: object = None
    first: int = 0
    places: set = dataclasses.field(default_factory=set)


def places_settled(values, run, written):
    before = parts(written['probes'])[0]
    for language in LANGUAGES:
        module = language_module(language, 'changed_copy')
        if module and hasattr(module, 'places_built'):
            module.places_built(values, run, written)
            after = parts(written['probes'])[0]
            moved = [path for path in before if before[path][0] != after[path][0] and language_named(path) != language]
            if moved:
                die('the places of %s are written before the build, so it stands above [languages.%s] in toolchain.toml'
                    % (moved[0], language))


def writers(root, reads):
    modules, measured, unread, nothing = [], set(), [], []
    for language, row in LANGUAGES.items():
        files = [path for path in taken(root, (CODE,), (language,)) if path.startswith(TOPS)]
        module, name = language_module(language, 'changed_copy'), '%d files of %s' % (len(files), title_of(language))
        if module and module.HOLD == ('hold' in row['lacks']):
            die('toolchain.toml: [languages.%s] lacks and HOLD of its changed_copy.py say different things' % language)
        if files and module:
            why = {one: row['nothing'][one] for one in reads if one in row.get('nothing', {})}
            modules.append(module)
            measured |= set(reads) - set(why)
            nothing += ['%s: nothing in %s, since %s' % (one, name, why[one]) for one in why]
        elif files:
            unread.append(name)
    if any(one not in measured and (unread or not modules or one == FAIL) for one in reads):
        die('this run reads no code. ' + '; '.join(nothing + [unread_said(unread)] * bool(unread or not nothing)))
    return modules, unread, nothing


def unread_said(unread):
    return 'not measured: %s' % (', '.join(unread) or 'the project has no code in src or include')


def copies_made(config, values, run, counts=False, measures=False, named=(), claimed=None, phases=None):
    change = Change(run, failing_calls(config, values), counted_kinds(config, values) if counts else [], measures,
                    lambda path: gets_probes(config, path, named, claimed), phases)
    reads = ['leaks'] * counts + ['branches'] * measures or [FAIL]
    modules, unread, nothing = writers(Path(values['root']), reads)
    found = {'probes': {}, 'gaps': {}, 'counting': [], 'kinds': change.kinds, 'unread': unread,
             'nothing': nothing, 'places': change.places}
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

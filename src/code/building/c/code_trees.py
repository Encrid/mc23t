# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_trees gives the trees of all the code in C and C++ to a check, and
tells which code no tree shows.

A check that leaves code unread and says nothing is worse than no check. So
each check on trees starts here, and none can pass while code is unread.

written_alone  A source that only includes 1 header. Each header has one, so
            a header that nobody includes is read too. The declaration at its
            end makes it a whole source, also if the header has only macros.
flags_from  The artifact whose source includes the header, first one for this
            target, and first the code before the tests. If no source includes
            it, the header gets the folders of all artifacts, and no define.
Code        found has what the check takes from each tree, for each language.
            faults has the code that nothing reads. others has the code that
            another target reads, and directives the files with no declaration.
            unread counts the files with a fault. files has the files of each
            language, as header_rows finds them. branches has the code
            behind #if that no command of this target takes.
shared      The headers of Code whose code only a different language reads.
header_rows  A header that a build of others compiles goes to the language of
            its command, since a .h can hold C++ there.
code        The commands of this target that compile code, and the source that
            stands for each header.
tests       The commands of the tests that are no command of the code. If only
            such a command takes a branch of the code, the checks read its
            tree too. It proves no file, since a test is no build.
shown       The facts of the sources, then those of each header that no source
            shows. Each other header only compiles alone.
proven_for  The proof is a tree for the other target, and not a name. A source
            that this target does not compile needs none. The run for its own
            target must show it, and cannot point back.
Common      What all targets and languages of a run use: the hashes of the
            files, and the processes that read the trees.
said        What a check prints, and its fault. code_in_trees names each file.
"""
import copy
import dataclasses
from pathlib import Path

from building.build_setup import ready
from building.c.given_commands import LANGUAGE
from building.c.given_trees import Given
from building.c.syntax_tree_steps import EVERY, dump_jobs, dumped_rows, plans_of
from building.c.taken_branches import Branches, Compile
from building.header_readers import lines_of_others
from building.step_inputs import planned
from core.c.includes import includers
from core.file_classes import CODE, TEST, taken
from core.files import write_whole
from core.languages import HEADERS, LANGUAGES, language_named
from core.memory import floor_of
from core.other_builds import builds_apart
from core.report import die
from syntax.c.c_source import Source
from syntax.c.front_commands import Fronts
from syntax.c.syntax_tree import tree_key
from syntax.c.tree_facts import Job, Maker, Readers, facts_of

WHOLE = '\nstatic_assert(true);\n'
NAMED = 'code_in_trees names each one'


def written_alone(values, header, language):
    end = next(end for end in LANGUAGES[language]['endings'] if end not in HEADERS)
    path = Path(values['out']) / 'obj' / 'headers' / (header + end)
    text = '#include "%s"\n%s' % ((Path(values['root']) / header).as_posix(), WHOLE)
    write_whole(path, text)
    return path


@dataclasses.dataclass
class Common:
    readers: Readers
    memo: dict = dataclasses.field(default_factory=dict)


class Target:
    def __init__(self, config, values, language, every, shared):
        self.config, self.values, self.language, self.shared = config, values, language, shared
        self.root, self.plans = Path(values['root']), plans_of(config, values)
        self.rows = dumped_rows(self.plans, False, language)
        self.compiled = {path for *_, sources in self.rows for path in sources}
        self.steps = [(one, mine) for one, kind, mine in self.plans if 'each' in kind]
        both = next((one['name'] for one, _ in self.steps if 'commands' in one), None)
        if both:
            die('%s states commands, and its kind compiles each source: remove commands' % both)
        self.given = Given(values, [(one, mine) for one, kind, mine in self.plans if builds_apart(one, kind)], every)
        self.asked, self.front = [], Fronts(self.root, values['jobs'])
        self.maker = Maker(self.root, Path(values['build']) / 'trees', language, values['jobs'], floor_of(config))

    def flags_from(self, header, reached):
        def rank(row):
            sources = reached.get(header, set()) & {one for one in row[1]['sources']
                                                    if language_named(one) == self.language}
            return (not sources, row[1]['target'] != self.values['target'],
                    not any(one.startswith('src/') for one in sources))
        best = min(self.steps, key=rank, default=None)
        return None if best is None or rank(best)[0] else best[0]

    def folders(self):
        return list(dict.fromkeys(folder for one, mine in self.steps if mine['target'] == self.values['target']
                                  for folder in one.get('include', [])))

    def header_rows(self, headers, reached):
        groups, sources, self.asked = {}, {}, []
        compiled = {path for _, mine in self.steps for path in mine['sources']}
        for header in headers:
            command = self.given.claimed(header, reached, compiled)
            if (LANGUAGE[self.language] != command.language) if command else language_named(header) != self.language:
                continue
            sources[header] = written_alone(self.values, header, self.language)
            if command:
                self.asked.append((command, sources[header].as_posix(), {header}))
                continue
            artifact = self.flags_from(header, reached)
            name = artifact['name'] if artifact else ''
            groups.setdefault(name, (artifact, []))[1].append(sources[header].as_posix())
        rows = []
        for artifact, paths in groups.values():
            one = dict(artifact or {'name': 'headers', 'kind': 'archive.' + self.language, 'include': self.folders()},
                       sources=paths)
            kind, mine = planned(self.config, self.values, one)
            rows.append((artifact or one, kind, mine, mine['sources']))
        given = {source for _, source, _ in self.asked}
        return rows, {source if source in given or not path.is_relative_to(self.root) else
                      path.relative_to(self.root).as_posix(): header
                      for header, path in sources.items() for source in [path.as_posix()]}

    def compiles(self, rows, headers=()):
        jobs = dump_jobs(self.config, self.values, EVERY, None, self.language, rows)
        return [Compile(source, command, key, {dict(headers).get(source, source)}, held)
                for (source, _), (command, _) in jobs.items()
                for key, held in [tree_key(self.root, command, self.shared.memo)]]

    def code(self, headers, reached):
        rows, alone = self.header_rows(headers, reached)
        return self.compiles(self.rows + rows, alone) + self.given.compiles(self.language, self.asked), alone

    def tests(self, known):
        rows, found = dumped_rows(self.plans, EVERY, self.language), {one.key for one in known}
        return [one for one in self.compiles(rows) if one.key not in found]

    def facts_told(self, compiles, name, failed, alone=False):
        jobs = [Job(one.source, one.command, one.key, one.held, one.every, alone) for one in compiles]
        found = facts_of(self.maker, jobs, self.front, name, failed, self.shared.readers) if jobs else []
        return [one for one in found if one]

    def shown(self, compiles, name, failed, alone):
        found = self.facts_told([one for one in compiles if one.source not in alone], name, failed)
        seen, left = {path for files, _ in found for path in files}, [one for one in compiles if one.source in alone]
        found += self.facts_told([one for one in left if alone[one.source] in seen], name, failed, True)
        return found + self.facts_told([one for one in left if alone[one.source] not in seen], name, failed)


class Code:
    def __init__(self):
        self.found, self.seen, self.faults, self.others, self.directives, self.unread = {}, set(), [], [], [], 0
        self.files, self.targets, self.reached, self.branches, self.shared = {}, {}, {}, None, set()

    def others_told(self):
        if self.others or self.directives:
            print('%d files are for another target or language, and %d have only directives: %s'
                  % (len(self.others), len(self.directives), NAMED))

    def said(self):
        self.others_told()
        if self.unread:
            return ['no tree shows the code of %d files: %s' % (self.unread, NAMED)]
        return ['the trees have %d faults: %s' % (len(self.faults), NAMED)] if self.faults else []


def why_not(root, header, said):
    line = next((one for one in said.splitlines() if ' error: ' in one), said.splitlines()[-1])
    line = line.replace('\\', '/').replace(root.as_posix() + '/', '')
    return '%s:1: H1 this header does not compile alone: %s' % (header, line)


def other_targets(args, here):
    for name in here.config['targets']:
        if name != here.values['target']:
            asked = copy.copy(args)
            asked.target = name
            try:
                yield name, Target(*ready(asked), here.language, here.given.every, here.shared), None
            except SystemExit as stop:
                yield name, None, str(stop)


def proven_for(others, path, here, reached):
    reasons = [why for _, _, why in others if why]
    for name, there, _ in others:
        if there is None:
            continue
        alone = {}
        if path.endswith(HEADERS):
            rows, alone = there.header_rows([path], reached)
        elif path not in there.compiled:
            continue
        elif path not in here.compiled:
            return name, reasons
        else:
            rows = [(one, kind, mine, [path]) for one, kind, mine, sources in there.rows if path in sources]
        compiles = there.compiles(rows, alone)
        failed = {one.source: None for one in compiles}
        if any(path in files for files, _ in there.facts_told(compiles, 'data', failed)):
            return name, reasons
    return None, reasons


def sorted_out(args, here, paths, code, failed, reached):
    others, waiting, taken_there = [], sorted(paths - (code.seen - set(failed))), None
    for path in waiting:
        text = (here.root / path).read_text(encoding='utf-8')
        if path not in failed and not Source(path, text).whole.strip():
            code.directives.append(path)
            continue
        if path in here.given.files:
            code.unread += 1
            if path in failed:
                code.faults.append(why_not(here.root, path, failed[path]))
            elif here.given.files[path] in {name for name, *_ in here.given.rows}:
                code.faults.append('%s:1: X2 no command of the artifact %s compiles the code of this file'
                                   % (path, here.given.files[path]))
            continue
        if taken_there is None and path not in failed:
            taken_there = lines_of_others(args, here.config, waiting)
        if path not in failed and taken_there.get(path):
            code.shared.add(path)
            code.others.append('%s: its code is for a different language, whose compile reads it' % path)
            continue
        others = others or list(other_targets(args, here))
        target, reasons = (None, []) if path in code.seen else proven_for(others, path, here, reached)
        if target:
            code.others.append('%s: its code is for %s, and the run for that target reads it' % (path, target))
            continue
        code.unread += 1
        if path in failed:
            code.faults.append(why_not(here.root, path, failed[path]))
        else:
            code.faults.append('%s:1: X2 no target compiles the code of this file, so no tree shows it%s'
                               % (path, ''.join('; ' + one for one in reasons)))


def code_of(args, config, values, name, languages=('c', 'cxx')):
    with Readers() as readers:
        return code_read(args, config, values, name, languages, Common(readers))


def code_read(args, config, values, name, languages, shared):
    code, root = Code(), Path(values['root'])
    every = taken(root, (CODE, TEST), ('c', 'cxx'))
    reached = code.reached = includers(root, every, HEADERS)
    code_files = taken(root, (CODE,), ('c', 'cxx'))
    headers, plans = [path for path in code_files if path.endswith(HEADERS)], []
    code.branches = Branches(root, code_files, every, reached)
    for language in languages:
        here = code.targets[language] = Target(config, values, language, every, shared)
        compiles, alone = here.code(headers, reached)
        code.branches.take_away(here, compiles)
        plans.append((here, compiles, alone))
    for here, compiles, alone in plans:
        tests = code.branches.takers_of(here, here.tests(compiles)) if code.branches.left else []
        failed = dict.fromkeys([*alone, *(one.source for one in compiles if one.every is not None)])
        shown = here.shown(compiles, name, failed, alone)
        code.found[here.language] = [one for _, one in shown + here.facts_told(tests, name, {})]
        code.seen |= {path for files, _ in shown for path in files}
        paths = {path for path in code_files if not path.endswith(HEADERS) and language_named(path) == here.language}
        code.faults += here.given.unusable(failed, alone)
        code.faults += [one for one in [*here.given.faults, *here.given.old(alone.values())] if one not in code.faults]
        code.files[here.language] = paths | set(alone.values())
        sorted_out(args, here, code.files[here.language], code,
                   {alone[source]: said for source, said in failed.items() if said and source in alone}, reached)
    return code

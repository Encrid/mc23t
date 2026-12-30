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
files_shown The files that have a declaration in the tree.
Code        found has what the check takes from each tree, for each language.
            faults has the code that nothing reads. others has the code that
            another target reads, and directives the files with no declaration.
            unread counts the files with a fault. files has the files of each
            language, as header_rows finds them.
header_rows  A header that a build of others compiles goes to the language of
            its command, since a .h can hold C++ there.
proven_for  The proof is a tree for the other target, and not a name. A source
            that this target does not compile needs none. The run for its own
            target must show it, and cannot point back.
said        What a check prints, and its fault. code_in_trees names each file.
"""
import copy
import hashlib
from pathlib import Path

from building.build_setup import ready
from building.c.given_commands import LANGUAGE
from building.c.given_trees import Given, without_made
from building.c.syntax_tree_steps import dumped_rows, each
from building.project_parts import artifacts
from building.step_inputs import planned
from core.c.includes import includers
from core.file_classes import CODE, TEST, taken
from core.languages import HEADERS, LANGUAGES, language_named
from core.report import die
from syntax.c.c_source import Source
from syntax.c.syntax_tree import HOLDERS, project_path

OWN = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
WHOLE = '\nstatic_assert(true);\n'
NAMED = 'code_in_trees names each one'


def files_shown(root, nodes):
    found = set()
    for node in nodes:
        if isinstance(node, dict) and 'kind' in node:
            loc = node.get('loc', {})
            found.add(project_path(loc.get('expansionLoc', loc), root))
            found |= files_shown(root, node.get('inner', [])) if node['kind'] in HOLDERS else set()
    return found - {None}


def with_files(use):
    return lambda root, source, tree: [sorted(files_shown(root, tree.get('inner', []))), use(root, source, tree)]


def written_alone(values, header, language):
    end = next(end for end in LANGUAGES[language]['endings'] if end not in HEADERS)
    path = Path(values['out']) / 'obj' / 'headers' / (header + end)
    text = '#include "%s"\n%s' % ((Path(values['root']) / header).as_posix(), WHOLE)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8', newline='\n')
    return path


class Target:
    def __init__(self, config, values, language, every):
        self.config, self.values, self.language = config, values, language
        self.root, self.rows = Path(values['root']), dumped_rows(config, values, False, language)
        self.compiled = {path for *_, sources in self.rows for path in sources}
        found = [(artifact, *planned(config, values, artifact)) for artifact in artifacts(config)]
        self.steps = [(one, mine) for one, kind, mine in found if 'each' in kind]
        both = next((one['name'] for one, _ in self.steps if 'commands' in one), None)
        if both:
            die('%s states commands, and its kind compiles each source: remove commands' % both)
        self.given = Given(values, [(one, mine) for one, kind, mine in found if 'each' not in kind], every)
        self.asked = []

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
                self.asked.append((command, sources[header].as_posix()))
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
        given = {source for _, source in self.asked}
        return rows, {source if source in given or not path.is_relative_to(self.root) else
                      path.relative_to(self.root).as_posix(): header
                      for header, path in sources.items() for source in [path.as_posix()]}

    def trees(self, use, rows, failed, mark=None, given=()):
        if not given and not any(sources for *_, sources in rows):
            return []
        apart = {source for source, _ in given}

        def used(root, source, tree):
            nodes = tree.get('inner', [])
            tree = dict(tree, inner=without_made(root, nodes, self.given.every)) if source in apart else tree
            return with_files(use)(root, source, tree)
        found = [one for one, _ in each(self.config, self.values, used, mark=mark and mark + OWN,
                                        language=self.language, rows=rows, failed=failed, given=given,
                                        key_of=lambda command: self.given.keys[tuple(command)])]
        return [one for one in found if one is not None]


class Code:
    def __init__(self):
        self.found, self.seen, self.faults, self.others, self.directives, self.unread = {}, set(), [], [], [], 0
        self.files, self.targets, self.reached = {}, {}, {}

    def said(self):
        if self.others or self.directives:
            print('%d files are for another target, and %d have only directives: %s'
                  % (len(self.others), len(self.directives), NAMED))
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
                yield name, Target(*ready(asked), here.language, here.given.every), None
            except SystemExit as stop:
                yield name, None, str(stop)


def proven_for(others, path, here, reached):
    reasons = [why for _, _, why in others if why]
    for name, there, _ in others:
        if there is None:
            continue
        if path.endswith(HEADERS):
            rows, _ = there.header_rows([path], reached)
        elif path not in there.compiled:
            continue
        elif path not in here.compiled:
            return name, reasons
        else:
            rows = [(one, kind, mine, [path]) for one, kind, mine, sources in there.rows if path in sources]
        failed = {source: None for *_, sources in rows for source in sources}
        if any(path in files for files, _ in there.trees(lambda *_: None, rows, failed, 'shown')):
            return name, reasons
    return None, reasons


def sorted_out(args, here, paths, code, failed, reached):
    others = []
    for path in sorted(paths - (code.seen - set(failed))):
        text = (here.root / path).read_text(encoding='utf-8')
        if path not in failed and not Source(path, text).code.strip():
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


def code_of(args, config, values, uses, mark=None):
    code, root = Code(), Path(values['root'])
    every = taken(root, (CODE, TEST), ('c', 'cxx'))
    reached = code.reached = includers(root, every, HEADERS)
    code_files = set(taken(root, (CODE,), ('c', 'cxx')))
    for language, use in uses.items():
        here = code.targets[language] = Target(config, values, language, every)
        rows, headers = here.header_rows(sorted(path for path in code_files if path.endswith(HEADERS)), reached)
        jobs = here.given.jobs(language, here.asked)
        failed = dict.fromkeys([*headers, *(source for source, _ in jobs)])
        trees = here.trees(use, here.rows + rows, failed, mark, jobs)
        code.found[language] = [one for _, one in trees]
        code.seen |= {path for files, _ in trees for path in files}
        paths = {path for path in code_files if not path.endswith(HEADERS) and language_named(path) == language}
        code.faults += here.given.unusable(failed, headers)
        code.faults += [one for one in [*here.given.faults, *here.given.old(headers.values())]
                        if one not in code.faults]
        code.files[language] = paths | set(headers.values())
        sorted_out(args, here, code.files[language], code,
                   {headers[source]: said for source, said in failed.items() if said and source in headers}, reached)
    return code

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""syntax_tree_steps gives the command of each source whose syntax tree a tool
reads, and gives the trees to the tool.

tree_command    The compile command of the source, with the tree in place of
                the object. So a check reads what is compiled.
TESTED          The kinds whose trees the tests read.
plans_of        A plan reads the folders of the sources, so a check makes the
                plans of a target 1 time.
copied_inputs   A copy of the made inputs, so a later build cannot change them
                while a tree is read. A copy with the same bytes stays, since a
                new one would look like a change of a file that a tree has.
dump_jobs       1 job for each source and each set of flags. 2 artifacts that
                compile a source alike share the job.
                With rows, only their sources.
each            Gives each tree to use, with the source and its flags. With
                names, a source that can name none of them gives an empty one.
"""
import hashlib
from pathlib import Path

from building.made_inputs import input_files, inputs_made
from building.project_parts import artifacts, is_kind
from building.step_inputs import planned, searched
from core.languages import language_named
from core.own_writes import copied_file
from core.report import die
from core.variables import expanded
from syntax.c.syntax_tree import dumps

TESTED = ('program', 'library', 'archive')
EVERY = 'every kind'
OBJECT = (['-c'], ['-MD', '-MF', '{deps}'], ['-o', '{object}'], ['{source}'])
TREE = ['-U_FORTIFY_SOURCE', '-D_FORTIFY_SOURCE=0', '-Wno-deprecated-declarations', '-fsyntax-only', '-Xclang',
        '-fdump-record-layouts-complete', '-Xclang', '-ast-dump=json', '-o', '{work}.dump', '{source}']


def tree_command(run):
    kept = list(run)
    for words in OBJECT:
        at = next((n for n in range(len(kept)) if kept[n:n + len(words)] == words), None)
        if at is None:
            die('a step each has no %s, so it gives no syntax tree: %s' % (' '.join(words), ' '.join(run)))
        del kept[at:at + len(words)]
    return kept + TREE


def plans_of(config, values):
    return [(artifact, *planned(config, values, artifact)) for artifact in artifacts(config)]


def dumped_rows(plans, tests, language='c'):
    rows = []
    for artifact, kind, mine in plans:
        if 'each' not in kind:
            continue
        tops = ('src/', 'tests/') if tests and (tests == EVERY or any(is_kind(artifact, one) for one in TESTED)) \
            else ('src/',)
        rows.append((artifact, kind, mine, [source for source in mine['sources']
                                            if source.startswith(tops) and language_named(source) == language]))
    return rows


def copied_inputs(values, files, kind_name):
    folders = []
    for file in files:
        folder = Path(values['out']) / 'obj' / 'inputs' / hashlib.sha256(file.as_posix().encode()).hexdigest()[:16]
        folder.mkdir(parents=True, exist_ok=True)
        copy = folder / file.name
        if file.is_file() and not (copy.is_file() and copy.read_bytes() == file.read_bytes()):
            copied_file(file, copy)
        folders.append(folder.as_posix())
    return searched(dict.fromkeys(folders), kind_name)


def dump_jobs(config, values, tests=False, shipped=None, language='c', rows=None):
    jobs, parts, narrow = {}, {}, config.get('dumped', config)
    rows = dumped_rows(plans_of(narrow, values), tests, language) if rows is None else rows
    inputs_made(narrow, values, [(artifact, mine) for artifact, _, mine, sources in rows
                                 if sources and artifact.get('inputs')])
    for artifact, kind, mine, sources in rows:
        Path(mine['work']).parent.mkdir(parents=True, exist_ok=True)
        if sources:
            mine['inputs'] = copied_inputs(values, input_files(artifact, mine), artifact['kind'])
        for source in sources:
            command = expanded(tree_command(kind['each']['run']), dict(mine, source=source))
            at = command.index('-o')
            key = source, tuple(command[:at] + command[at + 2:])
            parts[source] = parts.get(source, set())
            if key not in jobs:
                jobs[key] = command, parts[source]
            if shipped is not None and not artifact.get('test'):
                shipped.add(key)
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    for artifact, _, mine, _ in dumped_rows(plans_of(config, values), tests, language) if 'dumped' in config else []:
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    return jobs


def each(config, values, use, tests=False, ships=None, picked=None, mark=None, names=None, language='c'):
    root, shipped = Path(values['root']), set()
    jobs = [job for job in dump_jobs(config, values, tests, shipped, language).items()
            if picked is None or picked(job[0][0], job[1][0])]
    if ships is not None:
        ships += [job in shipped for job, _ in jobs]
    keys, trees = dumps(root, [(source, command) for (source, _), (command, _) in jobs], values['jobs'],
                        Path(values['build']) / 'trees', use, mark, names)
    return [(trees[key], sorted(parts)) for key, (_, (_, parts)) in zip(keys, jobs)]

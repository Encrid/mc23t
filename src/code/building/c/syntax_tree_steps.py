# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""syntax_tree_steps gives the command of each source whose syntax tree a tool
reads, and gives the trees to the tool.

tree_command    The compile command of the source, with the tree in place of
                the object. So a check reads what is compiled.
TESTED          The kinds whose trees the tests read.
makers_needed   The artifacts that make a header or a source of these trees.
inputs_made     Builds only those, since a tree needs its headers.
copied_inputs   A copy of the made inputs, so a later build cannot change them
                while a tree is read.
dump_jobs       1 job for each source and each set of flags. 2 artifacts that
                compile a source alike share the job.
                With rows, only their sources.
each            Gives each tree to use, with the source and its flags. With
                names, a source that can name none of them gives an empty one.
"""
import hashlib
import shutil
import sys
from pathlib import Path

from building.build_graph import graphed
from building.project_parts import artifacts, is_kind
from building.step_inputs import output_of, planned, read, searched
from core.languages import language_named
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


def dumped_rows(config, values, tests, language='c'):
    rows = []
    for artifact in artifacts(config):
        kind, mine = planned(config, values, artifact)
        if 'each' not in kind:
            continue
        tops = ('src/', 'tests/') if tests and (tests == EVERY or any(is_kind(artifact, one) for one in TESTED)) \
            else ('src/',)
        rows.append((artifact, kind, mine, [source for source in mine['sources']
                                            if source.startswith(tops) and language_named(source) == language]))
    return rows


def input_files(config, values, artifact):
    return [Path(file).resolve() for file in read(artifact, planned(config, values, artifact)[1])]


def makers_needed(config, values, needing):
    rows = artifacts(config)
    outputs = {output_of(config, values, artifact)[1].resolve(): index for index, artifact in enumerate(rows)}
    edges = [[outputs[file] for file in input_files(config, values, artifact) if file in outputs] for artifact in rows]
    for artifact in needing:
        for file in input_files(config, values, artifact):
            if file not in outputs:
                die('the dumps of %s need %s, and no step of the build makes it'
                    % (name_of(config, values, artifact), file.as_posix()))
    chosen = set()
    for start in {index for artifact in needing for index in edges[rows.index(artifact)]}:
        path, stack = [], [(start, False)]
        while stack:
            index, done = stack.pop()
            if done:
                path.remove(index)
                chosen.add(index)
            elif index in path:
                die('the made inputs of the dumps form a cycle: %s' % ', '.join(
                    name_of(config, values, rows[at]) for at in path[path.index(index):] + [index]))
            elif index not in chosen:
                path.append(index)
                stack += [(index, True)] + [(after, False) for after in edges[index]]
    return [rows[index] for index in sorted(chosen)]


def name_of(config, values, artifact):
    return output_of(config, values, artifact)[0]['name']


def inputs_made(config, values, needing):
    makers = makers_needed(config, values, needing)
    try:
        graphed(config, values, makers)
    except SystemExit:
        print('the build of a made input of the dumps stopped: %s'
              % ', '.join(name_of(config, values, artifact) for artifact in makers), file=sys.stderr)
        raise


def copied_inputs(values, files, kind_name):
    folders = []
    for file in files:
        folder = Path(values['out']) / 'obj' / 'inputs' / hashlib.sha256(file.as_posix().encode()).hexdigest()[:16]
        folder.mkdir(parents=True, exist_ok=True)
        if file.is_file():
            shutil.copyfile(file, folder / file.name)
        folders.append(folder.as_posix())
    return searched(dict.fromkeys(folders), kind_name)


def dump_jobs(config, values, tests=False, shipped=None, language='c', rows=None):
    jobs, parts, narrow = {}, {}, config.get('dumped', config)
    rows = dumped_rows(narrow, values, tests, language) if rows is None else rows
    inputs_made(narrow, values, [artifact for artifact, _, _, sources in rows if sources and artifact.get('inputs')])
    for artifact, kind, mine, sources in rows:
        Path(mine['work']).parent.mkdir(parents=True, exist_ok=True)
        if sources:
            mine['inputs'] = copied_inputs(values, input_files(narrow, values, artifact), artifact['kind'])
        for source in sources:
            command = expanded(tree_command(kind['each']['run']), dict(mine, source=source))
            at = command.index('-o')
            key = source, tuple(command[:at] + command[at + 2:])
            jobs.setdefault(key, (command, parts.setdefault(source, set())))
            if shipped is not None and not artifact.get('test'):
                shipped.add(key)
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    for artifact, _, mine, _ in dumped_rows(config, values, tests, language) if 'dumped' in config else []:
        for source in mine['sources']:
            if source in parts and 'part' in artifact:
                parts[source].add(artifact['part'])
    return jobs


def each(config, values, use, tests=False, ships=None, picked=None, mark=None, names=None, language='c', rows=None,
         failed=None, given=(), key_of=None):
    root, shipped = Path(values['root']), set()
    jobs = [job for job in dump_jobs(config, values, tests, shipped, language, rows).items()
            if picked is None or picked(job[0][0], job[1][0])]
    jobs += [((source, tuple(command)), (command, set())) for source, command in given]
    if ships is not None:
        ships += [job in shipped for job, _ in jobs]
    keys, trees = dumps(root, [(source, command) for (source, _), (command, _) in jobs], values['jobs'],
                        Path(values['build']) / 'trees', use, mark, names, failed, key_of)
    return [(trees[key], sorted(parts)) for key, (_, (_, parts)) in zip(keys, jobs)]

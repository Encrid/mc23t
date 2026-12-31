# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tree_facts takes from each syntax tree all that the checks need, at 1 time,
and keeps only that.

A tree takes more time to read than to compile, and Python reads 1 at a time in
a process. So each tree is read 1 time for all checks, and each processor has a
process of its own.

FACTS         What the checks take from a tree, for each language.
MARK          The code that makes the facts is in the name of their file.
files_shown   The files that have a declaration in the tree.
without_made  A file that the build made can be in a folder of ours. No person
              wrote it, so no rule reads what it holds.
Job           every has the files of the project for the source of a build of
              others, and only such a source needs it. A tree of a source shows
              most headers, so such a header only compiles alone, with no tree.
Maker         Makes the facts of 1 job. text has 1 line for the files, and 1
              for each fact. floor is the memory that stays free: a new tree
              waits for it, as a case of the tests does. A process starts
              after the run, so it reads the code of the tools again. If a
              person changed that code between, it stops: its facts would be
              lost, or would count as those of the other code.
kept          The facts wait for the look at their files. A fault of the
              compiler does not, since a file that changed can be its cause.
Readers       The processes that read the trees. Each one loads the code of the
              tools first, which takes longer than a small tree. So 1 run
              starts them 1 time, for all its languages and targets.
facts_of      Each check asks for 1 of the facts. The first check that runs
              makes all of them, and the others wait for it. A source in failed
              can fail: its reason goes there, and it has no facts.
"""
import concurrent.futures
import contextlib
import dataclasses
import hashlib
import json
import multiprocessing
import os
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

from core import locks, time_limits
from core.file_states import Held, Looks
from core.files import read_whole
from core.folders import SOURCE
from core.memory import Room
from core.report import die
from core.settings import tools_table
from syntax.c import code_model as of_c
from syntax.c.bit_operators import signed_bits_in
from syntax.c.called_names import calls_in
from syntax.c.dropped_calls import dropped_in
from syntax.c.front_commands import Names
from syntax.c.syntax_tree import (DECLARED, HOLDERS, SLIM, UNSCANNED, Told, run_alone, dumped, dumping, project_path,
                                  pruned, read_tree)
from syntax.c.tree_rules import broken_in
from syntax.cxx import code_model as of_cxx
from syntax.cxx.constructs import found_in

FACTS = {'c': {'calls': calls_in, 'dropped': dropped_in, 'bits': signed_bits_in, 'data': of_c.model_of,
               'rules': broken_in},
         'cxx': {'calls': found_in, 'dropped': dropped_in, 'bits': signed_bits_in, 'data': of_cxx.model_of,
                 'rules': broken_in}}
MARK = hashlib.sha256(json.dumps(tools_table()['style']['cxx']['constructs']).encode() + b''.join(
    path.read_bytes() for part in FACTS for path in sorted(
        (SOURCE / 'syntax' / part).glob('*.py'), key=Path.as_posix))).hexdigest()[:16]
CHANGED = 'the code of the tools changed while this run made its trees: run it again'


@dataclasses.dataclass
class Job:
    source: str
    command: list
    key: str
    held: Held
    every: frozenset = None
    alone: bool = False


def files_shown(root, nodes):
    found, waiting = set(), [*nodes]
    while waiting:
        node = waiting.pop()
        if isinstance(node, dict) and 'kind' in node:
            loc = node.get('loc', {})
            found.add(project_path(loc.get('expansionLoc', loc), root))
            waiting += node.get('inner', []) if node['kind'] in HOLDERS else []
    return found - {None}


def without_made(root, nodes, every):
    whole = []
    waiting = [(node, whole) for node in reversed(nodes)]
    while waiting:
        node, kept = waiting.pop()
        path = project_path(node.get('loc', {}).get('expansionLoc', node.get('loc', {})), root) \
            if isinstance(node, dict) else None
        if isinstance(node, dict) and node.get('kind') in HOLDERS:
            kept.append(dict(node, inner=[]))
            waiting += [(one, kept[-1]['inner']) for one in reversed(node.get('inner', []))]
        elif path is None or path in every:
            kept.append(node)
        elif node['kind'] in DECLARED:
            kept.append({key: node[key] for key in SLIM if key in node})
    return whole


def path_of(folder, job, language):
    return folder / ('%s.%s-%s%s.facts' % (job.key, language, MARK, '-alone' * job.alone))


@dataclasses.dataclass
class Maker:
    root: Path
    folder: Path
    language: str
    width: int
    floor: int
    mark: str = MARK

    def text(self, job, tree):
        if job.every is not None:
            tree = dict(tree, inner=without_made(self.root, tree.get('inner', []), job.every))
        facts = [use(self.root, job.source, tree) for use in FACTS[self.language].values()]
        return '\n'.join(map(json.dumps, [sorted(files_shown(self.root, tree.get('inner', []))), *facts]))

    def make_fact(self, job):
        if self.mark != MARK:
            die(CHANGED)
        names = Names(self.folder / (job.key + '.names')) if job.held.record else None
        try:
            with locks.one_of('dumps', self.width, 'the trees'):
                text = '' if job.alone else self.text(job, read_tree(
                    self.folder / (job.key + '.json'), job.key) or dumped(job.command, self.root, self.folder, names))
                if job.alone:
                    run_alone(job.command, self.root, self.folder, names)
        except SystemExit as stop:
            return None, str(stop), []
        return text, None, names.names_read() if names else []

    def kept(self, job, looks, text, why, names):
        job.held.need_named(names)
        alone = why or job.key.startswith(UNSCANNED)
        looks.keep_sure(job.held, None if alone else path_of(self.folder, job, self.language), text, not why)
        return job, text if alone else None, why


class Readers:
    def __init__(self):
        self.pool = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.pool:
            self.pool.shutdown()

    def pool_of(self, width):
        if not self.pool:
            self.pool = concurrent.futures.ProcessPoolExecutor(width, multiprocessing.get_context('spawn'))
        return self.pool


def made_now(maker, jobs, told, pool):
    if not jobs:
        return
    room = Room(maker.floor)
    with Looks() as looks, concurrent.futures.ThreadPoolExecutor(min(maker.width, len(jobs))) as waiting:
        def made(job):
            with room:
                found = pool.submit(maker.make_fact, dataclasses.replace(job, held=Held(record=job.held.record)))
                text, why, names = found.result()
            return maker.kept(job, looks, text, why, names)
        with time_limits.starting('a tree'):
            found = waiting.map(made, jobs)
        try:
            for one in found:
                told.one()
                yield one
        except BrokenProcessPool:
            die('a process that reads the trees ended. Its most frequent cause is no free memory: run fewer jobs')
        finally:
            found.close()


def one_fact(text, language, name):
    files, *facts = text.split('\n')
    return json.loads(files), json.loads(facts[list(FACTS[language]).index(name)])


def facts_of(maker, jobs, front, name, failed, readers):
    first = {job.key: job for job in reversed(jobs)}
    paths = {key: path_of(maker.folder, job, maker.language) for key, job in first.items()}
    texts, told = {}, Told(len(first))
    left = [job for key, job in first.items() if not paths[key].is_file()]
    if left:
        with dumping(len(jobs), told, len(first) - len(left), maker.width), locks.lone_use(
                'facts', 'the trees', maker.folder / 'locks'):
            left = [dataclasses.replace(job, command=front.of(job.command)) for job in left
                    if not paths[job.key].is_file()]
            with contextlib.closing(made_now(maker, left, told, readers.pool_of(maker.width))) as found:
                for job, text, why in found:
                    if why and job.source not in failed:
                        die(why)
                    texts[job.key] = text
                    failed.update({job.source: why} if why else {})
    for key, path in paths.items():
        if path.is_file():
            texts[key] = read_whole(path).decode()
            os.utime(path)
    pruned(maker.folder, {path.stem for path in paths.values()})
    found = {key: text and one_fact(text, maker.language, name) for key, text in texts.items()}
    return [found[job.key] for job in jobs]

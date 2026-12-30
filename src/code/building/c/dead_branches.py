# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dead_branches finds the code behind #if that no command of any target takes.

A tree shows only the branches that its command takes. So code in another one
is read by nobody, although its file is read.

Job           1 command of the preprocessor, and our files that it starts from.
commands_of   The commands of the tests count too, since a test can include a
              source and set its macro. Those of the code itself come first.
kept_lines    The lines that a command takes stay beside its tree, with the
              same key.
take_away     Asks more and more commands at a time, and only for a file with
              a branch that is still open. Most files need 1 command.
dead_in       First this target, then each other one. A command for the other
              target proves the branch, as a tree proves a header.
"""
import concurrent.futures
import dataclasses
import hashlib
import subprocess
from pathlib import Path

from building.c.code_trees import other_targets
from building.c.given_commands import tracked_files
from building.c.given_trees import TREE as GIVEN
from building.c.syntax_tree_steps import EVERY, TREE, dump_jobs, dumped_rows
from core.file_classes import CODE, taken
from core.languages import HEADERS
from core.tool_commands import compiler_env
from syntax.c import branches
from syntax.c.syntax_tree import UNSCANNED, launched, read_tree, stored_at, tree_key

ASKED = ['-E', '-fdirectives-only', '-dI']
READS = ((CODE,), ('c', 'cxx'))
OWN = hashlib.sha256(Path(__file__).read_bytes() + branches.OWN).hexdigest()[:16]


@dataclasses.dataclass(eq=False)
class Job:
    source: str
    command: list
    files: set
    key: object


def given_jobs(target, alone):
    files = {command.source: command.files for *_, command in target.given.rows}
    for source, command in target.given.jobs(target.language, target.asked):
        words = [word for word in command if word not in GIVEN]
        at = words.index('-o')
        yield Job(source, [*words[:at], *ASKED, *words[at + 2:]], files.get(source) or {alone.get(source)},
                  lambda _, command=command: target.given.keys[tuple(command)])


def commands_of(target, reached):
    headers = sorted(path for path in taken(target.root, *READS) if path.endswith(HEADERS))
    rows, alone = target.header_rows(headers, reached)
    every = dumped_rows(target.config, target.values, EVERY, target.language)
    jobs = dump_jobs(target.config, target.values, EVERY, None, target.language, every + rows)
    found = [Job(source, [*command[:-len(TREE)], *ASKED, source], {alone.get(source, source)},
                 lambda memo, command=command: tree_key(target.root, command, memo))
             for (source, _), (command, _) in jobs.items()] + list(given_jobs(target, alone))
    return sorted(found, key=lambda job: not any(path.startswith(('src/', 'include/')) for path in job.files))


def kept_lines(target, job, wanted, memo):
    key = job.key(memo)
    path = Path(target.values['build']) / 'trees' / ('%s.%s.json' % (key, OWN))
    stored = read_tree(path, key)
    if stored is not None:
        return stored
    work = Path(target.values['out']) / 'obj' / 'branches' / hashlib.sha256(repr(job.command).encode()).hexdigest()
    work.parent.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(launched(job.command, work.as_posix()), cwd=target.root, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=compiler_env()) as ran:
        found = branches.taken_lines(target.root, ran.stdout, wanted)
    Path(work.as_posix() + '.words').unlink(missing_ok=True)
    stored = {path: sorted(lines) for path, lines in found.items()}
    if not key.startswith(UNSCANNED) and not ran.returncode:
        stored_at(path, stored)
    return stored


def take_away(target, still, reached, wanted, memo):
    jobs, ran, count = commands_of(target, reached), set(), 1
    users = {path: [job for job in jobs if job.files & {path, *reached.get(path, ())}] for path in still}
    while True:
        batch = {}
        for path in still:
            batch.update(dict.fromkeys([job for job in users[path] if job not in ran][:count]))
        if not batch:
            return
        ran.update(batch)
        with concurrent.futures.ThreadPoolExecutor(target.values['jobs']) as pool:
            for found in pool.map(lambda job: kept_lines(target, job, wanted, memo), batch):
                for path in [path for path in still if path in found]:
                    still[path] = [one for one in still[path] if not set(one.lines) & set(found[path])]
        for path in [path for path, left in still.items() if not left]:
            del still[path]
        count *= 4


def branch_said(one, what, rule=''):
    return '%s:%d: %sthe code in the lines %d to %d %s: %s' % (
        one.path, one.at, rule, one.lines[0], one.lines[-1], what, one.condition)


def dead_in(args, code):
    root, others, memo = next(iter(code.targets.values())).root, [], {}
    every = {path: branches.branches_in(path, (root / path).read_text(encoding='utf-8'))
             for path in taken(root, *READS) if path in code.seen or path in code.directives}
    wanted = tracked_files(root, taken(root, *READS))
    still = {path: found for path, found in every.items() if found}
    for here in code.targets.values():
        take_away(here, still, code.reached, wanted, memo)
    for here in code.targets.values():
        for name, there, _ in other_targets(args, here) if still else ():
            before = [one for found in still.values() for one in found]
            if there and still:
                take_away(there, still, code.reached, wanted, memo)
            left = {id(one) for found in still.values() for one in found}
            others += [branch_said(one, 'is for %s, and the run for that target reads it' % name)
                       for one in before if id(one) not in left]
    return others, [branch_said(one, 'is taken by no command of any target', 'X2 ')
                    for path in sorted(still) for one in still[path]]

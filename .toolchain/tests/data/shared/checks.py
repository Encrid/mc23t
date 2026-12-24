# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import os
import sys
from pathlib import Path
from unittest import mock

import digests
import guard
import rules

# The frame of a rule on 1 tool of check: each generated project states its files, the whole report of the tool and the
# kinds that it reached. It can also state more arguments, where {root} is its folder, and an environment.
# A mode of the standard input names a cut of the tool. main runs each mode 1 time.


def reported(faults, count, items='files'):
    # The end that report of shared.py gives.
    if faults:
        return 'stops', '1', [*faults, 'faults: %d' % len(faults)]
    return 'gives', 'None', ['no fault in %d %s' % (count, items)]


def judged(tool, name, root, want, more=(), env=None):
    sys.modules['shared'].repository = lambda root: False
    # A tool can write bytes too, so the output has a buffer.
    out = io.TextIOWrapper(io.BytesIO(), encoding='utf-8', newline='')
    sys.argv = [name + '.py', '--root', str(root), *(one.replace('{root}', str(root)) for one in more)]
    # The settings of the user change what git gives, for example the length of a hash.
    env = {'GIT_CONFIG_GLOBAL': '{root}/none', 'GIT_CONFIG_NOSYSTEM': '1', **(env or {})}
    env = {key: value.replace('{root}', str(root)) for key, value in env.items()}
    with contextlib.redirect_stdout(out), mock.patch.dict(os.environ, env):
        verdict, said = rules.stopped(tool.main)
    out.flush()
    text = out.buffer.getvalue().decode('utf-8').replace(Path(root).as_posix(), '{root}')
    if verdict != 'crashes':
        digests.gave(text)
    got = (verdict, str(said), text.splitlines())
    if got == want:
        return []
    more = [line for line in got[2] if line not in want[2]], [line for line in want[2] if line not in got[2]]
    return ['%s %s in %s: more %r, less %r' % (*got[:2], root.name, *more)]


def run_mode(name, tool, faults, made, work, cut, unproved):
    # A cut needs 1 project that fails, so its run ends there. Else each project ran, and unproved tells what none proves.
    reach, failed = {}, 0
    for seed, projects in made:
        digests.at(seed)
        found = list(faults)
        for root, one in projects:
            if cut and (found or failed):
                break
            found += judged(tool, name, root, one[1], *one[3:])
        for line in found[:3]:
            print(('seed %d: %s' % (seed, line)).encode('ascii', 'backslashreplace').decode())
        failed += bool(found)
        for _, one in projects:
            rules.counted(reach, one[2])
    lost = [] if failed else unproved()
    for line in lost[:3]:
        print('unproved: ' + line)
    failed += bool(lost)
    print(digests.by_seed([seed for seed, _ in made], [(seed, one) for seed, projects in made for _, one in projects],
                          work))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the rule of %s.py: %d seeds, %d fail' % (name, len(made), failed))


def main(name, project, cuts, count=24, checked=True, unproved=None, prepared=None):
    # The arguments of the program: the root, the file of the seeds and the folder of the case. A tool that no check runs
    # gives checked=False. unproved gets the text of each tool after the run, and gives the places that no project proves.
    # prepared gets the loaded tool, and puts the stand-ins of the rule into it.
    guard.guarded(sys.argv[3])
    root, work = Path(sys.argv[1]), Path(sys.argv[3]).resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made, rules.CUTS = rules.Tools(root / '.toolchain' / 'tools'), {}, [], cuts
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw, projects = rules.drawn(seed), []
        for number in range(count):
            one = project(draw, number)
            projects.append((rules.written(work / ('%d-%d' % (seed, number)), one[0]), one))
        made.append((seed, projects))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            if mode != 'kept' and mode not in cuts:
                print('no cut has the name %s' % mode)
            tool, check = __import__(name), __import__('check')
            if prepared:
                prepared(tool)
            with contextlib.redirect_stdout(out):
                times = check.TOOLS.count(name) if checked else 1
                faults = ['check runs %s.py %d times' % (name, times)] * (times != 1)
                run_mode(name, tool, faults, made, work, mode != 'kept',
                         lambda: unproved(finder.text) if unproved else [])
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)

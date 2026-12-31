# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""variables gives the variables of a build, and puts them in the texts of the
settings.

A later source wins: the tools, the target, the project, the debug build, then
the command line. A project cannot take a name of the first 2, because a
path of the tools must mean the same in each project.

given_variable
            Gives a source, or a tool of a project or a language, its variable.
            A name that has a different value stops the command.
located     A path below the root of the project.
expanded    A list that is a full item gives each of its items. Inside a text,
            a list needs a separator: {name:separator}.
this_target None: no target of the project runs on this machine.
target_of   The target of a command: the named one, or the one of this machine.
dist        The deliverable of 1 target.
out         The scratch of 1 target: each artifact, and what the tests make.
jobs_of     At most 1 job for each processor, and for each job_memory of free
            memory. The default is 1.5 GiB.
"""
import os
import platform
import re
import sys
from pathlib import Path

from core.folders import SOURCE
from core.machine import SYSTEM
from core.own_writes import folder_made
from core.report import die

NAME = re.compile(r'\{([a-z_][a-z0-9_]*)(?::([^{}]*))?\}')


def given_variable(values, name, value, what):
    if values.setdefault(name, value) != value:
        die('%s has the name %s, and a variable of the tools or another source has it already' % (what, name))


def located(text, values):
    return Path(values['root']) / expand(text, values)


def expand(text, values):
    def one(m):
        if m.group(1) not in values:
            die('no variable {%s} for %s' % (m.group(1), text))
        value = values[m.group(1)]
        if not isinstance(value, list):
            return expand(str(value), values)
        if m.group(2) is None:
            die('{%s} is a list inside a text: write {%s:<separator>}' % (m.group(1), m.group(1)))
        return m.group(2).join(expanded(value, values))
    return NAME.sub(one, text)


def expanded(items, values):
    out = []
    for item in items:
        whole = NAME.fullmatch(item)
        if whole and whole.group(2) is None and isinstance(values.get(whole.group(1)), list):
            out += expanded(values[whole.group(1)], values)
        else:
            out.append(expand(item, values))
    return out


def this_target(targets):
    machine = [platform.system(), platform.machine()]
    return next((name for name, row in targets.items() if row['runs_on'] == machine), None)


def target_of(config, args):
    target = args.target or this_target(config['targets'])
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target or 'runs on %s %s: name one with --target' % (
            platform.system(), platform.machine()), ' '.join(config['targets'])))
    return target


def variables(config, args, target, zig):
    build = (args.out or args.root / config['build']['folder']).resolve()
    folder_made(build)
    sub = target + ('-debug' if args.debug else '') + ('-sanitize' if getattr(args, 'sanitize', False) else '')
    values = {'root': args.root.as_posix(), 'build': build.as_posix(), 'home': this_target(config['targets']) or '',
              'dist': (build / sub).as_posix(), 'out': (build / sub / 'scratch').as_posix(), 'target': target,
              'python': Path(sys.executable).as_posix(), 'zig': zig, 'toolchain': SOURCE.as_posix()}
    values.update(config['targets'][target])
    own = config.get('variables', {})
    if set(own) & set(values):
        die('[variables] names a built-in variable or a key of a target: ' + ' '.join(sorted(set(own) & set(values))))
    values.update(own)
    if args.debug:
        values.update(config.get('debug', {}))
    for setting in args.set:
        name, _, value = setting.partition('=')
        if name not in own:
            die('--set %s: [variables] has no %s' % (setting, name))
        values[name] = value
    jobs = str(values['jobs'])
    if not jobs.isdigit() or int(jobs) < 1:
        die('[variables] jobs is %s, and it must be a whole number above 0' % jobs)
    values['jobs'] = jobs_of(config, int(jobs))
    return values


def jobs_of(config, most):
    each = config.get('build', {}).get('job_memory', 3 << 29)
    if not (isinstance(each, int) and not isinstance(each, bool) and each > 0):
        die('[build] job_memory is a count of bytes above 0')
    free = SYSTEM.free_memory()
    return max(1, min(most, os.cpu_count() or 1, most if free is None else free // each))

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
strings     Each text of a table, at any depth.
filled_text A row is a text, the place where the reading goes on, and the
            variables above it. A text with no variables above it is done.
under       A variable that holds itself has no text.
need_stated A wrong name on the command line. A setting with no sign has no
            value, and not an empty one.
this_target None: no target of the project runs on this machine.
target_of   The target of a command: the named one, or the one of this machine.
outputs_of  The folder of all outputs.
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
    return filled_text(text, values, ()) if '{' in text else text


def expanded(items, values):
    return [filled_text(item, values, above) if '{' in item else item for item, above in flat_items(items, values, ())]


def strings(whole):
    left, found = [whole], []
    while left:
        item = left.pop()
        found += [item] if isinstance(item, str) else []
        left += reversed(item.values() if isinstance(item, dict) else item if isinstance(item, list) else ())
    return found


def under(name, above):
    if name in above:
        die('the variable {%s} holds itself: %s' % (name, ' '.join('{%s}' % one for one in (*above, name))))
    return (*above, name)


def flat_items(items, values, above):
    left, out = [(item, above) for item in reversed(items)], []
    while left:
        item, above = left.pop()
        name, between = getattr(NAME.fullmatch(item), 'groups', lambda: (None, None))()
        if between is None and isinstance(values.get(name), list):
            left += [(one, under(name, above)) for one in reversed(values[name])]
        else:
            out.append((item, above))
    return out


def filled_text(whole, values, above):
    left, out = [(whole, 0, above)], []
    while left:
        text, at, above = left.pop()
        found = NAME.search(text, at) if above is not None else None
        out.append(text[at:found.start() if found else len(text)])
        if found:
            left += [(text, found.end(), above), *reversed(parts_for(found, text, values, above))]
    return ''.join(out)


def parts_for(found, text, values, above):
    name, between = found.groups()
    if name not in values:
        die('no variable {%s} for %s' % (name, text))
    if not isinstance(values[name], list):
        return [(str(values[name]), 0, under(name, above))]
    if between is None:
        die('{%s} is a list inside a text: write {%s:<separator>}' % (name, name))
    rows = [(item, 0, over) for item, over in flat_items(values[name], values, under(name, above))]
    return [part for row in rows for part in ((between, 0, None), row)][1:]


def this_target(targets):
    machine = [platform.system(), platform.machine()]
    return next((name for name, row in targets.items() if row['runs_on'] == machine), None)


def need_stated(config, args):
    if args.target and args.target not in config['targets']:
        die('no target %s; the targets: %s' % (args.target, ' '.join(config['targets'])))
    for setting in args.set:
        name, sign, _ = setting.partition('=')
        if not sign or name not in config.get('variables', {}):
            die('--set %s: %s' % (setting, '[variables] has no ' + name if sign else 'write <name>=<value>'))


def target_of(config, args):
    return args.target or this_target(config['targets']) or die(
        'no target runs on %s %s: name one with --target; the targets: %s' % (
            platform.system(), platform.machine(), ' '.join(config['targets'])))


def outputs_of(config, args):
    return (args.out or args.root / config['build']['folder']).resolve()


def variables(config, args, target, zig):
    build = outputs_of(config, args)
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

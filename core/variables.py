# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from core.folders import HERE
from core.memory import free_memory
from core.report import die

NAME = re.compile(r'\{([a-z_][a-z0-9_]*)(?::([^{}]*))?\}')
UNSET = {}


def located(text, values):
    return Path(values['root']) / expand(text, values)


def expand(text, values):
    def one(m):
        if m.group(1) not in values:
            die('no variable {%s} for %s' % (m.group(1), text))
        value = values[m.group(1)]
        if value is None:
            die(UNSET[m.group(1)])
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


def macos_sdk():
    if platform.system() != 'Darwin':
        return None, 'this host is not a Mac'
    try:
        done = subprocess.run(['xcrun', '--show-sdk-path'], capture_output=True, text=True)
    except OSError:
        return None, 'xcrun did not start'
    path = done.stdout.strip()
    return (path, '') if done.returncode == 0 and path else (None, 'xcrun gave no path')


def variables(config, args, target, zig):
    build = (args.out or args.root / config['build']['folder']).resolve()
    sub = target + ('-debug' if args.debug else '') + ('-sanitize' if getattr(args, 'sanitize', False) else '')
    values = {'root': args.root.as_posix(), 'build': build.as_posix(), 'home': this_target(config['targets']) or '',
              'dist': (build / sub).as_posix(), 'out': (build / sub / 'scratch').as_posix(), 'target': target,
              'python': Path(sys.executable).as_posix(), 'zig': zig, 'toolchain': HERE.as_posix()}
    sdk, why = macos_sdk()
    values['macos_sdk'] = sdk
    UNSET['macos_sdk'] = '{macos_sdk} needs a macOS host with xcrun: ' + why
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
    free = free_memory()
    return max(1, min(most, os.cpu_count() or 1, most if free is None else free // each))

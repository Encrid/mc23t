# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""clang_tidy runs clang-tidy of the pinned LLVM on each source of C and C++, 1
time for each target.

cppcheck is not used, since it has no binary to pin for Linux and does
not read C23.

name_unread
           A source that no command of ours compiles has no flags here, so it
           is not read. The run names each one with the reason. It stays green,
           since the build that compiles it has warnings of its own.
DEMAND     check does not run it.
CHECKS     3 checks are off. One reports each 2 parameters of 1 type. The other
           asks for the functions of Annex K, which no target has. The third
           reports a small type with no sign at each bit operator, and
           signed_bits does its work.
"""
import concurrent.futures
import re
import subprocess
from pathlib import Path

from building.build_setup import ready
from building.c.syntax_tree_steps import dump_jobs
from building.c.zig_headers import system_of
from building.project_parts import artifacts
from building.step_inputs import planned
from core.arguments import arguments
from core.file_classes import CODE, taken
from core.languages import HEADERS
from core.other_builds import builds_apart
from core.report import die, report
from core.settings import config_of
from fetching.pins import pinned

DEMAND = 'its archive is large, and 1 job of CI can analyze each target'
CHECKS = ('-*,clang-analyzer-*,cert-*,bugprone-*,readability-non-const-parameter,-bugprone-easily-swappable-parameters,'
          '-bugprone-signed-bitwise,-clang-analyzer-security.insecureAPI.DeprecatedOrUnsafeBufferHandling')
SAID = re.compile(r'^(?P<path>.+?):(?P<line>\d+):\d+: (?:warning|error): (?P<what>.+?) \[(?P<check>[\w.,-]+)\]$')
DROPPED = ('-fsyntax-only',)
DRIVERS = {'c': 'cc', 'cxx': 'c++'}


def flags_of(command, zig, driver):
    at = command.index(driver) + 1 if command[0] == zig else 1
    rest, kept = command[at:-1], []
    skip = 0
    for word in rest:
        if skip:
            skip -= 1
        elif word in ('-target', '-o'):
            skip = 1
        elif word == '-Xclang':
            skip = 1
        elif word.startswith('-mcpu=') or word in DROPPED:
            continue
        else:
            kept.append(word)
    return kept


def tidy_jobs(config, values, zig):
    jobs = []
    for language, driver in DRIVERS.items():
        commands = [command for command, _ in dump_jobs(config, values, language=language).values()]
        system = system_of(zig, driver, values['triple']) if commands else []
        jobs += [(command[-1], system + flags_of(command, zig, driver)) for command in commands]
    return jobs


def faults_of(tidy, root, source, flags):
    asked = [tidy, source, '--quiet', '--checks=' + CHECKS, '--header-filter=^(src|include)[/\\\\]', '--'] + flags
    said = subprocess.run(asked, cwd=root, capture_output=True, encoding='utf-8', errors='replace')
    found = []
    for line in said.stdout.splitlines():
        m = SAID.match(line.strip())
        if not m:
            continue
        path = Path(m.group('path'))
        inside = path.is_absolute() and path.resolve().is_relative_to(root)
        path = path.resolve().relative_to(root).as_posix() if inside \
            else path.as_posix().removeprefix('./')
        if path.startswith(('src/', 'include/')):
            for check in m.group('check').split(','):
                found.append((path, int(m.group('line')), check, m.group('what')))
    if said.returncode and not found:
        die('clang-tidy fails on %s:\n%s%s' % (source, said.stdout, said.stderr))
    return found


def built_apart(config, values):
    rows = [(artifact, *planned(config, values, artifact)) for artifact in artifacts(config)]
    return {path: one['name'] for one, kind, mine in rows if builds_apart(one, kind) for path in mine['sources']}


def name_unread(root, read, apart):
    for path in taken(root, (CODE,), tuple(DRIVERS)):
        if path not in read and not path.endswith(HEADERS):
            print('%s: not read: %s' % (path, 'the artifact %s has a build of its own' % apart[path] if path in apart
                                        else 'no artifact compiles it'))


def main():
    args = arguments('--part', '--debug', '--sanitize', '--out', '--set')
    config, root, width = config_of(args.root), args.root, 1
    clang = pinned(config, 'llvm')
    tidy = clang.with_name('clang-tidy' + clang.suffix).as_posix()
    jobs, apart = [], {}
    for target in config['targets']:
        args.target = target
        mine, chosen = ready(args)
        width = chosen['jobs']
        jobs += tidy_jobs(mine, chosen, chosen['zig'])
        apart.update(built_apart(mine, chosen))
    with concurrent.futures.ThreadPoolExecutor(width) as pool:
        found = sorted(set(fault for faults in pool.map(lambda job: faults_of(tidy, root, *job), jobs)
                           for fault in faults))
    read = {source for source, _ in jobs}
    name_unread(root, read, apart)
    report(['%s:%d: %s %s' % fault for fault in found], len(read))

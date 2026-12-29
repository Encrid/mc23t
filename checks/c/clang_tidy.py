# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import concurrent.futures
import fnmatch
import os
import re
import subprocess
import tempfile
from pathlib import Path

from building import fetch
from building.build_steps import prepared
from building.syntax_tree_steps import dump_jobs
from core import check_exceptions
from core.arguments import arguments
from core.report import die, report

CHECKS = ('-*,clang-analyzer-*,cert-*,bugprone-*,readability-non-const-parameter,-bugprone-easily-swappable-parameters,'
          '-clang-analyzer-security.insecureAPI.DeprecatedOrUnsafeBufferHandling')
SAID = re.compile(r'^(?P<path>.+?):(?P<line>\d+):\d+: (?:warning|error): (?P<what>.+?) \[(?P<check>[\w.,-]+)\]$')
CHECKED = re.compile(r'[a-z]+(?:-[A-Za-z0-9_.]+)+\Z')
DROPPED = ('-fsyntax-only',)


def system_of(zig, values):
    with tempfile.TemporaryDirectory() as folder:
        empty = Path(folder) / 'empty.c'
        empty.write_text('', encoding='utf-8')
        asked = [zig, 'cc', '-target', values['triple'], '-###', '-c', str(empty), '-o', str(empty.with_suffix('.o'))]
        said = subprocess.run(asked, capture_output=True, text=True)
    line = next((one for one in said.stderr.splitlines() if '"-cc1"' in one), None) or \
        die('zig cc gives no command for %s:\n%s' % (values['triple'], said.stderr))
    words = re.findall(r'"((?:[^"\\]|\\.)*)"', line)
    words = [word.replace('\\\\', '\\') for word in words]
    triple = words[words.index('-triple') + 1]
    found = []
    for at, word in enumerate(words[:-1]):
        nxt = words[at + 1]
        if word == '-isystem' and not Path(nxt).as_posix().endswith('/lib/include'):
            found += ['-isystem', Path(nxt).resolve().as_posix()]
        elif word == '-D':
            found += ['-D' + nxt]
    return ['--target=' + triple, '-nostdlibinc'] + found


def flags_of(command, zig):
    at = command.index('cc') + 1 if command[0] == zig else 1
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
    system = system_of(zig, values)
    return [(command[-1], system + flags_of(command, zig)) for command, _ in dump_jobs(config, values).values()]


def faults_of(tidy, root, source, flags):
    asked = [tidy, source, '--quiet', '--checks=' + CHECKS, '--header-filter=^(src|include)[/\\\\]', '--'] + flags
    said = subprocess.run(asked, cwd=root, capture_output=True, text=True, encoding='utf-8', errors='replace')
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


def excused(listed, check, path):
    hit = False
    for entry in listed:
        if entry['rule'] == check and fnmatch.fnmatch(path, entry['path']):
            hit = check_exceptions.used(entry)
    return hit


def main():
    args = arguments()
    config, values = prepared(args)
    root = Path(values['root'])
    folder = fetch.llvm_found(config['llvm']) or die('LLVM %s is not fetched: run fetch --llvm'
                                                     % config['llvm']['version'])
    tidy = (Path(folder) / ('clang-tidy.exe' if os.name == 'nt' else 'clang-tidy')).as_posix()
    jobs = []
    for target in config['targets']:
        args.target = target
        mine, chosen = prepared(args)
        jobs += tidy_jobs(mine, chosen, chosen['zig'])
    with concurrent.futures.ThreadPoolExecutor(values['jobs']) as pool:
        found = sorted(set(fault for faults in pool.map(lambda job: faults_of(tidy, root, *job), jobs)
                           for fault in faults))
    entries = [entry for entry in check_exceptions.entries_of(config, 'style', args.root)
               if CHECKED.match(str(entry.get('rule')))]
    listed, wrong = check_exceptions.listed(entries, 'style', sorted({entry['rule'] for entry in entries}))
    kept = ['%s:%d: %s %s' % (path, line, check, what) for path, line, check, what in found
            if not excused(listed, check, path)]
    report(kept + wrong + check_exceptions.stale(listed), len({source for source, _ in jobs}))

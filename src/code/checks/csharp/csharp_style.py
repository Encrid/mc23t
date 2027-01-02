# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""csharp_style checks the rules of src/guidelines/coding_style_csharp.md that
our own program finds. csharp_analyzers finds the others.

AT          A fault of dotnet format.
owners      SAID stands beside each function that takes memory, and beside no
            other. The name of a class is its constructor and its start values.
own_faults  The counting code of the tools has static counts: D8 states it.
form_faults dotnet format reads its settings only from a file above the code.
            So it reads a copy of the code, beside such a file.
"""
import re
import subprocess
import tempfile
from pathlib import Path

from building.build_setup import ready
from building.csharp.compile_groups import read_csharp
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, TEST, none_of, taken
from core.folders import SOURCE
from core.headers import rows_with
from core.own_writes import copied_file, text_written
from core.report import die, report
from fetching.csharp.tool_values import dotnet_env
from instrumenting.counting_code import is_counting
from syntax.csharp.csharp_program import ask_csharp, fault_row

READS = ((CODE, TEST), ('csharp',))
FORM = SOURCE / 'syntax' / 'csharp' / 'form.globalconfig'
AT = re.compile(r'^(?P<path>.+?)\((?P<line>\d+),\d+\): error \w+: (?P<what>.+?)(?: \[.*\])?$')
SAID, STATE = 'It takes memory', 'D8'
ADDRESS = re.compile(r'\s*https?://\S+')


def owners(root, answers, paths):
    paths = {path for path in paths if not path.startswith('tests/')}
    takers = {(one['path'], one['other']) for answer in answers for one in answer['takers'] if one['path'] in paths}
    rows = {(path, name) for path in paths
            for name in rows_with(path, (root / path).read_text(encoding='utf-8'), SAID)}
    return [(path, 1, 'data', "'%s' takes new memory, and the header does not say \"%s\"" % (name, SAID))
            for path, name in takers - rows] + [
            (path, 1, 'data', "'%s' takes no new memory, and the header says \"%s\"" % (name, SAID))
            for path, name in rows - takers]


def own_faults(root, answers, paths):
    rows = {fault_row(fault) for answer in answers for fault in answer['faults']
            if not fault['path'].startswith('tests/')}
    rows = [row for row in rows if row[2] != STATE or not is_counting(root, row[0])]
    return sorted(rows) + owners(root, answers, paths)


def form_text():
    lines = FORM.read_text(encoding='utf-8').splitlines()
    return '\n'.join(['root = true', '[*.cs]'] + [line for line in lines if not line.startswith(('is_global', '#'))])


def form_faults(config, values, root, paths):
    with tempfile.TemporaryDirectory(dir=values['build']) as name:
        folder = Path(name).resolve()
        for path in paths:
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            copied_file(root / path, folder / path)
        text_written(folder / '.editorconfig', form_text())
        done = subprocess.run([values['dotnet'], 'format', 'whitespace', str(folder), '--folder',
                               '--verify-no-changes'], cwd=folder, env=dotnet_env(config, values), capture_output=True)
        said = (done.stdout + done.stderr).decode('utf-8', 'replace')
        faults = [m for m in (AT.match(line.strip()) for line in said.splitlines()) if m]
        if done.returncode and not faults:
            die('dotnet format fails:\n%s' % said)
        return [(Path(m.group('path')).resolve().relative_to(folder).as_posix(), int(m.group('line')), 'AV2400',
                 m.group('what')) for m in faults]


def long_lines(config, root, paths):
    most = config['style']['csharp']['columns']
    return [(path, at, 'AV2400', 'the line has %d columns, and %d is the most' % (len(line.expandtabs(4)), most))
            for path in paths for at, line in enumerate((root / path).read_text(encoding='utf-8').splitlines(), 1)
            if len(line.expandtabs(4)) > most and not ADDRESS.fullmatch(line)]


def comments(config, values, paths):
    answer = ask_csharp(config, values, {'mode': 'comments', 'files': paths, 'written': paths})
    return [fault_row(fault) for fault in answer['faults']]


def main():
    args = arguments(*OF_BUILD)
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    found = own_faults(args.root, read_csharp(config, values), paths) + form_faults(config, values, args.root, paths)
    found += long_lines(config, args.root, paths) + comments(config, values, paths)
    report(['%s:%d: %s %s' % fault for fault in sorted(found)], len(paths))

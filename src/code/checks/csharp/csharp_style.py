# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""csharp_style checks the rules of src/guidelines/coding_style_csharp.md that
our own program finds. csharp_analyzers finds the others.

A tool has no table and no system, so the rules of a game do not read it. The
form of a line holds for each file.

OF_GAMES    These rules hold only for the code of a game.
AT          A fault of dotnet format.
form_faults dotnet format reads its settings only from a file above the code.
            So it reads a copy of the code, beside such a file.
"""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from building.build_setup import ready
from building.csharp_compile_groups import END, games_of, read_csharp, unused
from core.arguments import arguments
from core.files import ours
from core.folders import SOURCE
from core.report import die, report
from core.settings import config_of, languages_of
from fetching.dotnet_sdk import dotnet_env
from syntax.csharp.csharp_program import ask_csharp

FORM = SOURCE / 'syntax' / 'csharp' / 'form.globalconfig'
OF_GAMES = re.compile(r'D\d+|S1|AV1562|AV1702')
AT = re.compile(r'^(?P<path>.+?)\((?P<line>\d+),\d+\): error \w+: (?P<what>.+?)(?: \[.*\])?$')
ADDRESS = re.compile(r'\s*https?://\S+')


def own_faults(config, values):
    games = games_of(config, values)
    return sorted({(fault['path'], fault['line'], fault['rule'], fault['what'])
                   for answer in read_csharp(config, values) for fault in answer['faults']
                   if not fault['path'].startswith('tests/')
                   and (fault['path'] in games or not OF_GAMES.fullmatch(fault['rule']))})


def form_text():
    lines = FORM.read_text(encoding='utf-8').splitlines()
    return '\n'.join(['root = true', '[*.cs]'] + [line for line in lines if not line.startswith(('is_global', '#'))])


def form_faults(config, values, root, paths):
    with tempfile.TemporaryDirectory(dir=values['build']) as name:
        folder = Path(name).resolve()
        for path in paths:
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / path, folder / path)
        (folder / '.editorconfig').write_text(form_text(), encoding='utf-8')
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
    return [(fault['path'], fault['line'], fault['rule'], fault['what']) for fault in answer['faults']]


def main():
    args = arguments()
    if 'csharp' not in languages_of(config_of(args.root)):
        return report([], 0)
    config, values = ready(args)
    paths = [path for path in ours(args.root, ()) if path.endswith(END) and not path.startswith('third_party/')]
    found = own_faults(config, values) + form_faults(config, values, args.root, paths)
    found += long_lines(config, args.root, paths) + comments(config, values, paths)
    report(['%s:%d: %s %s' % fault for fault in sorted(found)] + unused(config, values), len(paths))

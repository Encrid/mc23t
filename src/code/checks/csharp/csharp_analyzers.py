# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""csharp_analyzers runs the analyzers of the SDK of .NET and those of the C#
guidelines. Each warning is a fault.

[csharp_analyzers] of toolchain.toml says which rules are on, and why some are
off. No project changes that.

NEWER     The rules N: an older spelling, and the rules that find it.
CHECKED   The names of the rules that are on without a list.
FILLED    A library sets each property that it fills from a file. So such a
          list has a setter, and the class shows it with the attribute of the
          library.
OPTIONS   A name or a comment can say that a program made the file. The
          analyzers then read nothing in it, so `generated_code` tells them to
          read it.
assembly_of
          A library with test = true goes to nobody: it becomes a part of a
          test program. So it compiles as a module, and CA2255 lets it start
          with its program. A trial had each rule on: of 97 rules that found a
          fault in a library, only this one was silent for the module. No
          artifact that ships can link it: stated_names refuses that.
analyzed  A result that an attribute turned off is a fault too.
found_at  An analyzer names a file in 3 ways.
"""
import json
import re
import subprocess
import tempfile
import urllib.parse
from pathlib import Path

from building.build_setup import ready
from building.csharp.compile_groups import read_csharp, csharp_groups_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.own_writes import text_written
from core.report import die, report
from core.variables import expanded

READS = ((CODE,), ('csharp',))
LEVEL = '{analyzers}/analyzers/build/config/analysislevel_11_all.globalconfig'
FORM = '{toolchain}/syntax/csharp/form.globalconfig'
ANALYZERS = ('{analyzers}/analyzers/Microsoft.CodeAnalysis.NetAnalyzers.dll',
             '{analyzers}/analyzers/Microsoft.CodeAnalysis.CSharp.NetAnalyzers.dll',
             '{analyzers}/codestyle/cs/Microsoft.CodeAnalysis.CodeStyle.dll',
             '{analyzers}/codestyle/cs/Microsoft.CodeAnalysis.CSharp.CodeStyle.dll',
             '{guidelines}/analyzers/dotnet/cs/CSharpGuidelinesAnalyzer.dll')
CHECKED = re.compile(r'(?:CA|CS|SYSLIB|AV)\d+')
OPTIONS = ('is_global = true', 'global_level = 200', 'generated_code = false')
FILLED = 'CA2227'
NEWER = {
    'N1': (('IDE0041',), 'is null'),
    'N2': (('IDE0083',), 'is not'),
    'N3': (('IDE0019', 'IDE0020', 'IDE0078', 'IDE0260'), 'a pattern of is'),
    'N4': (('IDE0090',), 'new()'),
    'N5': (('IDE0028', 'IDE0300', 'IDE0301', 'IDE0302', 'IDE0303', 'IDE0304', 'IDE0305',
            'IDE0306'), 'a collection in brackets'),
    'N6': (('IDE0056', 'IDE0057'), 'an index from the end, or a range'),
    'N7': (('IDE0066',), 'an expression of switch'),
    'N8': (('IDE0161',), 'a namespace with no braces'),
    'N9': (('IDE0018',), 'the variable of out in the call'),
    'N10': (('IDE0063',), 'using with no braces'),
    'N11': (('IDE0029', 'IDE0030', 'IDE0031', 'IDE0074', 'IDE0270'), 'the operators of null: ??, ??= and ?.'),
    'N12': (('IDE0032',), 'a property with no field of its own'),
}


def rules_of(config):
    table, newer = config['csharp_analyzers'], {one for names, _ in NEWER.values() for one in names}
    lines = ['dotnet_diagnostic.%s.severity = warning' % rule for rule in sorted({*newer, *table['on']})]
    lines += ['dotnet_diagnostic.%s.severity = none' % rule for rule in sorted(table['off'])]
    return '\n'.join([*OPTIONS, *lines, *('dotnet_diagnostic.%s = %s' % pair
                                          for pair in sorted(table['limits'].items()))]) + '\n'


def assembly_of(artifact):
    return 'exe' if artifact['kind'] == 'program.csharp' else 'module' if artifact.get('test') else 'library'


def compile_of(config, values, group, folder):
    argv = expanded(['-target:' + assembly_of(group['artifact']), '{csharp}', '-warnaserror-',
                     '-nowarn:CS1591,CS1573', '-analyzerconfig:' + LEVEL, '-analyzerconfig:' + FORM,
                     *('-analyzer:' + path for path in ANALYZERS)], values)
    argv += ['-doc:%s/code.xml' % folder, '-out:%s/code.dll' % folder, '-errorlog:%s/said.json,version=2.1' % folder,
             '-analyzerconfig:%s/own.globalconfig' % folder]
    argv += ['-r:' + path for path in group['references']] + group['files'] + group['others']
    return argv


def analyzed(config, values, group):
    root = Path(values['root'])
    with tempfile.TemporaryDirectory(dir=values['build']) as name:
        folder = Path(name).as_posix()
        text_written(Path(name) / 'own.globalconfig', rules_of(config))
        given = Path(name) / 'given.rsp'
        text_written(given, '\n'.join('"%s"' % one for one in compile_of(config, values, group, folder)) + '\n')
        done = subprocess.run(expanded(['{csharp_run}', '{csc}/csc.dll', '@' + given.as_posix()], values), cwd=root,
                              capture_output=True)
        if done.returncode:
            die('the code does not compile, so no analyzer reads it:\n%s' % '\n'.join(
                line for line in done.stdout.decode('utf-8', 'replace').splitlines() if ': warning ' not in line))
        said = json.loads((Path(name) / 'said.json').read_text(encoding='utf-8-sig'))
    return [found_at(one, root) for one in said['runs'][0]['results']]


def found_at(one, root):
    where = (one.get('locations') or [{}])[0].get('physicalLocation', {})
    uri = urllib.parse.unquote(where.get('artifactLocation', {}).get('uri', ''))
    path = Path(re.sub(r'^file:/*(?=[A-Za-z]:)|^file://', '', uri))
    path = path.resolve() if path.is_absolute() else root / path
    path = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()
    return path, where.get('region', {}).get('startLine', 1), one['ruleId'], one['message']['text']


def said_of(rule, what, own):
    newer = next(((name, text) for name, (names, text) in NEWER.items() if rule in names), None)
    if newer:
        return '%s %s  ->  %s' % (newer[0], what, newer[1])
    return '%s %s' % (rule, what) if rule in own or CHECKED.fullmatch(rule) else None


def filled_lines(config, values):
    return {(row['path'], row['line']) for answer in read_csharp(config, values) for row in answer['rows']
            if row['kind'] == 'filled'}


def main():
    args = arguments(*OF_BUILD)
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    own, found, count = set(config['csharp_analyzers']['on']), set(), 0
    for group in csharp_groups_of(config, values):
        mine = {path for path in group['files'] if not path.startswith('tests/')}
        count += len(mine)
        found |= {fault for fault in (analyzed(config, values, group) if mine else []) if fault[0] in mine}
    filled = filled_lines(config, values) if any(rule == FILLED for _, _, rule, _ in found) else set()
    told = [(path, line, said_of(rule, what, own)) for path, line, rule, what in sorted(found)
            if not (rule == FILLED and (path, line) in filled)]
    report(['%s:%d: %s' % fault for fault in told if fault[2]], count)

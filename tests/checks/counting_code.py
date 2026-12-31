# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""counting_code: only the counting code of the tools has static state, and only
the rule about static state leaves it out.

The rule checks a copy of the tools as a project. A drawn file of the tools gets
static state, and so does a file that stands beside the counting code. The
counting code gets a fault of another rule. The check must name all 3, and no
static state beside. Then a project gets a file with the text,
the name and the path of the counting code, and the headers that it names. There
each static value is a fault.

ROWS     1 row for each language: its check, its rule about static state, the
         counting code, the file beside it, and where the other code of the
         tools is.
PLANT    The static state, after the first line that opens a type.
OTHER    A fault of another rule, for the counting code.
OPENS    The place for both.
CALLER   The configuration of the tools builds this file, and tree_rules reads
         each file that a configuration builds. The copy has no tests.
"""
import re
from pathlib import Path

from core.folders import SOURCE
from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import draw_project, files_of

COUNTS, ELSEWHERE = 'the counts of the tools are static', 'static state in other code of the tools is a fault'
RULES, PROJECT = 'each other rule reads the counting code of ', 'the counting code of a project is code as each other'
SPOKEN = {'csharp': 'C#', 'c': 'C'}
CLAIMS = COUNTS, ELSEWHERE, *(RULES + one for one in SPOKEN.values()), PROJECT
ASKS = 'instrumenting/counting_code.py'
STANDS = 'return whole.parent.parent == home / RUNTIME.relative_to(HERE) and whole.name in added_names(home)'
FAULTS = {
    'no file is counting code': (ASKS, STANDS, 'return False', COUNTS),
    'each file of the tools is counting code': (ASKS, STANDS, 'return SOURCE in whole.parents', ELSEWHERE),
    'each file of the runtime is counting code': (ASKS, STANDS, 'return whole.parent.parent == RUNTIME', ELSEWHERE),
    'the path is enough': (ASKS, STANDS, 'return str(path).endswith(tuple(added_names(home)))', PROJECT),
    'the check of C# reads no rule there': (
        'checks/csharp/csharp_style.py', 'row[2] != STATE or not is_counting(root, row[0])',
        'not is_counting(root, row[0])', RULES + 'C#'),
    'the check of C reads no rule there': (
        'checks/c/tree_rules.py', "what.startswith('G4 ') and ", '', RULES + 'C')}
ROWS = {'csharp': ('csharp_style', 'D8', 'instrumenting/runtime/csharp/Probe.cs',
                   'instrumenting/runtime/csharp/Host.cs',
                    'syntax/csharp/*/*.cs'),
        'c': ('tree_rules', 'G4', 'instrumenting/runtime/c/area.c', 'instrumenting/runtime/c/branches.h',
              'testing/runtime/c/*.h')}
PLANT = {'csharp': '\tprivate static readonly System.Collections.Generic.List<int> s_held = [];\n\n',
         'c': 'static int s_held[2];\n'}
OTHER = {'csharp': ('S1', '\tprivate delegate int Held( int one );\n\n'), 'c': ('V1', 'typedef int held;\n')}
OPENS = {'csharp': re.compile(r'^(?:public|internal) static class \w+\n\{\n', re.M),
         'c': re.compile(r'^ *#include .*\n(?!(?:.*\n)*? *#include )', re.M)}
TOOLS, ARTIFACTS = 'src/code/', '.toolchain/config/artifacts.toml'
CALLER = 'tests/instrumenting/refused_call.c'
LIBRARY = '\n[[artifact]]\nname = "counting"\nkind = "library"\nsources = ["%s"]\n'


def planted(root, path, language, text):
    whole = (root / path).read_text(encoding='utf-8')
    at = OPENS[language].search(whole).end()
    put_text(root / path, whole[:at] + text + whole[at:])
    return whole.count('\n', 0, at) + 1


def with_headers(counting):
    text = (SOURCE / counting).read_text(encoding='utf-8')
    for name in (Path(counting).name, *re.findall(r'^ *#include "(.+)"', text, re.M)):
        path = Path(counting).with_name(name).as_posix()
        yield TOOLS + path, (SOURCE / path).read_text(encoding='utf-8')


def faults_of(said, rule):
    return {(path, int(line)) for path, line in re.findall(r'^(src/\S+?):(\d+): %s ' % rule, said.text, re.M)}


def holds(draw, world):
    home, names = world.own_tools().home, []
    (home / CALLER).parent.mkdir(parents=True, exist_ok=True)
    put_text(home / CALLER, (SOURCE.parents[1] / CALLER).read_text(encoding='utf-8'))
    for language, (check, state, counting, beside, others) in ROWS.items():
        if world.aimed.startswith(RULES) and world.aimed != RULES + SPOKEN[language]:
            continue
        files = sorted(path.relative_to(home).as_posix() for path in (home / TOOLS).glob(others)
                       if OPENS[language].search(path.read_text(encoding='utf-8')))
        other, (rule, fault) = draw.pick(files), OTHER[language]
        wanted = {(path, planted(home, path, language, PLANT[language])) for path in (other, TOOLS + beside)}
        named = TOOLS + counting, planted(home, TOOLS + counting, language, fault)
        said = world.checked(home, 'check', '--only', check)
        found = faults_of(said, state)
        claim(not found - wanted, '%s: %s: %s' % (COUNTS, sorted(found - wanted), said.text[-2000:]))
        claim(wanted <= found, '%s: %s: %s' % (ELSEWHERE, sorted(wanted - found), said.text[-2000:]))
        claim(named in faults_of(said, rule), '%s: %s: %s' % (RULES + SPOKEN[language], named, said.text[-2000:]))
        project = draw_project(draw, languages=(language,))
        copied = tuple(with_headers(counting))
        project = project.changed(more=(
            *copied,
            (ARTIFACTS, files_of(project)[ARTIFACTS] + LIBRARY % (TOOLS + counting))))
        said = world.checked(world.folder('project_' + language, project), 'check', '--only', check)
        found = {path for path, _ in faults_of(said, state)}
        claim(found == {path for path, _ in copied}, '%s: %s: %s' % (PROJECT, found, said.text[-2000:]))
        names.append(other)
    return repr(names)

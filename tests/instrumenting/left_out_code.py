# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""left_out_code: the report of the branches leaves out each side that only a
fault made on purpose can reach, and no other side.

No case calls the code, so the report must have each side of each condition that
it does not leave out. A program in C and one in C++ hold the same rows.

ROWS     1 function for each row. {{off}} is a fault that the shipped build turns
         off, and {{on}} is a value that it turns on. A mark at the end of a line
         says what the report must have of its condition: @TF both sides, @T
         only the true one, @F only the false one, and @- none.
LIKE     A variable of both builds, a fault of a file that nobody names, and a
         constant of both builds. None of them is such a fault.
held     A variable is the fault only if nothing else goes into it.
ASKED    A fault can also be a call with a text, which the shipped build reads as
         false.
SHADOW   A header with a variable that has the name of a fault.
moved    Then the same folder gets the same code some lines lower, and names no file
         of faults. The report must have each side at its new line.
"""
import collections
import re

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

ROWS = ('''    if ({off}) @F
        at = 1;
''', '''    if (p @TF
        && !{off}) @T
        at = 1;
''', '''    if ({off}) { @F
        if (p) @-
            at = 1;
    } else if (q) { @TF
        at = 2;
    }
''', '''    if ({off} @F
        && p) @-
        at = 1;
''', '''    if (!{on}) @F
        at = 1;
''', '''    if (at) @TF
        goto inner;
    if ({off}) { @F
inner:
        if (p) @TF
            at = 1;
    }
''', '''    if (p) @TF
        return (1);
    if (!{off}) @T
        return (2);
    if (q) @-
        return (3);
''', '''    switch (at) {
    case 0:
        at = 1;
        if ({off}) { @F
            at = 3;
            [[fallthrough]];
    case 1:
            at = 2;
        } else {
            break;
        }
        if (p) @TF
            return (3);
        break;
    default:
        break;
    }
''', '''    if (at) @TF
        goto body;
    for (;
        {off}; @F
        at += p @TF
            ? 1 : 2) {
body:
        if (at > 3) @TF
            break;
    }
''', '''    while ({off}) { @F
        if (p) @-
            at++;
    }
''', '''    if (!{off} @T
        || p) @-
        at++;
''', '''    if ({off} @F
        || p) @TF
        at++;
''', '''    at += {off} @F
        ? (p @-
            ? 1 : 2) : 3;
''', '''    if ({like}) @TF
        at = 1;
''', '''    if ({unnamed}) @TF
        at = 1;
''', '''    if (FIXED) {
        if (p) @TF
            at = 1;
    }
''', '''#ifdef TEST_BUILD
    if ({off}) { @F
#else
    {
#endif
        if (p) @TF
            at = 1;
    }
''', '''    bool held = {off};

    if (held) @F
        at = 1;
''', '''    bool held = {off};

    held = held @TF
        || p; @TF
    if (held) @TF
        at = 1;
''', '''    if (FAULT("a")) @F
        at = 1;
''', '''    if (p @TF
        && FAULT("b")) @F
        at = 1;
''')
FUNCTION = '''
int {name}(int at, bool p, bool q);
int {name}(int at, [[maybe_unused]] bool p, [[maybe_unused]] bool q)
{{
{body}    return (at);
}}
'''
FAULT = '#ifdef TEST_BUILD\nextern bool %s;\n#else\nconstexpr bool %s = %s;\n#endif\n'
ASKED = '''#ifdef TEST_BUILD
bool is_fault(const char *name);
#define FAULT(name) is_fault(name)
#else
#define FAULT(name) false
#endif
'''
SHADOW = '''[[maybe_unused]] static inline int shadow(bool given)
{{
    bool {local} = given;

    if ({local}) @TF
        return (1);
    return (0);
}}
'''
MAIN = '''
int main(void)
{
    return (0);
}
'''
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp')}
READ, LEFT = 'the run judges the code', 'a side that only a fault reaches is left out'
KEPT = 'a side that a case can reach is reported'
COUNT, WHOLE = 'the run says how many sides it leaves out', 'with no file of faults, each side is reported'
CLAIMS = READ, LEFT, KEPT, COUNT, WHOLE
SWITCHES = 'instrumenting/c/fault_switches.py'
FAULTS = {
    'a label is no way into the code of a fault': (SWITCHES, "if kind == 'LabelStmt' or (", 'if (', KEPT),
    'the body of a while is reached': (SWITCHES, "'WhileStmt': (0, {1: True}), ", '', LEFT),
    'the code after a jump is reached': (SWITCHES, 'return self.after(raw)', 'return {}', LEFT),
    'a file that nobody names has faults': (SWITCHES, 'if path not in self.headers:', 'if False:', KEPT),
    'nobody says how many sides are left out': (
        'instrumenting/unreached.py', '    if cut:\n', '    if False:\n', COUNT)}
SIDE = re.compile(r'^(src/\S+?):(\d+):\d+: no case makes this condition (true|false)$', re.M)
SIDES = {'@TF': ('true', 'false'), '@T': ('true',), '@F': ('false',), '@-': ()}
MARK = re.compile(r' (@TF|@T|@F|@-)$')


def unmarked(path, text):
    lines, marks = text.split('\n'), {}
    for at, line in enumerate(lines):
        found = MARK.search(line)
        if found:
            marks[path, str(at + 1)], lines[at] = SIDES[found.group(1)], line[:found.start()]
    return '\n'.join(lines), marks


def program(draw, language):
    name, (ending, header), top = draw.word(), KINDS[language], '#pragma once\n\n'
    named, other, body, faults = top, top, '', []
    for row in draw.order(ROWS):
        words = {key: '%s_%s' % (key, draw.word()) for key in ('off', 'on', 'like', 'unnamed')}
        words = {key: '%s_%d' % (word, len(faults)) for key, word in words.items()}
        faults += [(words[key], key == 'on') for key in ('off', 'on') if '{%s}' % key in row]
        named += 'extern bool %s;\n' % words['like'] if '{like}' in row else ''
        if '{unnamed}' in row:
            faults.append((words['unnamed'], False))
            other += FAULT % (words['unnamed'], words['unnamed'], 'false')
        text = re.sub(r'\{(off|on|like|unnamed)\}', lambda found: words[found.group(1)], row)
        body += FUNCTION.format(name='take_%d_%s' % (len(body), draw.word()), body=text)
    local = 'local_' + draw.word()
    named += 'constexpr bool FIXED = false;\n\n' + SHADOW.format(local=local)
    faults.append((local, False))
    named += ''.join(FAULT % (one, one, str(value).lower()) for one, value in faults if 'unnamed' not in one)
    named, folder = named + '\n' + ASKED, 'src/%s/' % name
    code = '#include "named.%s"\n#include "other.%s"\n' % (header, header) + body + '\n' + MAIN.strip() + '\n'
    turned = '#include "named.%s"\n#include "other.%s"\n\n' % (header, header) + ''.join(
        'bool %s = %s;\n' % (one, str(value).lower()) for one, value in faults)
    turned += '\nbool is_fault(const char *name)\n{\n    return (name == nullptr);\n}\n'
    likes = ''.join('bool %s = false;\n' % one for one in re.findall(r'^extern bool (like_\w+);', named, re.M))
    marked = {folder + name + '.' + ending: code, folder + 'named.' + header: named, folder + 'other.' + header: other,
              folder + 'likes.' + ending: '#include "named.%s"\n\n%s' % (header, likes)}
    return name, marked, 'tests/%s/turned.%s' % (name, ending), turned


def project_of(draw, programs, named):
    files, marks, artifacts, cases = {}, {}, [], []
    for name, marked, turned, text in programs:
        for path, one in marked.items():
            files[path], found = unmarked(path, one)
            marks.update(found)
        files[turned] = text
        sources, include = [path for path in marked if path.endswith(('.c', '.cpp'))], ['src/' + name]
        artifacts += [{'name': name, 'kind': 'program', 'sources': sources, 'include': include},
                      {'name': name + '_turned', 'kind': 'program', 'test': True, 'sources': [*sources, turned],
                       'include': include, 'defines': ['TEST_BUILD']}]
        cases.append({'name': name, 'run': ['{out}/%s{exe}' % name], 'process': 'status', 'kind': 'whole',
                      'catches': 'a program that does not start', 'claims': {'status': 0},
                      'false': {'run': ['{python}', '-c', 'raise SystemExit(1)'], 'breaks': 'status'}})
    faults = [path for path in files if path.rpartition('/')[2].startswith('named.')] if named else []
    files['.toolchain/config/artifacts.toml'] = toml_text({
        'artifact': artifacts, **({'branch_coverage': {'cuts': faults}} if faults else {})})
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': cases})
    return Project(draw.word(), (), tuple(files.items())), marks


def sides_of(world, folder, project):
    said = world.run(world.folder(folder, project), 'test', '--branches')
    claim('branches: ' in said.text, '%s: %s' % (READ, said.text[-3000:]))
    return collections.Counter(SIDE.findall(said.text)), said


def holds(draw, world):
    programs = [program(draw.inner(language), language) for language in KINDS]
    project, marks = project_of(draw, programs, True)
    told, said = sides_of(world, 'project', project)
    every = {(*place, side) for place in marks for side in ('true', 'false')}
    wanted = {(*place, side) for place, sides in marks.items() for side in sides}
    tail, texts = said.text[-1500:], dict(project.more)
    pairs = (LEFT, set(told) - wanted), (KEPT, wanted - set(told))
    wrong = ['%s: %s: %s: %s' % (claimed, row, texts[row[0]].split('\n')[int(row[1]) - 1].strip(), tail)
             for claimed, rows in pairs for row in sorted(rows)]
    count = 'branches: branches left out, because the shipped build turns their cut off: %d' % len(every - wanted)
    wrong += [] if count in said.lines() or wrong else ['%s: %s: %s' % (COUNT, count, tail)]
    if world.aimed in ('', WHOLE):
        lower = '\n' * (1 + draw.below(9))
        moved, marks = project_of(draw, [(name, {path: lower + text for path, text in marked.items()}, *rest)
                                         for name, marked, *rest in programs], False)
        told, said = sides_of(world, 'project', moved)
        every = {(*place, side) for place in marks for side in ('true', 'false')}
        wrong += ['%s: %s: %s' % (WHOLE, row, said.text[-1500:]) for row in sorted(every ^ set(told))]
    claim(not wrong, *wrong)
    return repr(sorted(texts.items()))

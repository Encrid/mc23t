# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unread_files: each file of C and C++ with a condition that the run does not
measure is named, and a file with none is not.

The report cannot count the sides of a file that no compiler reads. If it said
nothing, all would look reached.

FORMS    A body of a function for each way to write a condition, and for each
         text that only looks like one. Each body stands in a source that
         nothing compiles.
places   Where a file can stand. dead and lone are a source that nothing
         compiles and a header that nobody includes. far and near are a source
         of a different system and the header that it includes. That run measures
         them, so they are no fault here. tested is a header that only a test
         includes, so its sides come from the test. ignored is a file that git
         does not have.
"""
import re
import subprocess
import sys

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

FORMS = {
    'if': (True, 'if (a)\n        a = 2;'), 'while': (True, 'while (a)\n        a--;'),
    'for': (True, 'for (;;)\n        break;'), 'switch': (True, 'switch (a) {\n    default:\n        break;\n    }'),
    'and': (True, 'a = a && 1;'), 'or': (True, 'a = a || 1;'), 'ternary': (True, 'a = a ? 1 : 2;'),
    'separators': (True, "a = 1'000 < a && a < 2'000;"),
    'comment': (False, '/* if (a) */ a = 1; // while (a)'), 'text': (False, 'a = "if (a) || b ? c"[0];'),
    'static_assert': (False, 'static_assert(sizeof(int) == 4 || sizeof(int) == 2,\n        "a or b");'),
    'directive': (False, '\n#if defined(A) && defined(B)\n    a = 3;\n#endif'),
    'macro': (False, '\n#define EITHER(a, b) \\\n    ((a) || (b))\n    a = 3;')}
BODY = '''{include}int {name}(int a);
int {name}(int a)
{{
    {text}
    return (a);
}}
'''
HEADER = '''#pragma once

static inline int {name}(int a)
{{
    {text}
    return (a);
}}
'''
MAIN = '''{include}
int main(void)
{{
    return ({call});
}}
'''
HERE, THERE = ('windows', 'posix') if sys.platform == 'win32' else ('posix', 'windows')
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp')}
NAMED, UNNAMED = 'a file with a condition that nobody measures is named', 'a file with no condition is not named'
APART, TESTED = 'a file of a different system is named apart', 'a header that only a test includes is measured there'
CLAIMS = NAMED, UNNAMED, APART, TESTED
FAULTS = {
    'a text in quotes or a comment is read as code': (
        'instrumenting/c/unmeasured_files.py', "included_files.COMMENT.sub(b' ', included_files.SPLICE.sub(b'', text))",
        "included_files.SPLICE.sub(b'', text)", UNNAMED),
    'a question mark is no condition': (
        'instrumenting/c/unmeasured_files.py', "|&&|\\|\\||\\?')", "|&&|\\|\\|')", NAMED),
    'each file that this system does not compile is one of another': (
        'instrumenting/c/unmeasured_files.py', 'ELSEWHERE if path in other else UNPROBED', 'ELSEWHERE', NAMED),
    'a file of a different system is a fault': (
        'instrumenting/c/unmeasured_files.py', 'ELSEWHERE if path in other else UNPROBED', 'UNPROBED', APART),
    'nobody reads the tests for a header': (
        'instrumenting/c/unmeasured_files.py', "source.startswith('tests/') and", 'False and', TESTED)}
FAULT = re.compile(r'^(src/\S+): this file has a condition and no probe$', re.M)
ELSEWHERE = re.compile(r'^branches: files that only a different target compiles.*?: (.+)$', re.M)
SIDE = re.compile(r'^(src/\S+?):\d+:\d+: no case makes this condition (?:true|false)$', re.M)


def files_for(draw, language):
    (ending, header), folder = KINDS[language], 'src/%s/' % draw.word()
    texts, wanted, apart, tested = {}, {}, set(), 'tested_%s.%s' % (draw.word(), header)
    for form, (is_condition, text) in FORMS.items():
        name = '%s_%s' % (draw.word(), form)
        texts[folder + 'dead_%s.%s' % (name, ending)] = BODY.format(include='', name=name, text=text)
        wanted[folder + 'dead_%s.%s' % (name, ending)] = is_condition
    for _ in range(2):
        form, name = draw.pick(FORMS), draw.word()
        texts[folder + 'lone_%s.%s' % (name, header)] = HEADER.format(name=name, text=FORMS[form][1])
        wanted[folder + 'lone_%s.%s' % (name, header)] = FORMS[form][0]
    name, near = draw.word(), 'near_%s.%s' % (draw.word(), header)
    texts[folder + near] = HEADER.format(name='near', text=FORMS['if'][1])
    texts[folder + '%s_%s.%s' % (name, THERE, ending)] = BODY.format(
        include='#include "%s"\n\n' % near, name=name, text=FORMS['ternary'][1])
    apart = {folder + near, folder + '%s_%s.%s' % (name, THERE, ending)}
    texts[folder + '%s_%s.%s' % (name, HERE, ending)] = BODY.format(include='', name=name, text='a++;')
    texts[folder + 'start.' + ending] = MAIN.format(include='int %s(int a);\n' % name, call='%s(-1)' % name)
    texts[folder + tested] = HEADER.format(name='tested', text=FORMS['if'][1])
    test = 'tests/%s_test.%s' % (name, ending)
    texts[test] = MAIN.format(include='#include "%s"\n' % tested, call='tested(0)')
    texts[folder + 'ignored.' + ending] = BODY.format(include='', name='ignored', text=FORMS['if'][1])
    artifacts = [{'name': name, 'kind': 'program', 'include': [folder[:-1]],
                  'sources': [folder + 'start.' + ending, folder + name + '_{system}.' + ending]},
                 {'name': name + '_test', 'kind': 'program', 'test': True, 'sources': [test], 'include': [folder[:-1]]}]
    return texts, wanted, apart, folder + tested, artifacts


def case_of(artifact):
    return {'name': artifact['name'], 'run': ['{out}/%s{exe}' % artifact['name']], 'process': 'status', 'kind': 'whole',
            'catches': 'a program that does not start', 'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(1)'], 'breaks': 'status'}}


def holds(draw, world):
    every = [files_for(draw.inner(language), language) for language in KINDS]
    texts = {path: text for one in every for path, text in one[0].items()}
    artifacts = [artifact for one in every for artifact in one[4]]
    texts['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts})
    texts['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': [case_of(one) for one in artifacts]})
    texts['.gitignore'] = 'build/\nignored.*\n'
    root = world.folder('project', Project(draw.word(), (), tuple(texts.items())))
    subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
    said = world.run(root, 'test', '--branches')
    told, tail = set(FAULT.findall(said.text)), said.text[-1500:]
    wanted = {path: is_condition for one in every for path, is_condition in one[1].items()}
    apart, found = set().union(*(one[2] for one in every)), ELSEWHERE.search(said.text)
    others = set(found.group(1).split(', ')) if found else set()
    tested, sides = {one[3] for one in every}, SIDE.findall(said.text)
    wrong = ['%s: %s: %s' % (NAMED, path, tail) for path in sorted(wanted) if wanted[path] and path not in told]
    wrong += ['%s: %s: %s' % (UNNAMED, path, tail) for path in sorted(told - tested - apart) if not wanted.get(path)]
    wrong += [] if others == apart and not told & apart else ['%s: %s, and not %s: %s' % (
        APART, sorted(others), sorted(apart), tail)]
    wrong += [] if sorted(sides) == sorted(tested) else ['%s: %s, and not %s: %s' % (
        TESTED, sides, sorted(tested), tail)]
    claim(not wrong, *wrong)
    return repr(sorted(texts.items()))

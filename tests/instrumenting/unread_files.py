# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unread_files: each file with a condition that the run does not measure is
named, and a file with none is not.

The report cannot count the sides of a file that no compiler reads. If it said
nothing, all would look reached.

FORMS    A body of a function for each way to write a condition, and for each
         text that only looks like one. Each body stands in a source that
         nothing compiles.
places   Where a file can stand. dead and lone are a source that nothing
         compiles and a header that nobody includes. far and near are a source
         of a different system and the header that it includes. That run measures
         them, so they are no fault here. tested is a header that only a test
         includes, so its sides come from the test. The build makes the headers
         that include near and tested, and the folder of the build is empty.
         ignored is a file that git does not have.
OTHERS   C# and Slang have a small project each. Nothing compiles the dead files,
         so their text is no whole program. C# has a source of a different system
         too. A shader imports a module with a condition. Another one imports a
         module that the build makes, and only that one imports a module with a
         condition. Both are compiled, so nobody names them in the first run.
"""
import dataclasses
import re
import sys
import tomllib

from projects.claims import claim
from projects.drawn_repository import repository
from projects.languages import LANGUAGES
from projects.small_projects import Project, draw_program, files_of, part_of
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
SHARED = {form: FORMS[form] for form in ('if', 'while', 'for', 'switch', 'and', 'or', 'ternary', 'comment')}
SHARP_FORMS = {
    **SHARED, 'arms': (True, 'a = a switch { 1 => 2, _ => 3 };'), 'value': (True, 'a = b ?? 1;'),
    'member': (True, 'a = b?.Length;'), 'item': (True, 'a = b?[0];'),
    'caught': (True, 'try { a = 1; } catch { a = 2; }'),
    'nullable': (False, 'int? b = a;\n\t\tstring?[] all = [];')}
SHARP_BODY = '''namespace Own;

public static class {name}
{{
\tpublic static int Turn( int a )
\t{{
\t\t{text}
\t\treturn a;
\t}}
}}
'''
SHADER_BODY = '''public int {name}(int a)
{{
    {text}
    return a;
}}
'''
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
MADE, MODULE = '#pragma once\n\n#include "%s"\n', 'module %s;\n'
CHOICE = 'a = a > 1 ? 1 : 2;'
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
SHARP, SHADER = ('a file of %s that nobody compiles is named if it has a condition' % one for one in ('C#', 'Slang'))
CLAIMS = NAMED, UNNAMED, APART, TESTED, SHARP, SHADER
OTHERS = {'csharp': (SHARP, 'cs', SHARP_FORMS, SHARP_BODY), 'slang': (SHADER, 'slang', SHARED, SHADER_BODY)}
ARTIFACTS = '.toolchain/config/artifacts.toml'
FAULTS = {
    'a text in quotes or a comment is read as code': (
        'instrumenting/unmeasured_files.py', "included_files.COMMENT.sub(b' ', included_files.SPLICE.sub(b'', text))",
        "included_files.SPLICE.sub(b'', text)", UNNAMED),
    'a question mark is no condition': (
        'instrumenting/unmeasured_files.py', "|&&|\\|\\||\\?')", "|&&|\\|\\|')", NAMED),
    'each file that this system does not compile is one of another': (
        'instrumenting/unmeasured_files.py', 'ELSEWHERE if path in other else UNPROBED', 'ELSEWHERE', NAMED),
    'a file of a different system is a fault': (
        'instrumenting/unmeasured_files.py', 'ELSEWHERE if path in other else UNPROBED', 'UNPROBED', APART),
    'nobody reads the tests for a header': (
        'instrumenting/unmeasured_files.py', "source.startswith('tests/') and", 'False and', TESTED),
    'a file of C# that nobody compiles has a place for its branches': (
        'instrumenting/csharp/changed_copy.py', 'for path in measured if path in texts}', 'for path in measured}',
        'KeyError: ', SHARP),
    'nobody names a file of C# that nobody compiles': (
        'instrumenting/csharp/changed_copy.py', 'unread(config, values, measured, texts, CONDITION)', '{}', SHARP),
    'a type that can be null is a condition': (
        'instrumenting/csharp/changed_copy.py', r'|\s\?|\?[?.]', r'|\?|\?[?.]', SHARP),
    'only a step for each source compiles': (
        'instrumenting/unmeasured_files.py',
        "'each' in kind or any('{sources}' in step.get('run', ()) for step in kind.get('steps', ()))", "'each' in kind",
        SHARP),
    'nobody names a file of Slang that nobody compiles': (
        'instrumenting/slang/changed_copy.py', 'unread(config, values, asked, read)', '{}', SHADER),
    'a run asks which files the shaders read before the build has made all of them': (
        'instrumenting/slang/changed_copy.py', 'return {path: [] for path in measured}, {}, []',
        'known = compiled(config, values, {}, {})\n'
        '    return {path: [] for path in known.intersection(measured)}, unread(config, values, measured, known), []',
        SHADER),
    'nobody looks for a file that the build makes': (
        'instrumenting/unmeasured_files.py', 'for file in read(artifact, mine))', 'for file in ())', SHADER),
    'a module that a shader imports is not compiled': (
        'instrumenting/unmeasured_files.py', 'included_files.reached(first, folders, memo) or [first]', '[first]',
        SHADER)}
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
        include='#include "made_%s"\n\n' % near, name=name, text=FORMS['ternary'][1])
    apart = {folder + near, folder + '%s_%s.%s' % (name, THERE, ending)}
    texts[folder + '%s_%s.%s' % (name, HERE, ending)] = BODY.format(include='', name=name, text='a++;')
    texts[folder + 'start.' + ending] = MAIN.format(include='int %s(int a);\n' % name, call='%s(-1)' % name)
    texts[folder + tested] = HEADER.format(name='tested', text=FORMS['if'][1])
    test = 'tests/%s_test.%s' % (name, ending)
    texts[test] = MAIN.format(include='#include "made_%s"\n' % tested, call='tested(0)')
    texts.update({'data/%s' % one: MADE % one for one in (near, tested)})
    texts[folder + 'ignored.' + ending] = BODY.format(include='', name='ignored', text=FORMS['if'][1])
    artifacts = [{'name': 'made_' + one, 'kind': 'file', 'sources': ['data/' + one]} for one in (near, tested)]
    artifacts += [{'name': name, 'kind': 'program', 'include': [folder[:-1]], 'inputs': ['{out}/made_' + near],
                   'sources': [folder + 'start.' + ending, folder + name + '_{system}.' + ending]},
                  {'name': name + '_test', 'kind': 'program', 'test': True, 'sources': [test],
                   'include': [folder[:-1]], 'inputs': ['{out}/made_' + tested]}]
    return texts, wanted, apart, folder + tested, artifacts


def case_of(artifact):
    return {'name': artifact['name'], 'run': ['{out}/%s{exe}' % artifact['name']], 'process': 'status', 'kind': 'whole',
            'catches': 'a program that does not start', 'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(1)'], 'breaks': 'status'}}


def with_made(draw, project, texts):
    program = dataclasses.replace(draw_program(draw, 'slang', False), made=True)
    whole, folder, name = project.changed(programs=(*project.programs, program)), program.folder, draw.word()
    path, head = part_of(program)[0].format(**program.words()), MODULE % (program.name + '_part')
    table, given = tomllib.loads(files_of(whole)[ARTIFACTS]), files_of(whole)[path]
    table['artifact'][-1]['include'] = [folder + '/shared']
    texts.update({
        ARTIFACTS: toml_text(table), path: given.replace(head, '%s\nimport %s;\n' % (head, name)),
        '%s/shared/%s.slang' % (folder, name): MODULE % name + '\n' + SHADER_BODY.format(
            name='turn', text=CHOICE)})
    return whole


def other_project(draw, language):
    (_, ending, forms, body), program = OTHERS[language], draw_program(draw, language, language == 'csharp')
    project, wanted, apart = Project(draw.word(), (program,)), set(), set()
    texts = {ARTIFACTS: files_of(project)[ARTIFACTS]}
    for form, (is_condition, text) in forms.items():
        name = draw.word().title().replace('_', '') + form.title()
        path = '%s/Dead%s.%s' % (program.folder, name, ending)
        texts[path] = body.format(name=name, text=text)
        wanted |= {path} if is_condition else set()
    if language == 'csharp':
        name, table = draw.word().title().replace('_', ''), tomllib.loads(texts[ARTIFACTS])
        for system, text in ((HERE, 'a++;'), (THERE, forms['ternary'][1])):
            texts['%s/%s_%s.cs' % (program.folder, name, system)] = body.format(name=name, text=text)
        apart = {'%s/%s_%s.cs' % (program.folder, name, THERE)}
        table['artifact'][0]['sources'].append('%s/%s_{system}.cs' % (program.folder, name))
        texts[ARTIFACTS] = toml_text(table)
    else:
        part = LANGUAGES[language].part[0].format(**program.words())
        texts[part] = '%s\n%s' % (files_of(project)[part], body.format(name='turn', text=CHOICE))
        project = with_made(draw, project, texts)
    return project.changed(more=tuple(texts.items())), wanted, apart


def other_named(draw, world, language):
    project, wanted, apart = other_project(draw, language)
    said = world.run(world.folder(language, project), 'test', '--branches')
    told, found = set(FAULT.findall(said.text)), ELSEWHERE.search(said.text)
    others = set(found.group(1).split(', ')) if found else set()
    claim(told == wanted and others == apart, '%s: %s, and apart %s: %s' % (
        OTHERS[language][0], sorted(told ^ wanted), sorted(others), said.text[-1500:]))
    return sorted(files_of(project)), sorted(wanted)


def holds(draw, world):
    chosen = [language for language, row in OTHERS.items() if world.aimed in ('', row[0])]
    told = [other_named(draw.inner(language), world, language) for language in chosen]
    return repr(told) + (native_named(draw, world) if not world.aimed or not chosen else '')


def native_named(draw, world):
    every = [files_for(draw.inner(language), language) for language in KINDS]
    texts = {path: text for one in every for path, text in one[0].items()}
    artifacts = [artifact for one in every for artifact in one[4]]
    texts[ARTIFACTS] = toml_text({'artifact': artifacts})
    texts['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': [
        case_of(one) for one in artifacts if one['kind'] == 'program']})
    texts['.gitignore'] = 'build/\nignored.*\n'
    root = world.folder('project', Project(draw.word(), (), tuple(texts.items())))
    repository(root)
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

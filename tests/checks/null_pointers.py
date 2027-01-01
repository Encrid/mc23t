# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""null_pointers: clang_tidy finds the read of a null pointer in C and in C++,
also in code that only 1 target compiles.

The project states the 4 targets. Each language has 1 source with a function for
each target, behind the macros of that target. In each language, 3 of the 4 read
a null pointer. The rule knows the line of each read, and the report must have
these lines and no other of this check.

READER   A read in a function that gets the pointer. clang sees it only if it
         follows the value into the function.
second_of
         A parameter that can point to const. Each language has 1.
APART    3 sources that clang_tidy cannot read. A command of 1 artifact builds
         the first one. The second one is only copied, and the third one is of
         no artifact. So nothing compiles these 2.
MADE     A source includes a header that only a step of the build makes.
"""
import re

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

MACROS = {'x86_64-windows-gnu': '(_WIN32) && defined(__x86_64__)', 'aarch64-windows-gnu':
          '(_WIN32) && defined(__aarch64__)', 'x86_64-linux-gnu': '(__linux__) && defined(__x86_64__)',
          'aarch64-linux-gnu': '(__linux__) && defined(__aarch64__)'}
READER = '''
#if defined%s
static int first_of(const int *values)
{
    return (values[0]);
}

static int read_one(int count)
{
    return (first_of(count > %d ? SOME : %s));
}
#endif
'''
START = '''#include <stdio.h>
#include "%s_made.h"

static const int SOME[] = {%d, 2};

static int second_of(int *values)
{
    int second = values[1];

    return (second);
}
'''
MAIN = '''
int main(int count, char **words)
{
    int values[] = {count, count, MADE};

    return (words[0] == nullptr || puts("told") < 0 || second_of(values) + read_one(count) == 0);
}
'''
KINDS = '''
[kinds.copied]
output = "{name}.txt"
steps = [{ copy = ["{sources}", "{output}"] }]

[kinds.apart]
output = "{name}.txt"
steps = [{ run = ["{python}", "tools/none.py", "{output}"] }]
'''
ENDINGS = {'c': 'c', 'cxx': 'cpp'}
LOST, GOOD_CODE = 'each read of a null pointer is in the report', 'no good line is in the report'
WRITABLE = 'a parameter that can point to const is in the report'
STATUS, UNREAD = 'a fault in the code makes the run red', 'each source that is not read is named with the reason'
APART = {'apart': 'the artifact %s has a build of its own', 'copied': 'no artifact compiles it',
         'alone': 'no artifact compiles it'}
CLAIMS = LOST, GOOD_CODE, WRITABLE, STATUS, UNREAD
FAULTS = {
    'the sources of C++ are not read': (
        'checks/c/clang_tidy.py', "{'c': 'cc', 'cxx': 'c++'}", "{'c': 'cc'}", LOST),
    'the sources of C are not read': (
        'checks/c/clang_tidy.py', "{'c': 'cc', 'cxx': 'c++'}", "{'cxx': 'c++'}", LOST),
    'only the first target is read': (
        'checks/c/clang_tidy.py', "for target in config['targets']:", "for target in list(config['targets'])[:1]:",
        LOST),
    'the check of the parameters is off': (
        'checks/c/clang_tidy.py', 'readability-non-const-parameter', '-readability-non-const-parameter', WRITABLE),
    'nobody names a source that is not read': (
        'checks/c/clang_tidy.py', 'if path not in read and', 'if path not in read and False and', UNREAD)}
READ = re.compile(r'^(src/\S+?):(\d+): clang-analyzer-core\.\S+ .*null pointer', re.M)
POINTED = re.compile(r'^(src/\S+?):(\d+): readability-non-const-parameter ', re.M)


def lines_with(text, words):
    return [str(at) for at, line in enumerate(text.split('\n'), 1) if words in line]


def source_of(draw, name, wrong):
    text = START % (name, draw.below(90))
    for target, macros in MACROS.items():
        text += READER % (macros, 5 + draw.below(90), 'nullptr' if target in wrong else '&SOME[1]')
    return text + MAIN


def holds(draw, world):
    files, artifacts, reads, writable = {}, [], set(), set()
    targets = draw.order(list(MACROS))
    for language, ending in ENDINGS.items():
        name, wrong = draw.word(), targets[:3] if language == 'c' else targets[1:]
        path, text = 'src/%s/%s.%s' % (name, name, ending), source_of(draw, name, wrong)
        files.update({path: text, 'data/%s.h' % name: '#pragma once\n\n#define MADE %d\n' % draw.below(99)})
        artifacts += [
            {'name': name + '_made.h', 'kind': 'file', 'sources': ['data/%s.h' % name]},
            {'name': name, 'kind': 'program', 'sources': [path], 'include': ['{out}'],
             'inputs': ['{out}/%s_made.h' % name]}]
        reads |= {(path, line) for line, target in zip(lines_with(text, 'return (values[0]);'), MACROS)
                  if target in wrong}
        writable |= {(path, line) for line in lines_with(text, 'int second_of(int *values)')}
    ending, unread = draw.pick(list(ENDINGS.values())), {}
    for kind, why in APART.items():
        name = draw.word()
        unread['src/%s/%s.%s' % (name, name, ending)] = why % name if '%' in why else why
        artifacts += [{'name': name, 'kind': kind, 'sources': ['src/%s/*' % name]}] if kind != 'alone' else []
    files.update(dict.fromkeys(unread, 'static int unread;\n'))
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts}) + KINDS
    said = world.checked(world.folder('project', Project(draw.word(), (), tuple(files.items()))), 'clang_tidy')
    told, tail = set(READ.findall(said.text)), said.text[-3000:]
    claim(reads <= told, '%s: %s: %s' % (LOST, sorted(reads - told), tail))
    claim(told <= reads, '%s: %s: %s' % (GOOD_CODE, sorted(told - reads), tail))
    claim(writable <= set(POINTED.findall(said.text)), '%s: %s: %s' % (WRITABLE, sorted(writable), tail))
    lines = ['%s: not read: %s' % row for row in unread.items()]
    claim(set(lines) == {line for line in said.lines() if ': not read: ' in line}, '%s: %s: %s' % (UNREAD, lines, tail))
    claim(said.status, '%s: the run is green: %s' % (STATUS, tail))
    return repr((sorted(files.items()), targets))

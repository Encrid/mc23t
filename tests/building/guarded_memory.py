# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""guarded_memory: a write past the end of an array ends the program on each
target.

The rule builds a program and a library that fill an array of a drawn size. The
number of bytes comes from the command, so the compiler cannot know it. A fill
that fits must end well. One that is too long must stop the process before the
function returns.

STOPS     The status of a process that the guard of the stack ends.
GUARD     Windows gives each process a new guard, but only if the binary has the
          table for it. So 2 runs must have 2 values.
NONE      Other systems than Linux have no sanitizer, and must say so. On Linux:
          sanitized_memory.
LOADER    Loads the library and calls it.
"""
import re
import subprocess
import sys

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

WINDOWS = sys.platform == 'win32'
STOPS = 0xC0000602 if WINDOWS else -6
PAST, SAME = 'a write past an array does not end the process', 'the guard of the stack is the same in 2 runs'
NONE, FAILS = 'a run with sanitizers that are not there is silent', 'a good fill fails'
CLAIMS = PAST, SAME, NONE, FAILS
FAULTS = {
    'no function has a guard': (
        'toolchain.toml', '"-fno-sanitize=undefined", "-fstack-protector-strong", ', '"-fno-sanitize=undefined", ',
        PAST)}
FAULTS |= {
    'a build with no sanitizer is silent': (
        'building/sanitizers.py', "die('--sanitize: the tools have no sanitizer for %s' % target)", "return ''",
        NONE),
    'Windows does not fill the guard': (
        'building/runtime/windows_guard.c', 'WINDOWS_GUARD = 0x2b992ddfa232u', 'WINDOWS_GUARD = 0x2b992ddfa233u', SAME)
} if WINDOWS else {}
HEADER = '''#ifndef FILLED_H
#define FILLED_H

#ifdef _WIN32
#define SHARED [[gnu::dllexport]]
#else
#define SHARED [[gnu::visibility("default")]]
#endif

#ifdef __cplusplus
extern "C" {
#endif

SHARED int filled(int count);

#ifdef __cplusplus
}
#endif

#endif
'''
FILLED = '''#include "filled.h"

static void fill(volatile char *text, int count)
{
    for (int i = 0; i < count; i++)
        text[i] = 'x';
}

int filled(int count)
{
    void (*volatile call)(volatile char *text, int count) = fill;
    volatile char text[%d];

    call(text, count);
    return (text[0]);
}
'''
MAIN = '''#include "filled.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#ifdef _WIN32
extern const volatile uintptr_t GUARD_NOW __asm__("__stack_chk_guard");
#else
static const uintptr_t GUARD_NOW = 0;
#endif

int main(int count, char **words)
{
    const uintmax_t guard = GUARD_NOW;

    if (count < 2)
        return (1);
    if (printf("before %jx\\n", guard) < 0 || fflush(stdout))
        return (1);
    return (printf("after %d\\n", filled(atoi(words[1]))) < 0);
}
'''
LOADER = '''import ctypes, sys
library = ctypes.CDLL(sys.argv[1])
print('before', flush=True)
print('after %d' % library.filled(int(sys.argv[2])))
'''
NAMES = ('program_c', 'program_cxx', 'library_c', 'library_cxx')
ENDINGS = {'c': 'c', 'cxx': 'cpp'}


def project_of(draw, size):
    files, artifacts = {'src/filled/filled.h': HEADER}, []
    for name in NAMES:
        kind, _, language = name.partition('_')
        paths = {'src/%s/%s.%s' % (name, name, ENDINGS[language]): FILLED % size}
        if kind == 'program':
            paths['src/%s/%s_main.%s' % (name, name, ENDINGS[language])] = MAIN
        files.update(paths)
        artifacts.append({'name': name, 'kind': kind, 'sources': list(paths), 'include': ['src/filled']})
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts})
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n'
    return Project(draw.word(), (), tuple(files.items()))


def ran(argv):
    done = subprocess.run(argv, capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    return done.returncode, done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def holds(draw, world):
    size, counts = 16 * (1 + draw.below(8)), []
    root = world.folder('project', project_of(draw, size))
    world.need_good(root, 'build')
    folder = next(path.parent for path in (root / 'build').glob('*/scratch/program_c*') if path.suffix in ('', '.exe'))
    guards = {}
    for name in NAMES:
        path = next(path for path in folder.glob(name + '*') if path.suffix in ('', '.exe', '.dll', '.so'))
        start = [str(path)] if name.startswith('program') else [sys.executable, '-c', LOADER, str(path)]
        for count in (1 + draw.below(size), size, size + 32 + draw.below(200)):
            status, text = ran([*start, str(count)])
            fits = count <= size
            counts.append(count)
            claim((status == 0) == fits and ('after' in text) == fits and (fits or status == STOPS), (
                '%s: %d bytes in %d of %s ended with %d: %s' % (
                    FAILS if fits else PAST, count, size, name, status, text)))
            guards.setdefault(name, []).extend(re.findall('before ([0-9a-f]+)', text))
    for name in NAMES[:2] if WINDOWS else ():
        claim(len(set(guards[name])) == 3, '%s: %s: %s' % (SAME, name, guards[name]))
    said = world.run(root, 'build', '--sanitize') if WINDOWS else None
    claim(not said or (said.status and 'the tools have no sanitizer for' in said.text), '%s: %s' % (
        NONE, said and said.text))
    return repr((size, counts))

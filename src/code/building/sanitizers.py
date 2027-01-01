# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""sanitizers makes a build with --sanitize use the pinned clang in place of zig,
because zig has no runtime of AddressSanitizer.

clang compiles with the headers of zig, and zig links with the runtime of the
pinned LLVM. So the program has the C library and the C++ library of a build
without --sanitize, and the machine needs no package.

zig makes each object for any address, and clang does so only with -fPIC.
Without it, a shared library cannot take an archive of the project.

The target is that of the machine. `sanitize` of a target holds the flags. It
is empty if the tools have no sanitizer for the target.

RUNTIMES   The archives of LLVM that each program takes whole. A shared library
           takes none, since the program that loads it has them.
CXX        The one for new and delete, and it needs the library of C++.
SYMBOLIZER A report names the file and the line only with this program. The
           runtime finds it by a variable, and never looks for it on the PATH.
sanitizer  What `sanitized` needs. compile_commands runs no command, so it
           gives only the name of the compiler.
"""
from building.c.zig_headers import system_of
from core.report import die
from fetching.pins import pinned

UNSANITIZED = ('-fno-sanitize=undefined', '-fsanitize=undefined')
SYMBOLIZER = 'ASAN_SYMBOLIZER_PATH'
RUNTIMES, CXX = ('asan-preinit', 'asan_static', 'asan'), 'asan_cxx'
LINKED = ('-Wl,--no-whole-archive', '-Wl,--export-dynamic', '-lunwind', '-lm', '-ldl', '-lpthread', '-lrt')


def sanitizer(config, home, values):
    target = values['target']
    if not config['targets'][target]['sanitize']:
        die('--sanitize: the tools have no sanitizer for %s' % target)
    if home != target:
        die('--sanitize builds for the target of this machine only, and that is %s' % (home or 'no target'))
    clang = pinned(config, 'llvm').with_suffix('')
    form = 'lib/clang/*/lib/%s-unknown-linux-gnu' % target.partition('-')[0]
    folder = next(clang.parents[1].glob(form), None) or die('%s has no %s' % (clang.parents[1], form))
    return {'clang': clang.as_posix(), 'clang_runtime': folder.as_posix(),
            'program_environment': {SYMBOLIZER: (clang.parent / 'llvm-symbolizer').as_posix()},
            'clang_headers': {driver: system_of(values['zig'], driver, values['triple']) for driver in ('cc', 'c++')}}


def by_clang(argv, values):
    kept, skip = [values['clang'] + ('++' if argv[1] == 'c++' else '')], False
    for word in argv[2:]:
        if skip:
            skip = False
        elif word == '-target':
            skip = True
        elif not word.startswith('-mcpu=') and word not in UNSANITIZED:
            kept.append(word)
    return [*kept, '-fPIC'] + values.get('clang_headers', {}).get(argv[1], []) + values['sanitize']


def by_zig(argv, values):
    kept = [word for word in argv if word not in UNSANITIZED]
    if '-shared' in argv or 'clang_runtime' not in values:
        return kept
    names = [*RUNTIMES, *([CXX] if '-lc++' in argv else [])]
    return [*kept, '-Wl,--whole-archive', *('%s/libclang_rt.%s.a' % (values['clang_runtime'], name) for name in names),
            *LINKED]


def sanitized(argv, values):
    if not values.get('clang') or len(argv) < 2 or argv[0] != values['zig'] or argv[1] not in ('cc', 'c++'):
        return argv
    return by_clang(argv, values) if '-c' in argv else by_zig(argv, values)

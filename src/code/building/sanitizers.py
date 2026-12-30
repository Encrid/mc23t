# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""sanitizers makes a build with --sanitize use the pinned clang in place of zig,
because zig has no runtime of AddressSanitizer.

That build links with the C library of the machine, so it is only for the
target of the machine. `sanitize` of the target holds the flags. It is empty if
the tools have no sanitizer for the target.
"""
from core.report import die
from fetching.pins import pinned

UNSANITIZED = ('-fno-sanitize=undefined', '-fsanitize=undefined')


def sanitizer(config, home, target):
    if not config['targets'][target]['sanitize']:
        die('--sanitize: the tools have no sanitizer for %s' % target)
    if home != target:
        die('--sanitize builds for the target of this machine only, and that is %s' % (home or 'no target'))
    return pinned(config, 'llvm').with_suffix('').as_posix()


def sanitized(argv, values):
    if not values.get('clang') or len(argv) < 2 or argv[0] != values['zig'] or argv[1] not in ('cc', 'c++'):
        return argv
    kept, skip = [values['clang'] + ('++' if argv[1] == 'c++' else '')], False
    for word in argv[2:]:
        if skip:
            skip = False
        elif word == '-target':
            skip = True
        elif not word.startswith('-mcpu=') and word not in UNSANITIZED:
            kept.append(word)
    return kept + values['sanitize']

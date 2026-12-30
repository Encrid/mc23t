# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""sanitizers makes a build with --sanitize use the pinned clang in place of zig,
because zig has no runtime of AddressSanitizer.

That build links with the C library of the machine, so it is only for the
target SANITIZED on a machine of the same target.
"""
from core.report import die
from fetching import fetch

SANITIZED = 'x86_64-linux-gnu'
SANITIZERS = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
UNSANITIZED = ('-fno-sanitize=undefined', '-fsanitize=undefined')


def sanitizer(config, home, target):
    if home != SANITIZED or target != SANITIZED:
        die('--sanitize builds for %s on a machine of %s only' % (SANITIZED, SANITIZED))
    folder = fetch.llvm_found(config['llvm']) or die('LLVM %s is not fetched: run fetch --llvm'
                                                     % config['llvm']['version'])
    return folder + '/clang'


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
    return kept + SANITIZERS

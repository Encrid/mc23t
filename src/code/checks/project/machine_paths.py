# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""machine_paths refuses a path of 1 machine in each file.

It tells other readers nothing, and it can tell them the name of a user.

DRIVE  2 names must follow a backslash. Else an escape such as `:\n` would look
       like a path.
ROOTS  A part of an address of the web is no path, so the character before it
       decides.
SHARE  A string of code writes 2 backslashes for 1, and a string in a string
       writes 4. A dot before the backslashes makes it no share: the name of a
       pipe of Windows and a relative path have one.
"""
import re

from core.arguments import arguments
from core.file_classes import classes
from core.report import report

NAME = r'[A-Za-z0-9._~-]'
FLAGS = '(?<=-[IL])|(?<=-isystem)|(?<=-iquote)|(?<=-idirafter)|'
DRIVE = r'(?:' + FLAGS + r'(?<![A-Za-z0-9_%]))[A-Za-z]:(?:/(?=' + NAME + r')|(?:\\{4}|\\{2}|\\)(?=' + NAME + '{2}))'
ROOTS = r'(?<![A-Za-z0-9_.~#\]:}])/(?:home|Users|root|var/folders|mnt/[a-z])/(?=' + NAME + ')'
BASH = r'(?<![A-Za-z0-9_.~#\]:/-])/[a-z]/(?:Users|Windows|Program Files|Work|Projects)/'
HOST = r'wsl\$|wsl\.localhost|[A-Za-z][A-Za-z0-9-]+(?:\\{2}|\\)(?=' + NAME + '{2})'
SHARE = r'(?<![\\A-Za-z0-9.])(?:\\{4}|\\{2})(?:' + HOST + ')'
MACHINE = re.compile('|'.join((DRIVE, ROOTS, BASH, SHARE)))


def path_faults(path, data):
    if b'\0' in data:
        return []
    text = data.decode('utf-8', 'replace')
    return [(path, text.count('\n', 0, m.start()) + 1, 'a path of a machine: %s' % m.group().strip())
            for m in MACHINE.finditer(text)]


def main():
    root = arguments().root
    paths = list(classes(root))
    found = sorted(fault for path in paths for fault in path_faults(path, (root / path).read_bytes()))
    report(['%s:%d: %s' % fault for fault in found], len(paths))

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import sys
from pathlib import Path

if os.name == 'nt':
    import msvcrt
else:
    import fcntl

LOCK = msvcrt if os.name == 'nt' else fcntl


def reader(place):
    with open(place, encoding='utf-8') as opened:
        return opened.read() + Path(place).name


def main():
    return reader(sys.argv[1])

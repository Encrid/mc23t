# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""arguments reads the options that all tools share, and those of 1 tool.

part    --tag adds the part of the tag, so a release acts on that part only.
valued  Each option with a value, as a name, or as a name, a type and an
        action.
flags   Each option with no value.
"""
import argparse
import sys
from pathlib import Path

from core.folders import start_root
from core.git import TAG
from core.report import die


def arguments(*valued, **flags):
    ap = argparse.ArgumentParser(prog=Path(sys.argv[0]).name)
    ap.add_argument('--root', type=Path, default=start_root())
    ap.add_argument('--target')
    ap.add_argument('--part', action='append')
    ap.add_argument('--group', action='append')
    ap.add_argument('--tag')
    ap.add_argument('--debug', action='store_true')
    ap.add_argument('--sanitize', action='store_true')
    ap.add_argument('--out', type=Path)
    ap.add_argument('--set', action='append', default=[], metavar='NAME=VALUE')
    for option in valued:
        name, kind, *how = option if isinstance(option, tuple) else (option, str)
        ap.add_argument(name, type=kind, action=how[0] if how else 'store')
    for name, flag in flags.items():
        ap.add_argument(flag, dest=name, action='store_true')
    args = ap.parse_args()
    args.root = args.root.resolve()
    args.debug = args.debug or args.sanitize
    tag = args.tag and (TAG.fullmatch(args.tag) or die('the tag %s is not v<major>.<minor>.<patch> or '
                                                       '<part>-v<major>.<minor>.<patch>' % args.tag))
    if tag and tag.group(1):
        args.part = (args.part or []) + [tag.group(1)]
    return args

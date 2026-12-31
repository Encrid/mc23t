# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""arguments reads the options that all tools share, and those of 1 tool.

part    --tag adds the part of the tag, so a release acts on that part only.
valued  Each option with a value, as a name, or as a name, a type and an
        action.
flags   Each option with no value.
read_options
        A row has the name of the option and its form. With `some`, a word that
        no row names is right.
"""
import argparse
import sys
from pathlib import Path

from core.folders import start_root
from core.git import TAG
from core.report import die


ALWAYS = (
    ('--target', {}), ('--part', {'action': 'append'}), ('--group', {'action': 'append'}), ('--tag', {}),
    ('--debug', {'action': 'store_true'}), ('--sanitize', {'action': 'store_true'}), ('--out', {'type': Path}),
    ('--set', {'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}))


def read_options(rows, given=None, some=False, **how):
    parser = argparse.ArgumentParser(**how)
    names = [parser.add_argument(name, **form).dest for name, form in rows]
    read = parser.parse_known_args(given)[0] if some else parser.parse_args(given)
    return argparse.Namespace(**{name: getattr(read, name) for name in names})


def arguments(*valued, **flags):
    rows = [('--root', {'type': Path, 'default': start_root()}), *ALWAYS]
    for option in valued:
        name, kind, *how = option if isinstance(option, tuple) else (option, str)
        rows.append((name, {'type': kind, 'action': how[0] if how else 'store'}))
    rows += [(flag, {'dest': name, 'action': 'store_true'}) for name, flag in flags.items()]
    args = read_options(rows, prog=Path(sys.argv[0]).name)
    args.root = args.root.resolve()
    args.debug = args.debug or args.sanitize
    tag = args.tag and (TAG.fullmatch(args.tag) or die('the tag %s is not v<major>.<minor>.<patch> or '
                                                       '<part>-v<major>.<minor>.<patch>' % args.tag))
    if tag and tag.group(1):
        args.part = (args.part or []) + [tag.group(1)]
    return args

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""arguments reads the options of a tool.

SHARED  The options that mean the same in each tool. A tool names those that it
        uses, and it refuses each other one. Else a person gets the answer for
        this machine, and takes it for the one of --target.
OF_BUILD
        What build_setup reads, so what each tool that uses it takes.
HANDED  The words that check got for all its checks. Each check takes those
        that it names. TAKEN has these names, so check can refuse a word that
        no check used. A tool that stops at its options has used none.
valued  Each option with a value, as a name, or as a name, a type and an
        action. Or the name of a shared one. An empty value, as of a variable
        of a shell that nobody set, means nothing, so it is refused.
flags   Each option with no value.
arguments
        A wrong target or variable stops the tool before its work, also if the
        tool would not need it this time.
mode_in An option can choose what the tool does, and so what else it takes.
read_options
        A row has the name of the option and its form. With `some`, a word that
        no row names is right.
"""
import argparse
import sys
from pathlib import Path

from core.folders import start_root
from core.report import die
from core.settings import config_of
from core.variables import need_stated


def not_empty(text):
    if not text:
        raise argparse.ArgumentTypeError('its value is empty')
    return text


def folder(text):
    return Path(not_empty(text))


def count(text):
    if not (text.isascii() and text.isdecimal() and int(text)):
        raise argparse.ArgumentTypeError('%s is no count of 1 or more' % text)
    return int(text)


SHARED = {
    '--target': {'type': not_empty}, '--part': {'type': not_empty, 'action': 'append'},
    '--debug': {'action': 'store_true'}, '--sanitize': {'action': 'store_true'}, '--out': {'type': folder},
    '--set': {'type': not_empty, 'action': 'append', 'default': [], 'metavar': 'NAME=VALUE'}}
OF_BUILD, FOR_CHECKS = tuple(SHARED), ('--target', '--set')
HANDED, TAKEN, TELLS, KINDS = [], set(), '; it takes ', {str: not_empty, int: count}


def read_options(rows, given=None, some=False, **how):
    parser = argparse.ArgumentParser(allow_abbrev=False, **how)
    names = [parser.add_argument(name, **form).dest for name, form in rows]
    parser.error = lambda why: die(why + TELLS + ' '.join(name for name, _ in rows))
    read = parser.parse_known_args(given)[0] if some else parser.parse_args(given)
    return argparse.Namespace(**{name: getattr(read, name) for name in names})


def root_row():
    return '--root', {'type': folder, 'default': start_root()}


def hand_on(args):
    HANDED[:] = ['--target=' + one for one in (args.target,) if one] + ['--set=' + one for one in args.set]


def mode_in(modes):
    stated = {word.partition('=')[0] for word in sys.argv[1:]}
    return next((mode for mode in modes if mode in stated), '')


def arguments(*valued, **flags):
    rows = [root_row()]
    for option in valued:
        name, kind, *how = option if isinstance(option, tuple) else (option, str)
        rows.append((name, SHARED.get(name, {'type': KINDS[kind], 'action': how[0] if how else 'store'})))
    rows += [(flag, {'dest': name, 'action': 'store_true'}) for name, flag in flags.items()]
    handed = [word for word in HANDED if word.partition('=')[0] in dict(rows)]
    read = read_options(rows, [*handed, *sys.argv[1:]], prog=Path(sys.argv[0]).name)
    TAKEN.update(word.partition('=')[0] for word in handed)
    args = argparse.Namespace(**{**vars(read_options(SHARED.items(), [])), **vars(read)})
    args.root = args.root.resolve()
    args.debug = args.debug or args.sanitize
    if args.target or args.set:
        need_stated(config_of(args.root, getattr(args, 'toolchain', False)), args)
    return args

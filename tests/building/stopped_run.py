# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stopped_run: a command that is stopped in the middle leaves nothing that
makes the next run wrong.

The rule runs each command on a project, and sees which kinds of files it
writes. In a second folder, it stops the same command some times, each time in
the middle of a write, and the first kinds come first. The next whole run must
pass, and must give the same files and bytes as in the first
folder.

COMMANDS  In the order in which a person runs them.
CHECKS    The check of a language. Each seed has a program for it. The check stops
          1 time in each folder that it writes to.
OWN       The reader is in the store of all projects. So each folder adds a rule
          with a text that no run had, and gets a reader of its own. The rule
          removes the ones of its last run, and after LEFT seconds each one
          that a stop left with no list.
aimed     A planted fault stops only the command that its claim names.
KEPT      A list that each run reads again, and a file of the reader of C#. A
          stop in the middle of each one is in each seed. The other stop of a command is drawn, and so is the command
          after `build`. All stops of a project would take minutes.
"""
import contextlib
import time
from pathlib import Path

from core.files import sha256
from core.own_writes import cleared
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project

WORKS, STAYS = '%s works after a stop', 'a stop changes no file'
FAULTS = {
    'a kept file is written in its place': (
        'core/files.py', "        text_written(part, text, '\\n')\n",
        "        text_written(part, text, '\\n')\n        path.write_text(text, encoding='utf-8')\n",
        'JSONDecodeError: ', WORKS % 'build'),
    'the reader of C# is made in its place': ('syntax/csharp/csharp_program.py', '''\
        fresh = own_name(folder)
        try:
            compile_program(argv, sources, text, fresh, values)
            held.sure()
            put_whole(fresh, folder, folder.is_dir)
''', '''\
        fresh = folder / 'none'
        try:
            compile_program(argv, sources, text, folder, values)
''', WORKS % 'csharp_style')}
COMMANDS = (('build',), ('test',), ('data_rows',), ('test', '--break'), ('test', '--branches', '--leaks'), ('pack',))
CHECKS = {'csharp': ('csharp_style',)}
LEFT, KEPT = 3600, ('out_files.json', 'given.rsp')
OWN = 'tools/rules/Own.cs', '''using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Own
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( node.RawKind < 0 )
		{
			report.Add( "R1 a node has no kind: %s", node );
		}
	}
}
'''
CLAIMS = (*dict.fromkeys(WORKS % words[0] for words in (*COMMANDS, *CHECKS.values())), STAYS)
STOPPER = (Path(__file__).resolve().parents[1] / 'projects' / 'stopper.py').as_posix()


def with_reader(world, name, project):
    root, own = world.place / name, '%s %d' % (world.place / name, time.time_ns())
    for made in (world.tools.store / 'csharp_program').glob('*'):
        with contextlib.suppress(OSError):
            given = ''.join(path.read_text(encoding='utf-8') for path in made.glob('given.rsp'))
            if str(root / OWN[0]) in given if given else time.time() - made.stat().st_mtime > LEFT:
                cleared(made)
    return world.folder(name, project.changed(more=(
        (OWN[0], OWN[1] % sha256(own.encode())[:16]),
        ('.toolchain/config/csharp.toml', '[csharp]\nrules = ["%s"]\n' % OWN[0]))))


def one_of_each_folder(draw, kinds):
    return list({kind.rpartition('/')[0]: kind for kind in draw.order(kinds)}.values())


def holds(draw, world):
    more = draw.pick(one for one in LANGUAGES if one not in CHECKS)
    project = draw_project(draw, len(CHECKS) + 1, (*CHECKS, more))
    whole, root, stops, found = with_reader(world, 'whole', project), with_reader(world, 'stopped', project), [], []
    record = world.place / 'writes.txt'
    checks = [CHECKS[one.language] for one in project.programs if one.language in CHECKS]
    commands = [*checks, COMMANDS[0], draw.pick(COMMANDS[1:])]
    for words in [one for one in commands if world.aimed in ('', STAYS, WORKS % one[0])]:
        world.need_good(whole, *words, hook=(STOPPER, record, 'none'))
        kinds = list(dict.fromkeys(record.read_text(encoding='utf-8').splitlines()))
        chosen = {kind for kind in kinds if any(name in kind for name in KEPT)}
        chosen |= {*one_of_each_folder(draw, kinds)} if words in checks else {draw.pick(kinds)}
        for kind in sorted(chosen, key=kinds.index):
            said = world.run(root, *words, hook=(STOPPER, record, kind))
            stops += ['%s in %s' % (words[0], kind)] if said.status == 86 else []
        said = world.run(root, *words)
        if said.status:
            found.append('%s: after %s, it ended with %d: %s' % (
                WORKS % words[0], ', '.join(stops[-len(chosen):]), said.status, said.text[-300:]))
    old, new = world.outputs(whole), world.outputs(root)
    differ = sorted(name for name in {*old, *new} if old.get(name) != new.get(name))
    if differ:
        found.append('%s: after %s, these differ: %s' % (STAYS, ', '.join(stops), ' '.join(differ)))
    claim(not found, *found)
    return repr(stops) + repr(sorted(old))

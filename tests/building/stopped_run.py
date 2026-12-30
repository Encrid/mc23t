# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stopped_run: a command that is stopped in the middle leaves nothing that
makes the next run wrong.

The rule runs each command on a project, and sees which kinds of files it
writes. In a second folder, it stops the same command some times, each time in
the middle of a write of a drawn kind, and the first kinds come first. The next
whole run must pass, and must give the same files and bytes as in the first
folder.

COMMANDS  In the order in which a person runs them.
CHECKS    The check that runs for each project with the language.
TURNS     So many of the other commands for each project.
STOPS     So many for each command. A check stops 1 time in each folder that it
          writes to, so it always stops while it makes its reader. A project with all stops takes minutes, so
          the seeds share them.
"""
from pathlib import Path

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import draw_project

FAULTS = {
    'a kept file is written in its place': (
        'core/files.py', "part = path.with_name(path.name + '.part')", 'part = path', ' ended with 1'),
    'the reader of C# is made in its place': ('syntax/csharp/csharp_program.py', '''\
        with tempfile.TemporaryDirectory(dir=folder.parent) as fresh:
            compile_program(argv, sources, text, Path(fresh) / 'made', values)
            try:
                os.rename(Path(fresh) / 'made', folder)
            except OSError:
                if not (folder / 'csharp_program.dll').is_file():
                    raise
''', '''\
        compile_program(argv, sources, text, folder, values)
''', 'csharp_style ended with 1')}
COMMANDS = (('build',), ('test',), ('data_rows',), ('test', '--break'), ('test', '--branches', '--leaks'), ('pack',))
CHECKS = {'csharp': ('csharp_style',)}
TURNS, STOPS = 2, 1
STOPPER = (Path(__file__).resolve().parents[1] / 'projects' / 'stopper.py').as_posix()


def one_of_each_folder(draw, kinds):
    return list({kind.rpartition('/')[0]: kind for kind in draw.order(kinds)}.values())


def holds(draw, world):
    project = draw_project(draw, languages=draw.some(LANGUAGES, 1)[:2])
    whole, root, stops, found = world.folder('whole', project), world.folder('stopped', project), [], []
    record = world.place / 'writes.txt'
    checks = [CHECKS[one.language] for one in project.programs if one.language in CHECKS]
    for words in checks + sorted(draw.order(COMMANDS)[:TURNS], key=COMMANDS.index):
        world.good(whole, *words, hook=(STOPPER, record, 'none'))
        kinds = list(dict.fromkeys(record.read_text(encoding='utf-8').splitlines()))
        chosen = one_of_each_folder(draw, kinds) if words in checks else draw.order(kinds)[:STOPS]
        for kind in sorted(chosen, key=kinds.index):
            said = world.run(root, *words, hook=(STOPPER, record, kind))
            stops += ['%s in %s' % (words[0], kind)] if said.status == 86 else []
        said = world.run(root, *words)
        if said.status:
            found.append('after %s, %s ended with %d: %s' % (
                ', '.join(stops[-len(chosen):]), ' '.join(words), said.status, said.text[-300:]))
    old, new = world.outputs(whole), world.outputs(root)
    differ = sorted(name for name in {*old, *new} if old.get(name) != new.get(name))
    found += ['after %s, these files differ: %s' % (', '.join(stops), ' '.join(differ))] if differ else []
    claim(not found, '\n'.join(found))
    return repr(stops) + repr(sorted(old))

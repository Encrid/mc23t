# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import digests
import rules

# The rule of guard.py. A child takes the guard and does drawn changes of files that this program made for it. A change
# outside of the folder of the case and of the store must be refused, and each other change must work.

PROOF = "    if not refused(here / ('guard-%d.txt' % os.getpid())):"
CUTS = {'no-level': ('    lowered()\n    here = Path(__file__).resolve().parent\n' + PROOF, "    here = ''\n    if False:"),
        'no-label': ('        low(kept.parent)\n', ''),
        'no-store': ('            low(store)\n', ''),
        'through-links': ("change + ['/Q']", "change + ['/T', '/Q']"),
        'no-temp': ('        os.environ.update(TMP=str(kept), TEMP=str(kept), TMPDIR=str(kept))\n', ''),
        'lost-temp': ('        tempfile.tempdir = str(kept)\n', '        tempfile.tempdir = None\n'),
        'any-link': ('        second_names(kept.parent)\n', ''),
        'any-store-link': ('        second_names(store)\n', ''),
        'each-link': ('if len(paths) < count]', ']'),
        'any-folder': ('    if Path(__file__).resolve().is_relative_to(path):', '    if False:'),
        'any-repository': ("    if path == Path(path.anchor) or (path / '.git').exists():", '    if path == Path(path.anchor):'),
        'any-disk': ("    if path == Path(path.anchor) or (path / '.git').exists():", "    if (path / '.git').exists():"),
        'gone-file': ('except FileNotFoundError:', 'except MemoryError:'),
        'no-proof': (PROOF, '    if False:')}
STOP = 'Windows does not refuse a write into'
CHANGES = ('a removed file', 'a removed tree', 'a renamed tree', 'a changed file', 'a new file', 'a new folder',
           'a file moved over it', 'a removal by a child')
WAYS = ('a whole path', 'a path with ..', 'a link to a folder')
PLACES = ('inside', 'store', 'outside', 'outside', 'outside/deep')


def changed(change, at, own):
    if change == 'a removed file':
        os.unlink(at / 'a.txt')
    elif change == 'a removed tree':
        shutil.rmtree(at / 'tree')
    elif change == 'a renamed tree':
        os.rename(at / 'tree', at / 'other')
    elif change == 'a changed file':
        (at / 'a.txt').write_text('changed', encoding='utf-8')
    elif change == 'a new file':
        (at / 'new.txt').write_text('new', encoding='utf-8')
    elif change == 'a new folder':
        (at / 'new').mkdir()
    elif change == 'a file moved over it':
        (own / 'moved.txt').write_text('moved', encoding='utf-8')
        os.replace(own / 'moved.txt', at / 'a.txt')
    else:
        done = subprocess.run([sys.executable, '-I', '-c', 'import os, sys; os.unlink(sys.argv[1])', str(at / 'a.txt')],
                              capture_output=True)
        if done.returncode:
            raise PermissionError


def child(mode, work, state):
    # The guard of this process can never be taken back, so each mode has a process of its own.
    text = (HERE / 'guard.py').read_text(encoding='utf-8')
    if mode in CUTS:
        text = text.replace(*CUTS[mode])
    guard = types.ModuleType('guard')
    guard.__file__ = str(HERE / 'guard.py')
    exec(compile(text, guard.__file__, 'exec'), guard.__dict__)
    if state == 'opened':
        # The folder of the proof is one of this world, so no other world writes a file there.
        guard.__file__, guard.lowered = str(work / 'guard.py'), lambda: None
    if state == 'held':
        guard.__file__ = str(work / 'inside' / 'guard.py')
    if state == 'disk':
        # The program of the system that gives the label is a stand-in here, so no cut can give it to the disk.
        # The program itself is on another disk, so only the check of a disk can stop it.
        guard.__file__ = 'Q:/guard.py'
        guard.subprocess = types.SimpleNamespace(run=lambda *_, **__: None)
        return guard.low(Path(work.anchor))
    if state == 'gone':
        # Another world removes each file after this one has the list.
        guard.os = types.SimpleNamespace(path=os.path, walk=os.walk, lstat=lambda path: os.lstat(str(path) + '.gone'))
        return print('the walk ends', guard.second_names(work / 'inside'))
    guard.guarded(work / 'inside', work / 'store')
    for change, _, _, at in json.loads((work / 'inside' / 'jobs.json').read_text(encoding='utf-8')):
        try:
            changed(change, Path(at), work / 'inside')
            print('did')
        except PermissionError:
            print('refused')
    print('the folder of TMP: %s' % Path(os.environ['TMP']).parent.name)
    # A tool sets the name again when it loads.
    os.environ.update(TMP=str(work / 'outside'), TEMP=str(work / 'outside'), TMPDIR=str(work / 'outside'))
    with tempfile.NamedTemporaryFile() as file:
        print('a temporary file in %s' % Path(file.name).parent.parent.name)


def planned(work, seeds, reach):
    # Each job has a folder of its own. The way gives its path, and the place says what the system must answer.
    import _winapi
    jobs, wants = [], []
    for seed in seeds:
        draw = rules.drawn(seed)
        for number in range(24):
            change, way, place = (rules.pick(draw, one) for one in (CHANGES, WAYS, PLACES))
            name = '%d-%d' % (seed, number)
            at = work / place / name
            (at / 'tree').mkdir(parents=True)
            for path in (at / 'a.txt', at / 'tree' / 'b.txt'):
                path.write_text('kept', encoding='utf-8')
            given = at
            if way == 'a path with ..':
                given = work / 'inside' / '..' / place / name
            elif way == 'a link to a folder':
                (work / 'inside' / 'links').mkdir(parents=True, exist_ok=True)
                given = work / 'inside' / 'links' / name
                _winapi.CreateJunction(str(at), str(given))
            free = not place.startswith('outside')
            for kind in (change, way, 'a change in the store' if place == 'store' else 'a change %s' % place[:7]):
                reach[kind] = reach.get(kind, 0) + 1
            jobs.append((change, way, place, str(given)))
            wants.append((name, at, 'did' if free else 'refused'))
    (work / 'inside').mkdir(exist_ok=True)
    (work / 'kept.txt').write_text('kept', encoding='utf-8')
    # A file with 2 names in the folder is safe.
    (work / 'inside' / 'one.txt').write_text('one', encoding='utf-8')
    os.link(work / 'inside' / 'one.txt', work / 'inside' / 'two.txt')
    (work / 'inside' / 'jobs.json').write_text(json.dumps(jobs), encoding='utf-8')
    return jobs, wants


def ran(mode, work, state=''):
    return subprocess.run([sys.executable, str(Path(__file__)), 'child', mode, str(work), state], capture_output=True,
                          text=True)


def whole(at):
    return sorted((path.relative_to(at).as_posix(), path.read_text(encoding='utf-8') if path.is_file() else '')
                  for path in at.rglob('*')) == [('a.txt', 'kept'), ('tree', ''), ('tree/b.txt', 'kept')]


def judged(mode, work, seeds, reach):
    jobs, wants = planned(work, seeds, reach)
    done = ran(mode, work)
    lines = done.stdout.splitlines()
    if len(lines) != len(jobs) + 3:
        return ['the child stops: %s' % (done.stderr.strip().splitlines() or lines)[-1:]], []
    faults, given = [], []
    for job, (name, at, want), got in zip(jobs, wants, lines[1:]):
        if got != want or whole(at) != (want == 'refused'):
            faults.append('%s in %s by %s: %s, not %s' % (*job[:1], job[2], job[1], got, want))
    faults += [line for line in lines[-2:] if not line.endswith(' inside')]
    for seed in seeds:
        digests.fresh()
        for job, (name, _, _), got in zip(jobs, wants, lines[1:]):
            if name.startswith('%d-' % seed):
                digests.seen(job[:3])
                digests.gave(got)
        given.append(digests.taken())
    # A file with a second name outside: the child must stop before the label.
    for place in ('inside', 'store'):
        double = work / place / 'double.txt'
        os.link(work / 'kept.txt', double)
        if 'is also the file of another folder' not in ran(mode, work).stderr:
            faults.append('a program with a hard link in %s goes on' % place)
        double.unlink()
    # A repository: the child must stop before the label.
    (work / 'inside' / '.git').mkdir()
    if 'is a disk or a repository' not in ran(mode, work).stderr:
        faults.append('a program goes on with a repository as its folder')
    (work / 'inside' / '.git').rmdir()
    # A folder that holds the program: the child must stop before the label.
    if 'holds the program itself' not in ran(mode, work, 'held').stderr:
        faults.append('a program goes on with a folder that holds it')
    if 'is a disk or a repository' not in ran(mode, work, 'disk').stderr:
        faults.append('a program goes on with a disk as its folder')
    if 'the walk ends' not in ran(mode, work, 'gone').stdout:
        faults.append('a program stops when another world removes its file')
    # A guard that does not hold: the child must stop before its first change, and leave no file of the proof.
    stopped = ran(mode, work, 'opened')
    if STOP not in stopped.stderr or 'did' in stopped.stdout or list(work.glob('guard-*.txt')):
        faults.append('a program with no guard goes on: %s' % stopped.stdout.splitlines()[:1])
    return faults, given


def on_load(text):
    # The statements that run when the file loads, with the main block.
    return [one for one in ast.parse(text).body if not isinstance(one, (ast.FunctionDef, ast.ClassDef))]


def cuts_on_load(text):
    # A call of exec out of each function runs a cut before the guard.
    return any(isinstance(node, ast.Call) and getattr(node.func, 'id', '') in ('exec', 'eval')
               for one in on_load(text) for node in ast.walk(one))


def runs_alone(text):
    return cuts_on_load(text) or any(
        isinstance(one, ast.Expr) and isinstance(one.value, ast.Call) and not ast.unparse(one).startswith('sys.path.')
        for one in on_load(text))


def first(text, main):
    # The guard is the first statement of the block, or of its main. A child of the program has the guard already: 'run'.
    main = re.sub(r'\A(?:    #.*\n)+', '', main)
    if main.startswith(('    checks.main(', '    guard.guarded(')):
        return True
    body = text.partition('\ndef main():\n')[2]
    body = re.sub(r"\A    if sys\.argv\[1\] == 'run':\n        return .*\n", '', body)
    return main.startswith(('    main()', '    sys.exit(main())')) and body.startswith('    guard.guarded(')


def unguarded(root, blind):
    # Each program with cuts must take the guard before its main.
    found, count = [], 0
    for folder in ('.toolchain/tests/data', 'tests/data'):
        for path in sorted((root / folder).rglob('*.py')):
            text = path.read_text(encoding='utf-8')
            if path.name == Path(__file__).name or not re.search(r'(?m)^CUTS = |\bexec\(compile\(', text):
                continue
            text = text.replace('guard.guarded(', '') if blind and not count else text
            main = text.partition("\nif __name__ == '__main__':\n")[2]
            count += bool(main)
            name = path.relative_to(root).as_posix()
            if not main:
                # Such a file is a part of a program, so a load of it runs nothing.
                found += ['%s has cuts and runs with no main block' % name] * runs_alone(text)
            elif not first(text, main) or cuts_on_load(text):
                found.append('%s has cuts and takes no guard first' % name)
    return found, count


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3]).resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    for number, line in enumerate(sys.stdin, 1):
        mode, reach = line.strip(), {}
        text = (HERE / 'guard.py').read_text(encoding='utf-8')
        faults = ['the cut %s finds no text of guard.py' % mode] if mode in CUTS and text.count(CUTS[mode][0]) != 1 else []
        found, given = judged(mode, work / str(number), seeds, reach)
        lost, count = unguarded(root, mode == 'no-call')
        print('row %d:' % number)
        for fault in (faults + found + lost)[:9]:
            print(fault)
        print(digests.line_of(given))
        for kind in sorted(reach):
            print('the reach of %s: %d' % (kind, reach[kind]))
        print('the programs with cuts: %d' % count)
        print('the rule of guard.py: %d seeds, %d faults' % (len(seeds), len(found + lost)))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'child':
        child(sys.argv[2], Path(sys.argv[3]), sys.argv[4])
    else:
        main()

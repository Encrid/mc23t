# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import itertools
import os
import sys
from pathlib import Path

import runs
from runs import chance, pick, reached

import guard

# A step of a script puts and removes files. A step that test refuses changes no file, and the program is dead by then.

PLACES, NAMES = itertools.count(), ('a.txt', 'b.txt', 'c.txt', 'in/a.txt', 'in/b.txt')
SPELLINGS = ('%s', './%s', 'in/../%s', '{case}/%s')
PUTS, REMOVES = 'the script puts %s, and it %s', 'the script removes %s, and it %s'
LOST, FOLDER = 'does not exist', 'is not a file'
CUTS = {'no-stop': ("    running['watch'].cancel()\n    running['proc'].kill()\n    running['proc'].wait()\n    die(text)",
                    '    die(text)'),
        'no-wait': ("    running['proc'].wait()\n    die(text)", '    die(text)'),
        'no-source': ('            if not source.exists():\n', '            if False:\n'),
        'put-folder': ('            if not source.is_file():\n', '            if False:\n'),
        'no-remove': ('        for path in gone:\n            path.unlink()\n', ''),
        'no-put': ('            renamed(spare, located(path, values))\n', '            pass\n'),
        'no-lost': ('        if whole not in landing and not path.exists():\n', '        if False:\n'),
        'remove-folder': ('        if whole not in landing and not path.is_file():\n', '        if False:\n'),
        'no-landing': ("    landing = {located(path, values).resolve() for path in step.get('put', {})}\n",
                       '    landing = set()\n'),
        'by-spelling': ('gone.setdefault(located(path, values).resolve(), located(path, values))',
                        'gone.setdefault(path, located(path, values))'),
        'late-check': ('        gone = removals_of(running, step, values)\n        for spare, _, source in spares:\n'
                       '            shutil.copy(source, spare)\n        for spare, path, _ in reversed(spares):\n'
                       '            renamed(spare, located(path, values))\n',
                       '        for spare, _, source in spares:\n            shutil.copy(source, spare)\n'
                       '        for spare, path, _ in reversed(spares):\n            renamed(spare, located(path, values))\n'
                       '        gone = removals_of(running, step, values)\n'),
        'no-outputs': ('    return outputs[name] if name in outputs else', '    return')}


class Called:
    # A stand-in of the program and of its watch, which notes each call.
    def __init__(self, calls):
        self.calls = calls

    def __getattr__(self, name):
        return lambda *given, **named: self.calls.append(name)


def drawn_step(draw):
    # there tells what is there: a text for a file, and None for a folder. In some steps, 1 source or 1 remove is wrong.
    wrong = pick(draw, ('', '', '', 'lost', 's0', 'none.txt', 'in/d'))
    there = {name: pick(draw, (None, 'old ' + name, 'old ' + name)) for name in NAMES if chance(draw, 2)}
    there.update({wrong: None} if wrong == 'in/d' else {})
    sources = {'s0': None if wrong == 's0' else 'new 0', 's1': 'new 1', 's2': 'new 2'}
    names = [name for name in NAMES if there.get(name, '') is not None and chance(draw, 2)]
    whole = [name for name in ('made', *sources) if name != wrong]
    put = {pick(draw, SPELLINGS) % name: wrong if wrong in ('lost', 's0') and not at else pick(draw, whole)
           for at, name in enumerate(names)}
    known = names + [name for name in NAMES if there.get(name)] or NAMES
    remove = [pick(draw, SPELLINGS) % pick(draw, known) for _ in range(next(draw) % 4)]
    if wrong in ('none.txt', 'in/d'):
        remove.insert(next(draw) % (len(remove) + 1), pick(draw, SPELLINGS) % wrong)
    return there, sources, put, remove


def plain(path):
    return os.path.normpath(path.replace('{case}/', '')).replace(os.sep, '/')


def expected(there, sources, put, remove, reach):
    # The files after the step, and the text of its refusal.
    given = {**sources, 'made': 'built'}
    for source in put.values():
        if given.get(source) is None:
            reached(reach, 'a put of %s' % ('a folder' if source in given else 'a file that is not there'))
            return there, PUTS % (source, FOLDER if source in given else LOST)
    after = {**there, **{plain(path): given[source] for path, source in put.items()}}
    for path in remove:
        if after.get(plain(path)) is None:
            reached(reach, 'a remove of %s' % ('a folder' if plain(path) in after else 'a file that is not there'))
            if put:
                reached(reach, 'a refused remove beside a put')
            path = Path(path.replace('{case}/', '')).as_posix()
            return there, REMOVES % (path, FOLDER if plain(path) in after else LOST)
    gone = [plain(path) for path in remove]
    new = {plain(path) for path in put} - set(there)
    for kind, holds in (('a put', put), ('a remove', gone), ('a remove of a file that the step puts', new & set(gone)),
                        ('a file with 2 spellings', len(set(gone)) < len(set(remove))),
                        ('a put of an output', 'made' in put.values())):
        if holds:
            reached(reach, kind)
    return {name: text for name, text in after.items() if name not in gone}, None


def written(base, files):
    for name, text in files.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.mkdir() if text is None else path.write_text(text, encoding='utf-8')


def found_in(base):
    return {path.relative_to(base).as_posix(): None if path.is_dir() else path.read_text(encoding='utf-8')
            for path in base.rglob('*') if path.relative_to(base).as_posix() != 'in'}


def tried_step(space, draw, reach):
    base, calls = Path(sys.argv[3]).resolve() / str(next(PLACES)), []
    there, sources, put, remove = drawn_step(draw)
    runs.MADE.append((sorted(there.items()), sorted(sources.items()), put, remove))
    (base / 'in').mkdir(parents=True)
    written(base, {**there, **sources})
    (base.parent / 'outputs').mkdir(exist_ok=True)
    made = base.parent / 'outputs' / 'made.txt'
    made.write_text('built', encoding='utf-8')
    running = {'watch': Called(calls), 'proc': Called(calls)}
    want, stop = expected(there, sources, put, remove, reach)
    values = {'root': base.as_posix(), 'case': base.as_posix()}
    try:
        space['scripted'](running, [{'put': put, 'remove': remove}], {'made': made}, values)
        said = None
    except SystemExit as error:
        said = str(error.code).partition(': ')[2].replace(base.as_posix() + '/', '')
    want, got = {**want, **sources}, found_in(base)
    faults = [] if said == stop else ['the step says %r, not %r' % (said, stop)]
    faults += [] if calls == ['cancel', 'kill', 'wait'] * bool(stop) else ['the calls are %s' % calls]
    lines = [sorted(map(str, files.items())) for files in (got, want)]
    faults += [] if got == want else ['the step leaves %s, not %s' % tuple(lines)]
    return ['put %r, remove %r, there %r: %s' % (put, remove, sorted(there), line) for line in faults]


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    runs.main(CUTS, {'the steps': tried_step})

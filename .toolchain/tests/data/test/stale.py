# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import itertools
import json
import os
import sys
from pathlib import Path

import runs
from runs import chance, pick, reached

import guard

TARGETS = {'x86_64-windows-gnu': ('.exe', '.dll'), 'x86_64-linux-gnu': ('', '.so'), 'aarch64-macos': ('', '.dylib')}
FOLDERS, NAMES = ('', '', 'mods', 'pkg/x', '../beyond'), ('a', 'b', 'c', 'd', 'e', 'f')
PLACES = itertools.count()
CUTS = {'by-list': (' | set(before)', ''),
        'by-pattern': ('for pattern in patterns for path in pattern.parent.glob(pattern.name)', 'for path in ()'),
        'remove-made': ('for path in found - made if', 'for path in found if'),
        'remove-outside': ('path.startswith(inside) and ', ''),
        'top-only': ('patterns.add(build.output_of(config, values, dict(artifact, name=\'*\'))[1])',
                     "patterns.add(Path(values['out']) / build.output_of(config, values, dict(\n"
                     "            artifact, name='*'))[1].name)"),
        'no-variants': ('    for artifact in build.artifacts(config):\n        mine, output = build.output_of(config, '
                        'values, artifact)\n        made |=', "    for artifact in config.get('artifact', []):\n"
                        '        mine, output = build.output_of(config, values, artifact)\n        made |='),
        'no-beside': ("for file in expanded(artifact.get('beside', []), mine)}", 'for file in ()}'),
        'every-name': ("if pattern.name != '*'}", '}'),
        'no-scope': ('every if needed is None else outputs_of(needed, values)[0]', 'every'),
        'scope-patterns': ("outputs_of(whole, values)\n", 'outputs_of(whole if needed is None else needed, values)\n'),
        'one-part': ("outputs_of(whole, values)\n",
                     "outputs_of(dict(whole, artifact=whole['artifact'][:1]), values)\n"),
        'no-list': ("listed.write_text(''.join(path + '\\n' for path in sorted(made))", "listed.write_text(''")}


def toml(value):
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (key, toml(one)) for key, one in value.items())
    return '[%s]' % ', '.join(map(toml, value)) if isinstance(value, list) else json.dumps(value)


def row_of(draw, name):
    row = {'name': name, 'kind': pick(draw, ('program', 'library', 'archive', 'file')), 'folder': pick(draw, FOLDERS),
           'part': pick(draw, ('one', 'two')), 'sources': []}
    if chance(draw, 3):
        row['beside'] = ['lib/%s-side%s' % (name, pick(draw, ('.dll', '.so', '.txt', '')))]
    if chance(draw, 3):
        row['variants'] = [{'name': name + '-v%d' % at} for at in range(1 + next(draw) % 2)]
    return dict(row, target=pick(draw, list(TARGETS))) if chance(draw, 5) else row


def made_by(row, target):
    exe, library = TARGETS[row.get('target', target)]
    ends = {'program': exe, 'library': library, 'archive': '.a', 'file': ''}[row['kind']]
    names = [one['name'] for one in [row] + row.get('variants', [])]
    return {(row['folder'], name + ends) for name in names} | {
        (row['folder'], Path(file).name) for file in row.get('beside', [])}, {(row['folder'], ends)} if ends else set()


def of_all(rows, target):
    pairs = [made_by(row, target) for row in rows]
    return set().union(*(made for made, _ in pairs)), set().union(*(ends for _, ends in pairs))


def full(base, place):
    return os.path.normcase(os.path.abspath(base / 'out' / place[0] / place[1]))


def written(base, project, files):
    (base / '.toolchain').mkdir(parents=True, exist_ok=True)
    lines = ['project = %s' % toml({'targets': list(TARGETS)}), 'parts = %s' % toml({'one': {}, 'two': {}}),
             'artifact = %s' % toml(project)]
    (base / '.toolchain' / 'project.toml').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    for place in files:
        path = Path(full(base, place))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'x')


def others_of(draw, ends):
    files = {('', 'notes.txt'), ('obj', 'old.dll'), ('obj', 'old.exe'), ('mods', 'left'), ('../next', 'old.so')}
    old = {(folder, 'old%d%s' % (next(draw) % 9, end)) for folder, end in sorted(ends) if not chance(draw, 3)}
    return files, old


def removal(space, base, target, needed):
    values = {'root': base.as_posix(), 'out': (base / 'out').as_posix(), 'target': target,
              'exe': TARGETS[target][0], 'library': TARGETS[target][1]}
    config = None if needed is None else dict(space['shared'].config_of(base), artifact=needed)
    with contextlib.redirect_stdout(io.StringIO()) as said:
        found = space['stale_removed'](values, config)
    return set(found), said.getvalue()


def compared(base, step, got, want):
    (removed, said), (gone, stay, made) = got, want
    names = sorted(gone)
    out = os.path.normcase(os.path.abspath(base / 'out')) + os.sep
    line = 'removed %d old outputs that no artifact makes: %s\n' % (
        len(gone), ' '.join(path[len(out):].replace(os.sep, '/') for path in names)) if gone else ''
    faults = [] if removed == gone and said == line else ['%s: removes %r, not %r, and says %r' % (
        step, sorted(removed), names, said)]
    faults += ['%s: %s is still there' % (step, path) for path in names if os.path.exists(path)]
    faults += ['%s: %s is gone' % (step, path) for path in sorted(stay) if not os.path.exists(path)]
    listed = set((base / 'out' / 'outputs.txt').read_text(encoding='utf-8').splitlines())
    return faults + ([] if listed == made else [
        '%s: outputs.txt has %r, not %r' % (step, sorted(listed), sorted(made))])


def expected(base, there, before, made, ends):
    inside = os.path.normcase(os.path.abspath(base / 'out')) + os.sep
    mine = {full(base, place) for place in made}
    known = {full(base, (folder, name)) for folder, name in there
             if any(folder == where and name.endswith(end) for where, end in ends)} | before
    every = {full(base, place) for place in there}
    gone = {path for path in known & every if path.startswith(inside)} - mine
    return gone, every - gone, mine


def tried_stale(space, draw, reach):
    base, target = Path(sys.argv[3]) / str(next(PLACES)), pick(draw, list(TARGETS))
    rows = [row_of(draw, name) for name in NAMES[:2 + next(draw) % 5]]
    made, ends = of_all(rows, target)
    others, old = others_of(draw, ends)
    built = {place for place in sorted(made) if not chance(draw, 5)}
    left = [row for row in rows if not chance(draw, 3)] or rows[:1]
    scoped = chance(draw, 2)
    runs.MADE.append((target, rows, sorted(old), sorted(built), [row['name'] for row in left], scoped))
    there = built | others | old
    written(base, rows, there)
    first = expected(base, there, set(), made, ends)
    faults = compared(base, 'the first run', removal(space, base, target, None), first)
    there = {place for place in there if full(base, place) not in first[0]} | {('mods', 'late.dll')}
    then, now = of_all(left, target)
    written(base, rows if scoped else left, {('mods', 'late.dll')})
    second = expected(base, there, first[2], then, ends if scoped else now)
    faults += compared(base, 'a run of some artifacts' if scoped else 'a run with fewer artifacts',
                       removal(space, base, target, left if scoped else None), second)
    unnamed = {full(base, place) for place in built if '.' not in place[1]}
    for kind, there in (('an old output found by its name', first[0]),
                        ('an old output found by the list', second[0] & unnamed),
                        ('an output of a needed run', second[0] if scoped else ()),
                        ('an output outside the folder', {place for place in built if place[0] == '../beyond'}),
                        ('an output of a variant', {place for place in built if '-v' in place[1]}),
                        ('a file beside an output', {place for place in built if '-side' in place[1]})):
        if there:
            reached(reach, kind)
    return ['the target %s with %r: %s' % (target, rows, line) for line in faults]


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    runs.main(CUTS, {'the old outputs': tried_stale})

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import runs
from runs import chance, pick, reached

import guard

# The rule of the needed artifacts. Each seed draws a graph: programs, tests, libraries and headers, of which each can
# name others, with variants. It also draws the uses of the picked cases, which name an artifact by its file or by its
# name, as an argument or inside a text. The rule: needed_only keeps each artifact that is not a program, each program
# that a use or a kept artifact names, and no other program. With shipped, it also keeps each program that is no test.
KINDS = {'program': {'output': '{name}{exe}'}, 'library': {'output': '{name}{library}'}, 'header': {'output': '{name}.h'}}
ENDS = {'program': '{exe}', 'library': '{library}', 'header': '.h'}
VALUES = {'root': '/r', 'out': '/r/out', 'exe': '.exe', 'library': '.dll'}
CUTS = {'alone': ("for text in strings({key: value for key, value in artifact.items() if key != 'name'})",
                  'for text in ()'),
        'every': ('if id(artifact) in kept])', '])'),
        'dropped': ("(artifact.get('test') or not shipped)", 'True'),
        'whole': ("if '{out}/' in text else []", 'if False else []'),
        'path': ("text.replace(chr(92), '/').rsplit('/', 1)[-1]", 'text'),
        'by-file': ("dict.fromkeys([stem(output.name), mine['name']])", "[output.name]")}


def drawn_graph(draw):
    count = 4 + next(draw) % 8
    kinds = [pick(draw, ('program', 'program', 'program', 'library', 'header')) for _ in range(count)]
    tests = [not chance(draw, 3) for _ in range(count)]
    names = [{other for other in range(count) if other != at and chance(draw, 6)} for at in range(count)]
    files = ['{out}/%sa%d_%s' % (pick(draw, ('', 'sub/')), at, ENDS[kinds[at]]) for at in range(count)]
    rows, at = [], 0
    while at < count:
        rows.append({'name': 'a%d_' % at, 'kind': kinds[at], 'test': tests[at],
                     'inputs': [files[one] for one in sorted(names[at])]})
        if at + 1 < count and kinds[at + 1] == kinds[at] and chance(draw, 2):
            at += 1
            rows[-1]['variants'] = [{'name': 'a%d_' % at, 'test': tests[at],
                                     'inputs': [files[one] for one in sorted(names[at])]}]
            names[at - 1] = names[at - 1] | names[at] | {at}
        at += 1
    return rows, kinds, tests, names, files


def uses_of(draw, kinds, files):
    uses, named = [], [at for at in range(len(kinds)) if chance(draw, 5)]
    for at in named:
        uses.append(pick(draw, ({'run': [files[at]]}, {'stdin': 'run %s, then end' % files[at]}, {'run': ['a%d_' % at]})))
    return uses, named


def wanted(kinds, tests, names, named, shipped):
    kept, todo = set(), named + [at for at, kind in enumerate(kinds)
                                 if kind != 'program' or shipped and not tests[at]]
    while todo:
        at = todo.pop()
        todo += [] if at in kept else names[at]
        kept.add(at)
    return kept


def tried(space, draw, reach):
    faults = []
    for shipped in (False, True):
        rows, kinds, tests, names, files = drawn_graph(draw)
        uses, named = uses_of(draw, kinds, files)
        runs.MADE.append((rows, uses, shipped))
        config = {'kinds': KINDS, 'targets': {}, 'artifact': rows}
        kept = wanted(kinds, tests, names, named, shipped)
        got = sorted(row['name'] for row in space['needed_only'](config, VALUES, uses, shipped)['artifact'])
        want = sorted('a%d_' % at for at in kept)
        faults += [] if got == want else ['shipped %s: %r with the uses %r keep %r, not %r' % (
            shipped, rows, uses, got, want)]
        behind = {one for at in kept for one in names[at] if kinds[one] == 'program' and one not in named}
        for kind, there in (('a dropped program', len(kept) < len(kinds)), ('a program behind another', behind),
                            ('a program inside a text', any('stdin' in one for one in uses)),
                            ('a shipped program', shipped and kept - behind - set(named))):
            if there:
                reached(reach, kind)
    return faults


if __name__ == '__main__':
    guard.guarded()
    runs.main(CUTS, {'the needed artifacts': tried})

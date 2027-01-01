# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copy writes the shaders of a run that counts the branches. slangc
adds the counters itself: condition_text gives it a text in which it finds each
condition.

BUILT, DROPPED, HOLD
              A shader calls nothing that can fail, holds nothing that it must
              free, and waits for no other call.
changed_copy  The build of the copy reads the flags of the counters from a
              file. A run that measures nothing gets an empty one. Then its
              shaders are the ones that ship.
places_built  Only slangc knows which code a build has. So this reads the built
              files, before a case runs. A function that no entry point reaches
              is in none of them, and no case can call it. A condition that is
              in none of them stands under an #if, or it is not measured.
              It also asks here which files the shaders read: a module that
              the build makes can import one, and is not there before. A file
              that no shader reads leaves the probes.
"""
import json
from pathlib import Path

from building.slang.shader_counters import FLAGS, counters_in, own_file
from core.own_writes import text_written
from instrumenting.branch_places import DECIDES, parts
from instrumenting.copied_trees import copied_ones, new_tree, tree
from instrumenting.slang.condition_text import counted_text
from instrumenting.unmeasured_files import compiled, unread

BUILT, DROPPED, HOLD = {}, (), False
FLAGS_FILE, PLACES_FILE, SHADERS = 'shader_flags.txt', 'shader_places.json', '*.spv'
SIDES = {'false': 0, 'true': 1, 'case': 1, 'function': 1}
KEYS = ('kind', 'line', 'col')


def counted_texts(root, paths):
    return {path: counted_text(path, (root / path).read_text(encoding='utf-8')) for path in paths}


def changed_copy(config, values, change):
    root, where = Path(values['root']), new_tree(values, change.run)
    measured = [path for path in copied_ones(root, 'slang') if change.measures and change.claimed(path)]
    text_written(where / FLAGS_FILE, ' '.join(FLAGS) if change.measures else '')
    for path, text in counted_texts(root, measured).items():
        text_written(where / path, text.text, '')
    return {path: [] for path in measured}, {}, []


def built_counters(values, run):
    tops = [tree(values, run).resolve().as_posix(), Path(values['root']).resolve().as_posix()]
    found = {}
    for path in sorted(Path(values['out']).rglob(SHADERS), key=Path.as_posix):
        for one in counters_in(path.read_bytes()) or []:
            found.setdefault(own_file(one.file, tops), set()).add((one.line, one.column))
    return tops, found


def settled_rows(text, seen):
    named = [(spot, row) for spot, row in text.places.items() if row]
    built = {(row['line'], row['col']) for spot, row in named if row['kind'] == 'function' and spot in seen}
    rows, gaps = {}, [{'kind': 'condition', 'line': spot[0], 'col': spot[1]} for spot in seen - set(text.places)]
    for spot, row in named:
        if row['kind'] != 'function' and row['owner'] not in built:
            continue
        if row['kind'] == 'function' or spot in seen:
            rows.setdefault(tuple(row[key] for key in KEYS), []).append(spot)
        else:
            gaps.append(dict(row, kind=DECIDES if row['chosen'] else row['kind']))
    gaps += [row for row in text.decided if row['owner'] in built]
    return dict(sorted(rows.items(), key=lambda one: one[0][1:])), [{key: row[key] for key in KEYS} for row in gaps]


def places_built(config, values, run, written):
    asked, read = [path for path in written['probes'] if path.endswith('.slang')], compiled(config, values, {}, {})
    written['gaps'].update(unread(config, values, asked, read))
    for path in set(asked) - read:
        del written['probes'][path]
    measured = [path for path in asked if path in read]
    (tops, seen), spots = built_counters(values, run), {}
    texts = counted_texts(Path(values['root']), measured)
    for path, text in texts.items():
        spots[path], gaps = settled_rows(text, seen.get(path, set()))
        written['probes'][path] = [dict(zip(KEYS, row)) for row in spots[path]]
        written['gaps'].update({path: gaps} if gaps else {})
    starts, places = parts(written['probes'])[0], {}
    for path, rows in spots.items():
        for at, (row, mine) in enumerate(rows.items()):
            for line, column in mine:
                for side, number in SIDES.items():
                    places['%s:%d:%d:%s' % (path, line, column, side)] = starts[path][0] + 2 * at + number
        rowless = seen.get(path, set()) | set(texts[path].places)
        for line, column in rowless - {spot for mine in rows.values() for spot in mine}:
            places.update({'%s:%d:%d:%s' % (path, line, column, side): None for side in SIDES})
    text = json.dumps({'tops': tops, 'files': measured, 'places': places}, indent=1, sort_keys=True)
    text_written(Path(values['out']) / PLACES_FILE, text, '\n')

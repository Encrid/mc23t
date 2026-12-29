# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import concurrent.futures
import os
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'keys'))
import oracle

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard
import toolset

# The rule of the key of a compile: for a drawn project of sources, headers, macros and -D flags, and a drawn copy
# of it in a tree with a changed source, and in half of the seeds a changed header too, the command that shaped of
# build.py gives each source preprocesses to the same text as the whole command: each -D of the artifact, and the
# path and the folders of the tree.
# A source of the tree that compiles from the project names its file in the project, as by __FILE__. So the rule
# reads each path of the tree as its path in the project.
# Each line of the input names a mode. kept runs build.py as it is. Each other mode cuts one part of shaped:
# named drops each -D that the scan finds, tree takes no file of the tree as changed, system keeps no -D for the
# headers of the system, and inputs drops the -D flags of an artifact with inputs too. The rule counts its reach: the
# -D flags that it drops, the sources that leave the tree, the -D flags that system_read keeps, and the sources of an
# artifact with inputs that read a header of an input folder. It also counts the seeds that fail: since each seed
# changes a source that it compiles, the cut tree fails in every seed. Each seed has an artifact with inputs whose
# source reads SHAPE_G only in a header of its input folder, so the cut inputs fails in every seed too.
# Each seed also has an artifact in the tree whose source includes SHAPE_I, and whose -D gives SHAPE_I the header
# that the tree changes. given gives reach no -D, so the source leaves the tree, and the cut fails in every seed.
# The rule counts the compiles of that artifact that stay in the tree.
# The headers of zig name MA to MD and MG, so system_read keeps them: the macros of the project have other names.
MACROS = ('SHAPE_A', 'SHAPE_B', 'SHAPE_C', 'SHAPE_D')
DEFINES = ('SHAPE_A=1', 'SHAPE_B=2', 'SHAPE_C', 'SHAPE_D=4', 'MK_TAIL=1', 'NDEBUG')
FED = 'src/fed.c'
GIVEN = 'own/given.c'
COUNT = 4
# With no target, zig can read the headers of the machine, which the digest of the store does not hold.
TARGET = ['-target', 'x86_64-linux-gnu']


def drawn_file(draw, name, others):
    lines = ['#pragma once'] if name.endswith('.h') else []
    for at in range(draw.randint(1, 5)):
        pick = draw.randrange(7)
        tag = '%s_%d' % (name.replace('.', '_'), at)
        if pick == 0 and others:
            lines.append('#include "%s"' % draw.choice(others))
        elif pick == 1:
            lines += ['#ifdef %s' % draw.choice(MACROS), 'int v_%s = 1;' % tag, '#endif']
        elif pick == 2:
            lines.append('int w_%s = %s;' % (tag, draw.choice(MACROS)))
        elif pick == 3:
            lines += ['#define MAKE_%s(x) x##_TAIL' % tag, '#if MAKE_%s(MK)' % tag, 'int p_%s = 1;' % tag, '#endif']
        elif pick == 4 and draw.random() < 0.3 and others:
            lines += ['#define NAMED_%s "%s"' % (tag, draw.choice(others)), '#include NAMED_%s' % tag]
        elif pick == 5:
            lines += ['#include <assert.h>', 'static inline void a_%s(int x) { assert(x); }' % tag]
        else:
            lines.append('int plain_%s;' % tag)
    return '\n'.join(lines) + '\n'


def drawn(seed, home):
    draw = random.Random(seed)
    shutil.rmtree(home, ignore_errors=True)
    headers = ['h%d.h' % n for n in range(COUNT)]
    for top in ('src', 'include'):
        (home / top).mkdir(parents=True)
    for name in headers:
        (home / 'include' / name).write_text(drawn_file(draw, name, [one for one in headers if one != name]),
                                            encoding='utf-8')
    for n in range(COUNT):
        (home / 'src' / ('c%d.c' % n)).write_text(drawn_file(draw, 'c%d.c' % n, headers), encoding='utf-8')
    defines = ['-D' + one for one in DEFINES if draw.random() < 0.6]
    tree = home / 'build' / 'fail' / 'tree'
    for top in ('src', 'include'):
        shutil.copytree(home / top, tree / top)
    sources, headers = sorted((tree / 'src').glob('*.c')), sorted((tree / 'include').glob('*.h'))
    for changed in [draw.choice(sources)] + ([draw.choice(headers)] if draw.random() < 0.5 else []):
        changed.write_text(changed.read_text(encoding='utf-8') + 'int changed;\n', encoding='utf-8')
    (home / 'gen').mkdir()
    (home / 'gen' / 'g.h').write_text('#pragma once\nint g_gen = SHAPE_G;\n', encoding='utf-8')
    (home / FED).write_text('#include "g.h"\nint fed;\n', encoding='utf-8')
    (home / 'own').mkdir()
    (home / GIVEN).write_text('#ifndef SHAPE_I\n#define SHAPE_I "i1.h"\n#endif\n#include SHAPE_I\nint given;\n',
                              encoding='utf-8')
    for name in ('i1.h', 'i2.h'):
        (home / 'own' / name).write_text('int %s;\n' % name.replace('.', '_'), encoding='utf-8')
    shutil.copytree(home / 'own', tree / 'own')
    (tree / 'own' / 'i2.h').write_text('int i2_h;\nint changed_given;\n', encoding='utf-8')
    return defines, tree


def preprocessed(store, jobs, memo):
    # Each job is a home and the flags of 1 command. The rule runs the new jobs at the same time, since each zig cc
    # -E uses most of its time to start. The store of oracle.py keeps each text for the later runs.
    todo = sorted(set(jobs) - set(memo))

    def one(job):
        argv = TARGET + ['-E', '-P'] + list(job[1])
        return oracle.stored(store, Path(job[0]), argv, argv)[0]
    with concurrent.futures.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        memo.update(zip(todo, pool.map(one, todo)))
    return [memo[job] for job in jobs]


def checked(build, scan, store, home, seed, memo, counts):
    zig, (defines, tree) = store['zig'], drawn(seed, home)
    digests.seen(defines, digests.files_of(home), folder=home)
    plain = ['src/c%d.c' % n for n in range(COUNT)]
    clean = {'root': home.as_posix(), 'sources': plain, 'plain': plain, 'include': ['-Iinclude'],
             'plain_include': ['-Iinclude'], 'flags': [], 'defines': defines, 'inputs': [], 'zig': zig}
    copied = dict(clean, sources=[(tree / one).as_posix() for one in plain],
                  include=['-I' + (tree / 'include').as_posix()], tree=tree.as_posix())
    fed = dict(clean, sources=[FED], plain=[FED], defines=defines + ['-DSHAPE_G=7'], inputs=['gen'])
    given = dict(copied, sources=[(tree / GIVEN).as_posix()], plain=[GIVEN], defines=defines + ['-DSHAPE_I="i2.h"'])
    shape = {}
    found = []
    for mine in (clean, copied, fed, given):
        for number in range(len(mine['sources'])):
            source, include, kept = build.shaped(mine, number, shape)
            counts['drops'] += len(mine['defines']) - len(kept)
            counts['moves'] += source != mine['sources'][number]
            reached = build.reach(scan.full(home), source, include, shape)
            counts['system'] += sum(1 for one in kept if scan.system_read(one, zig) and reached is not None
                                    and not scan.macro_used(one, reached, shape))
            counts['fed'] += bool(mine['inputs'])
            counts['given'] += mine is given and source == mine['sources'][number]
            found.append((mine, number, source, include, kept))
            digests.gave((source, include, kept), folder=home)
    jobs = []
    for mine, number, source, include, kept in found:
        fed_flags = ['-I' + one for one in mine['inputs']]
        jobs += [(str(home), tuple(mine['include'] + fed_flags + mine['defines'] + [mine['sources'][number]])),
                 (str(home), tuple(include + fed_flags + kept + [source]))]
    texts = preprocessed(store, jobs, memo)
    failed = []
    for (mine, number, source, include, kept), whole, given in zip(found, texts[0::2], texts[1::2]):
        if given.replace(tree.as_posix() + '/', '') != whole.replace(tree.as_posix() + '/', ''):
            failed.append('seed %d: %s in %s: the command with %s gives another text than the whole command'
                          % (seed, mine['plain'][number], 'the tree' if 'tree' in mine else 'the project',
                             ' '.join([source] + include + kept)))
    return failed


def cut(build, scan, mode):
    if mode == 'named':
        scan.macro_used = lambda flag, files, memo: False
    if mode == 'tree':
        build.changed_in = lambda root, tree, memo: set()
    if mode == 'system':
        scan.system_read = lambda flag, zig: False
    if mode == 'inputs':
        whole = build.shaped
        build.shaped = lambda mine, number, memo: whole(dict(mine, inputs=[]), number, memo)
    if mode == 'given':
        reach = build.reach
        build.reach = lambda root, source, flags, memo: reach(root, source, [one for one in flags
                                                                     if not one.startswith('-D')], memo)


def main():
    root, zig, work = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[4])
    seeds = [int(one) for one in Path(sys.argv[3]).read_text(encoding='utf-8').split()]
    finder = toolset.Tools(root)
    build, scan = finder.view('build'), finder.view('scan')
    kept = (scan.macro_used, build.changed_in, scan.system_read, build.shaped, build.reach)
    store, memo = oracle.opened(zig, Path(sys.argv[5]) / 'shape' / 'oracle'), {}
    for number, line in enumerate(sys.stdin):
        mode = line.strip()
        print('row %d:' % (number + 1), flush=True)
        scan.macro_used, build.changed_in, scan.system_read, build.shaped, build.reach = kept
        cut(build, scan, mode)
        counts, failed, failing = {'drops': 0, 'moves': 0, 'system': 0, 'fed': 0, 'given': 0}, [], 0
        given = []
        for seed in seeds:
            found = checked(build, scan, store, work / 'shape' / str(seed), seed, memo, counts)
            given.append(digests.taken())
            failed, failing = failed + found, failing + bool(found)
        print(digests.line_of(given))
        for one in failed[:3]:
            print(one)
        print('the shape rule, %s: %d seeds, %d fail in %d seeds, reach: %d drops, %d moves, %d system keeps, %d fed, '
              '%d given' % (mode, len(seeds), len(failed), failing, counts['drops'], counts['moves'], counts['system'],
                            counts['fed'], counts['given']))
        print('the shape rule, %s: fails in every seed: %s' % (mode, 'yes' if failing == len(seeds) else 'no'))
        print('the shape rule, %s: fails in at least 1 seed: %s' % (mode, 'yes' if failing else 'no'))
        print('row %d done' % (number + 1))
        print('', flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[4], Path(sys.argv[5]) / 'shape')
    main()

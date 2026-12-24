# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import importlib
import io
import random
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

# The dump rule. Each seed draws a project of 2 parts: programs with sources from 1 pool, and 1 archive. It draws the
# programs that the picked cases run. changed of test.py, with the uses of the picked cases, gives the configuration
# to write, which gives it to dump_jobs of rewrite.py. The rule: the jobs dump each source of the picked programs and
# of each artifact that is not a program, and no other source. Each job has the parts of each artifact of the whole
# project that compiles its source. build.made and settled of rewrite.py are stubs, so nothing compiles.
# Each seed also forces 2 programs that no case runs: 1 with a source of its own, and 1 of the other part with a
# source of a picked program. The rule counts its reach: the sources that it drops, and the parts that come from a
# program that no case runs.
# The pick rule. Each seed draws groups of cases and tables, and 8 runs of options: only -k, only --group, or both.
# Each -k is a word of a name, or the mark c<n> of 1 case. With --group, the -k comes from a name of a named group.
# options of test.py reads the command line, and chosen_groups picks the cases. The rule: --group keeps only the
# named groups. In them, a case is picked whole if its name holds a -k. Else a table keeps the rows whose name holds
# a -k. With no -k, each case of the kept groups stays. The order of the groups and of the cases stays. A -k that no
# name of the kept groups holds stops the run: no case has <text> in its name.
# Each seed also forces 1 run with 2 named groups and a -k from each, and the same run with the -k none too.
# The rule counts its reach: the picks that only a later -k makes, the names outside the named groups that a -k
# holds, and the runs with none.
# The build rule. On the project of the dump rule, it gives the uses of the picked cases to changed of test.py, and
# their -k to built_of of test.py. build.made is a stub that keeps the names of the artifacts that it gets. The rule:
# changed builds each picked program, each artifact that is not a program, and no other artifact. built_of also
# builds each program with no test = true. Each seed forces the picked program pt of the kind tool, whose file is
# t_pt, and its case runs pt by the name of the artifact. It also forces the program pd with test = true, which no
# case runs, and the file pd, which is not a program and thus always builds. The rule counts its reach: the
# artifacts that changed drops, the shipped programs that only built_of keeps, the cases that name their program by
# the name of the artifact, and the files with the name of a dropped program.
# Each line of the input names a mode. dumped, picks and built run the tools as they are. whole makes changed give write
# the whole configuration, as it did. parts makes dump_jobs take the parts from the narrower configuration only.
# first makes chosen read only the first -k. stored makes -k keep only its last value, as it did. wide makes -k
# pick in each group, also with --group. quiet stops for no -k that no name holds. made makes changed build each
# artifact, as it did. every makes built_of build each artifact. unshipped makes built_of drop the shipped programs.
# stem finds an artifact only by the name of its file. twin keeps each artifact with the file name of an artifact
# that is not a program, as it did, so it also keeps the dropped program pd.
# Each seed also forces the picked program pu. Its case names 2 outputs in 1 text, and pu is the first one.
# last-output reads only the last name in a text, as it did, so it drops pu.
# Each seed also forces the program pf with test = true, which only the false variant of the first case runs. The rule:
# built_of builds pf with --break only. false-named makes run_of give the false variant to a true run too, as it did.
TARGETS = '["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", "x86_64-windows-gnu", ' \
          '"aarch64-windows-gnu"]'
PARTS = '[parts.a]\nname = "A"\nfolder = "a"\nuses = []\nthird_party = []\n\n' \
        '[parts.b]\nname = "B"\nfolder = "b"\nuses = ["a"]\nthird_party = []\n'
TOOL = '\n[kinds.tool]\noutput = "t_{name}{exe}"\n' \
       'each = { run = ["{zig}", "cc", "-c", "{source}", "-o", "{object}"] }\n' \
       'steps = [{ run = ["{zig}", "cc", "{objects}", "-o", "{output}"] }]\n'
CUTS = {
    'whole': ('test.py', '    written = write(dict(scoped, dumped=needed_only(scoped, values, uses)) if uses else '
                         'scoped, values)\n', '    written = write(scoped, values)\n'),
    'parts': ('rewrite.py', "dumped_rows(config, values, tests) if 'dumped' in config else []", '[]'),
    'first': ('test.py', 'narrowed(case, texts) for case in cases', 'narrowed(case, texts[:1]) for case in cases'),
    'stored': ('test.py', "shared.arguments(('-k', str, 'append'),", "shared.arguments('-k',"),
    'wide': ('test.py', '        groups = [(group, cases) for group, cases in groups if group in args.group]\n',
             '        groups = groups if args.k else [(group, cases) for group, cases in groups '
             'if group in args.group]\n'),
    'quiet': ('test.py', "            die('no case has %s in its name' % text)\n", '            pass\n'),
    'made': ('test.py', '    made = build.made(needed_only(config, values, uses) if uses else config, values, ',
             '    made = build.made(config, values, '),
    'every': ('test.py', '    needed = config if args.built else needed_only(config, values, cases_of(config, values, '
                         'args), True)\n', '    needed = config\n'),
    'unshipped': ('test.py', 'needed_only(config, values, cases_of(config, values, args), True)',
                  'needed_only(config, values, cases_of(config, values, args))'),
    'stem': ('test.py', "        for name in dict.fromkeys([stem(output.name), mine['name']]):\n",
             "        for name in [stem(output.name)]:\n"),
    'twin': ('test.py', '    todo = [artifact for artifact, droppable in order if not droppable]\n',
             '    todo = [one for artifact, droppable in order if not droppable\n'
             '            for one in named[stem(build.output_of(config, values, artifact)[1].name)]]\n'),
    'last-output': ('test.py', 'return list(dict.fromkeys([stem(text)] + [stem(part) for part in parts]))',
                    'return [stem(text)]'),
    'false-named': ('test.py', '    if broken:\n        return made_false(case)\n    rows = [',
                    '    if True:\n        return made_false(case) if broken else case\n    rows = ['),
    'false-row': ('test.py', "for key, value in row.items() if key != 'false'}", 'for key, value in row.items()}'),
}
PICKS = {'picks', 'first', 'stored', 'wide', 'quiet'}
BUILT = {'built', 'made', 'every', 'unshipped', 'stem', 'twin', 'last-output', 'false-named', 'false-row'}
UNRUN = ('pd', 'pf')
WORDS = ('red', 'blue', 'green', 'tall', 'wide', 'flat')


def loaded(tools, mode):
    for name, module in list(sys.modules.items()):
        if Path(getattr(module, '__file__', None) or '-').parent == tools:
            del sys.modules[name]
    if mode in CUTS:
        name, old, new = CUTS[mode]
        text = (tools / name).read_text(encoding='utf-8')
        if old not in text:
            print('the cut text is not in %s: %s' % (name, old.strip()), flush=True)
        else:
            module = types.ModuleType(name[:-3])
            module.__file__ = str(tools / name)
            sys.modules[name[:-3]] = module
            exec(compile(text.replace(old, new), str(tools / name), 'exec'), module.__dict__)
    return importlib.import_module('test')


def drawn_project(draw, home):
    pool = ['src/s%d.c' % at for at in range(draw.randint(3, 7))]
    programs = []
    for at in range(draw.randint(2, 5)):
        programs.append(('p%d' % at, draw.choice('ab'), sorted(draw.sample(pool, draw.randint(1, min(3, len(pool))))),
                         'program'))
    picked = sorted(draw.sample([one[0] for one in programs], draw.randint(1, len(programs)))) + ['pt', 'pu']
    lead = next(one for one in programs if one[0] == picked[0])
    programs += [(name, draw.choice('ab'), ['src/d.c'], 'program') for name in UNRUN]
    programs.append(('ps', 'b' if lead[1] == 'a' else 'a', [lead[2][0]], 'program'))
    programs.append(('pt', draw.choice('ab'), [draw.choice(pool)], 'tool'))
    programs.append(('pu', draw.choice('ab'), [draw.choice(pool)], 'program'))
    archives = [('lib', 'a', [draw.choice(pool)], 'archive'), ('pd', draw.choice('ab'), ['src/e.c'], 'file')]
    text = '[project]\nname = "picks"\ntargets = %s\n\n%s%s' % (TARGETS, PARTS, TOOL)
    for name, part, sources, kind in programs + archives:
        text += '\n[[artifact]]\nname = "%s"\nkind = "%s"\npart = "%s"\nsources = [%s]\n%s' % (
            name, kind, part, ', '.join('"%s"' % one for one in sources),
            'test = true\n' if name in UNRUN and kind == 'program' else '')
    (home / '.toolchain').mkdir(parents=True)
    (home / 'src').mkdir()
    (home / 'tests' / 'cases').mkdir(parents=True)
    (home / '.toolchain' / 'project.toml').write_text(text, encoding='utf-8')
    for source in pool + ['src/d.c', 'src/e.c']:
        (home / source).write_text('int f_%s(void) { return 1; }\n' % Path(source).stem, encoding='utf-8')
    return programs + archives, picked


def dumped_of(test, home, picked):
    saved = sys.argv
    sys.argv = ['test.py', '--root', str(home)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            config, values = test.build.ready(test.shared.arguments(), True)
            test.build.made = lambda config, values, tree=None, tests=True: []
            test.rewrite.settled = lambda values, run: None
            args = types.SimpleNamespace(part=None, group=None, k=None)
            jobs = test.changed(args, 'fail', lambda config, values: test.rewrite.dump_jobs(config, values),
                                (config, values), uses=[test.run_of(case, False) for case in cases_of(picked)])[2]
    finally:
        sys.argv = saved
    found = {}
    for (source, _), (_, parts) in jobs.items():
        found.setdefault(source, set()).update(parts)
    return found


def cases_of(picked):
    both = "import run; run.each(['{out}/pu{exe}', '{out}/%s{exe}'])" % picked[0]
    return [{'name': 'two' if name == 'pu' else name,
             'run': [{'pt': name, 'pu': both}.get(name, '{out}/%s{exe}' % name)],
             **({'rows': [{'name': 'r', 'in': 'a', 'false': '{out}/pf{exe}'}]} if name == picked[0] == 'p0' else
                {'false': {'run': ['{out}/pf{exe}']} if name == picked[0] else {}})} for name in picked]


def told(reach, drawn):
    digests.seen(drawn)
    return drawn


def built_of(test, home, picked):
    saved, given = sys.argv, {}
    sys.argv = ['test.py', '--root', str(home)]

    def made(config, values, tree=None, tests=True):
        given.setdefault('runs', []).append(sorted((artifact['name'], artifact['kind'])
                                                   for artifact in config['artifact']))
        return [(artifact['name'], ['x']) for artifact in config['artifact']]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            test.build.made, test.groups_of = made, lambda config, values, folder: [('g', cases_of(picked))]
            test.rewrite.settled = lambda values, run: None
            prepared = test.build.ready(test.shared.arguments(), True)
            test.changed(types.SimpleNamespace(part=None, group=None, k=None), 'fail', lambda config, values: {},
                         prepared, uses=[test.run_of(case, False) for case in cases_of(picked)])
            test.built_of(test.options())
            sys.argv.append('--break')
            test.built_of(test.options())
    finally:
        sys.argv = saved
    return given['runs']


def build_checked(test, home, seed, reach):
    artifacts, picked = told(reach, drawn_project(random.Random(seed), home))
    fail = sorted((name, kind) for name, _, _, kind in artifacts if name in picked or kind in ('archive', 'file'))
    shipped = sorted(set(fail) | {(name, kind) for name, _, _, kind in artifacts
                                  if name not in UNRUN or kind != 'program'})
    broken = sorted(shipped + [('pf', 'program')])
    reach['dropped'] += len(artifacts) - len(fail)
    reach['shipped'] += len(shipped) - len(fail)
    reach['named'] += 'pt' in picked
    reach['twin'] += ('pd', 'file') in fail and 'pd' not in picked
    found = digests.gave(built_of(test, home, picked))
    if found == [fail, shipped, broken]:
        return False
    print('seed %d: the picks %s build %s, and the rule gives %s' % (
        seed, ' '.join(picked), found, [fail, shipped, broken]), flush=True)
    return True


def dump_checked(test, home, seed, reach):
    artifacts, picked = told(reach, drawn_project(random.Random(seed), home))
    kept = [one for one in artifacts if one[0] in picked or one[3] == 'archive']
    sources = {source for _, _, mine, _ in kept for source in mine}
    parts = {source: {part for _, part, mine, _ in artifacts if source in mine} for source in sources}
    reach['dropped'] += len({source for _, _, mine, _ in artifacts for source in mine} - sources)
    reach['parts'] += sum(parts[source] != {part for _, part, mine, _ in kept if source in mine}
                          for source in sources)
    found = digests.gave(dumped_of(test, home, picked))
    if found == parts:
        return False
    print('seed %d: the picks %s dump %s, and the rule gives %s' % (
        seed, ' '.join(picked), sorted((one, sorted(found[one])) for one in found),
        sorted((one, sorted(parts[one])) for one in parts)), flush=True)
    return True


def drawn_groups(draw):
    groups, count = [], 0
    for at in range(draw.randint(2, 4)):
        cases = []
        for _ in range(draw.randint(1, 4)):
            name = '%s %s c%d' % (draw.choice(WORDS), draw.choice(WORDS), count)
            count += 1
            if draw.random() < 0.5:
                cases.append({'name': name})
            else:
                cases.append({'name': name, 'rows': [{'name': '%s r%d' % (draw.choice(WORDS), one)}
                                                     for one in range(draw.randint(1, 3))]})
        groups.append(('g%d' % at, cases))
    return groups


def names_of(groups):
    return [name for _, cases in groups for case in cases
            for name in [case['name']] + [row['name'] for row in case.get('rows', [])]]


def drawn_options(draw, groups):
    how = draw.choice(('k', 'group', 'both'))
    named = draw.sample([group for group, _ in groups], draw.randint(1, 2)) if how != 'k' else []
    names = names_of([one for one in groups if one[0] in named or not named])
    texts = [draw.choice(draw.choice(names).split()) for _ in range(draw.randint(1, 3))] if how != 'group' else []
    return named, texts


def forced_options(groups):
    return [groups[0][0], groups[1][0]], [groups[0][1][0]['name'].split()[-1], groups[1][1][-1]['name'].split()[0]]


def oracle(groups, named, texts):
    groups = [one for one in groups if one[0] in named or not named]
    lost = [text for text in texts if not any(text in name for name in names_of(groups))]
    if lost:
        return 'an error: test.py: no case has %s in its name' % lost[0]
    found = []
    for group, cases in groups:
        if not texts:
            found.append((group, cases))
        else:
            kept = []
            for case in cases:
                rows = [row for row in case.get('rows', []) if any(text in row['name'] for text in texts)]
                if any(text in case['name'] for text in texts):
                    kept.append(case)
                elif rows:
                    kept.append(dict(case, rows=rows))
            found.append((group, kept))
    return [(group, cases) for group, cases in found if cases]


def flat(groups):
    if isinstance(groups, str):
        return groups
    return [(group, case['name'], row['name']) for group, cases in groups for case in cases
            for row in case.get('rows', [{'name': ''}])]


def reached(groups, named, texts, reach):
    if 'none' in texts:
        reach['lost'] += 1
        return
    first = flat(oracle(groups, named, texts[:1]))
    for one in flat(oracle(groups, named, texts)):
        reach['later'] += one not in first
    outside = names_of([one for one in groups if named and one[0] not in named])
    reach['outside'] += sum(any(text in name for text in texts) for name in outside)


def picked_of(test, named, texts, groups):
    saved = sys.argv
    sys.argv = ['test.py'] + [one for group in named for one in ('--group', group)] + \
        [one for text in texts for one in ('-k', text)]
    try:
        return test.chosen_groups({}, groups, test.options())
    except (Exception, SystemExit) as error:
        return 'an error: %s' % error
    finally:
        sys.argv = saved


def pick_checked(test, seed, reach):
    draw, wrong = random.Random(seed), 0
    groups = drawn_groups(draw)
    forced = forced_options(groups)
    runs = [drawn_options(draw, groups) for _ in range(8)] + [forced, (forced[0], forced[1] + ['none'])]
    for named, texts in told(reach, (groups, runs))[1]:
        reached(groups, named, texts, reach)
        found, rule = digests.gave(picked_of(test, named, texts, groups)), oracle(groups, named, texts)
        if found != rule:
            wrong += 1
            print('seed %d: --group %s -k %s picks %s, and the rule gives %s' % (
                seed, named, texts, flat(found), flat(rule)), flush=True)
    return wrong


def picks_row(test, seeds):
    reach, failed = {'inputs': [], 'later': 0, 'outside': 0, 'lost': 0}, 0
    for seed in seeds:
        failed += bool(pick_checked(test, seed, reach))
        reach['inputs'].append(digests.taken())
    print(digests.line_of(reach['inputs']))
    print('the pick rule: %d seeds, %d fail' % (len(seeds), failed))
    print('the reach of picks that only a later -k makes: %d' % reach['later'])
    print('the reach of names outside the named groups that a -k holds: %d' % reach['outside'])
    print('the reach of -k that no name holds: %d' % reach['lost'])
    print('the pick rule fails: %s' % ('yes' if failed else 'no'))


def dump_row(test, seeds, work):
    reach, failed = {'inputs': [], 'dropped': 0, 'parts': 0}, 0
    for seed in seeds:
        failed += dump_checked(test, work / str(seed), seed, reach)
        reach['inputs'].append(digests.taken())
    print(digests.line_of(reach['inputs']))
    print('the dump rule: %d seeds, %d fail' % (len(seeds), failed))
    print('the reach of dropped sources: %d' % reach['dropped'])
    print('the reach of parts from programs that no case runs: %d' % reach['parts'])
    print('the dump rule fails: %s' % ('yes' if failed else 'no'))


def build_row(test, seeds, work):
    reach, failed = {'inputs': [], 'dropped': 0, 'shipped': 0, 'named': 0, 'twin': 0}, 0
    for seed in seeds:
        failed += build_checked(test, work / str(seed), seed, reach)
        reach['inputs'].append(digests.taken())
    print(digests.line_of(reach['inputs']))
    print('the build rule: %d seeds, %d fail' % (len(seeds), failed))
    print('the reach of artifacts that changed drops: %d' % reach['dropped'])
    print('the reach of shipped programs that only built_of keeps: %d' % reach['shipped'])
    print('the reach of cases that name the artifact: %d' % reach['named'])
    print('the reach of files with the name of a dropped program: %d' % reach['twin'])
    print('the build rule fails: %s' % ('yes' if failed else 'no'))


def main():
    root, seeds, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds.read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    for number, line in enumerate(sys.stdin):
        mode = line.strip()
        print('row %d:' % (number + 1), flush=True)
        test = loaded(tools, mode)
        if mode in PICKS:
            picks_row(test, seeds)
        elif mode in BUILT:
            build_row(test, seeds, work / str(number))
        else:
            dump_row(test, seeds, work / str(number))
        print('row %d done' % (number + 1))
        print('', flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()

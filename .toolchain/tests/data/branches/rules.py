# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import copy
import fnmatch
import io
import os
import re
import shutil
import sys
import types
from pathlib import Path

import units

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
TOOLS = ('exceptions', 'scope', 'rewrite', 'unprobed', 'branches', 'test')
COUNT = 32
FORCED = 1 << 40
UNREACHED = {'true': 'no case makes this condition true', 'false': 'no case makes this condition false',
            'function': 'no case calls this function', 'case': 'no case reaches this case'}
MACRO = 'is in a macro, and is not measured'
FILE = 'this file has a condition and no probe'
FILES = ('src/a.c', 'src/b.h', 'include/c.h', 'src/d/e.c')
SYSTEM = 'posix'
FLAGS = '--branches runs each case one time: it takes no --break, --toolchain, --copies or --rounds'
WHY = 'A value from outside the code can be negative in some runs.'
LAYERED = {path: 'int f%d(void)\n{\n    return %d;\n}\n' % (number, number)
           for number, path in enumerate(('src/app/one.c', 'src/core/two.c', 'src/three.h', 'include/four.h'))}
CUTS = {
    'no-unreached': ('branches', "                if bits[2 * number + side] == '0':", '                if False:'),
    'side-bit': ('branches', 'zip(range(2 - len(sides), 2), sides)', 'zip(range(len(sides)), sides)'),
    'no-gaps': ('branches', "if row['kind'] not in (DECIDES, unprobed.ELSEWHERE)]",
                "if row['kind'] not in (DECIDES, unprobed.ELSEWHERE)][:0]"),
    'no-decided-line': ('branches', '    if decided:\n        print(', '    if False:\n        print('),
    'decided-is-gap': ('branches', 'not in (DECIDES, unprobed.ELSEWHERE)]', '!= unprobed.ELSEWHERE]'),
    'elsewhere-is-gap': ('branches', 'not in (DECIDES, unprobed.ELSEWHERE)]', '!= DECIDES]'),
    'foreign-other-target': ('unprobed', "row['kind'] == UNPROBED and row['foreign']", "row['foreign']"),
    'each-foreign': ('unprobed', "row['kind'] == UNPROBED and row['foreign']", "row['kind'] == UNPROBED"),
    'no-elsewhere-line': ('branches', '    unprobed.tell(gaps)\n', ''),
    'no-file-fault': ('branches', 'unprobed.SAYS if row', 'MACRO if row'),
    'file-place': ('branches', "'%s: %s' % (fault[0], fault[3]) if fault[3] == unprobed.SAYS else ", ''),
    'no-file-count': ('branches', "'; files with no probe: %d' % whole if whole else ''", "''"),
    'file-is-branch': ('branches', 'len(macros) - whole, ', 'len(macros), '),
    'no-file-excuse': ('branches', "side == 'file' and said", 'False and said'),
    'macro-excuses-file': ('branches', "side == 'file' and said", "side in ('file', 'macro') and said"),
    'decided-hides': ('branches', " if ('condition', at, end) not in edits.get(path, {})]", ']'),
    'no-excuse': ('branches', '    missed = [fault for fault in unreached if not excused(listed, system, *fault)]',
                  '    missed = list(unreached)'),
    'no-macro-excuse': ('branches', '    macros = [fault for fault in gapped if not excused(listed, system, *fault)]',
                        '    macros = list(gapped)'),
    'no-whole': ('branches', "    whole = entry.get('side') in ('macro', 'file') and 'line' not in entry and 'col' not in entry",
                 '    whole = False'),
    'no-may': ('branches', "        if entry.get('may_reach') and any(", '        if False and any('),
    'no-system': ('branches', ' and exceptions.is_system(entry, system))', ')'),
    'no-named': ('branches', "    if named:\n        print('branches: measured parts",
                 "    if False:\n        print('branches: measured parts"),
    'no-exempt': ('branches', "', %d exempt' % exempt if exempt else ''", "''"),
    'no-why': ('exceptions', 'for key in NEEDED if not', "for key in NEEDED[:2] if not"),
    'no-kinds': ('exceptions', 'if key in KINDS and type(entry[key]) is not KINDS[key]]', 'if False]'),
    'no-wrong': ('branches', '    stale = wrong + exceptions.stale(listed, system)',
                 '    stale = exceptions.stale(listed, system)'),
    'no-stale': ('branches', '    stale = wrong + exceptions.stale(listed, system)', '    stale = wrong'),
    'no-flags': ('test', '    if args.broken or args.toolchain or args.copies or args.rounds:\n        die(',
                 '    if False:\n        die('),
    'no-claimed': ('branches', '    return not claimed or claimed(path)', '    return True'),
    'no-named-part': ('branches', " and part_of(config, inner) in named)", ')'),
    'no-full': ('branches', '    if named and not (top in', '    if not (top in'),
    'any-group': ('scope', '        return bool(testers) and not absent', '        return len(absent) < len(testers)'),
    'no-layer': ('branches', '        if path not in edits and outer[2]:', '        if False:'),
    'one-prefix': ('branches', "        prefix = 'c23b_h%d_' % headers.index(path) if path in headers else 'c23b_'",
                   "        prefix = 'c23b_'"),
    'no-group-line': ('test', '    if args.group:\n        branches.said_groups', '    if False:\n        branches.said_groups'),
    'no-left-line': ('branches', '    if left:\n        print(', '    if False:\n        print('),
    'no-nothing': ('branches', '    if left and not files:', '    if False:'),
    'no-document-line': ('branches', '    if unmeasured:\n', '    if False:\n'),
    'no-unmeasured': ('test', '    if not args.unmeasured:', '    if True:'),
    'gap-nothing': ('test', "args.group or [], [*probes, *gaps], left)", 'args.group or [], [*probes], left)'),
    'any-left': ('scope', 'if absent and len(absent) < len(testers):', 'if absent:'),
    'one-tree': ('rewrite', '            key = source, tuple(command[:at] + command[at + 2:])',
                 '            key = source'),
    'no-inputs': ('rewrite',
                  "            mine['inputs'] = copied_inputs(values, input_files(narrow, values, artifact))",
                  "            mine['inputs'] = []"),
    'stale-system': ('exceptions', "            for entry in kept if not entry['hits'] and is_system(entry, system)]",
                     "            for entry in kept if not entry['hits']]"),
    'no-scoped': ('test', "    excepted = scoped_exemptions(args, config.get('branches', {}).get('exception', []), "
                          "'path',\n                                 [*probes, *gaps])",
                  "    excepted = config.get('branches', {}).get('exception', [])"),
    'no-gap-names': ('test', '[*probes, *gaps])', 'probes)'),
    'short-hits': ('test', "    hits.write_bytes(bytes(branches.parts(probes)[1]))",
                   "    hits.write_bytes(bytes(branches.parts(probes)[1] // 2))"),
    'no-env': ('test', "    os.environ['C23_BRANCHES'] = str(hits)", "    os.environ['C23_BRANCHES'] = values['out']"),
}
CUTS.update(units.CUTS)


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def escaped(text):
    return text.encode('ascii', 'backslashreplace').decode()


def dependent(base):
    found, grown = set(TOOLS), True
    while grown:
        grown = False
        for name, module in list(sys.modules.items()):
            if name not in base and name not in found and any(
                    getattr(value, '__name__' if isinstance(value, types.ModuleType) else '__module__', None) in found
                    for value in vars(module).values()):
                found.add(name)
                grown = True
    return found


def loaded(tools, mode, base, codes):
    for name in dependent(base) & set(sys.modules):
        del sys.modules[name]
    texts = {name: (tools / (name + '.py')).read_text(encoding='utf-8') for name in TOOLS}
    if mode in CUTS:
        tool, old, new = CUTS[mode]
        if old not in texts[tool]:
            print('the cut %s finds no text of %s.py to change' % (mode, tool))
        texts[tool] = texts[tool].replace(old, new)
    found = {}
    for name in TOOLS:
        module = types.ModuleType(name)
        module.__file__ = str(tools / (name + '.py'))
        sys.modules[name] = module
        if (name, texts[name]) not in codes:
            codes[(name, texts[name])] = compile(texts[name], module.__file__, 'exec')
        exec(codes[(name, texts[name])], module.__dict__)
        found[name] = module
    return found


def cuts_checked(tools, name):
    stale = 0
    for mode, (tool, old, _) in sorted(CUTS.items()):
        count = (tools / (tool + '.py')).read_text(encoding='utf-8').count(old)
        if count != 1:
            stale += 1
            print('the cut %s finds %d texts of %s.py to change, not 1' % (mode, count, tool))
    print('the cuts of %s: %d, %d stale' % (name, len(CUTS), stale))


def ran(call):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            call()
    except SystemExit as stop:
        return 1, out.getvalue().splitlines(), str(stop.code)
    return 0, out.getvalue().splitlines(), ''


def fresh(value):
    if type(value) is dict:
        return {key: fresh(one) for key, one in value.items()}
    if type(value) in (list, tuple, set):
        return type(value)(fresh(one) for one in value)
    return value


def safe(call, *argv):
    try:
        return digests.gave(call(*argv))
    except Exception as error:
        return ['a stop by %s: %s' % (type(error).__name__, error)]


def forced_inputs(rule, names):
    made, wanted = rule['made'], rule['wanted']
    found, lines = [], []
    for name in names:
        for number in range(2000):
            one = made(drawn(FORCED + number))
            if name in wanted(one)[1]:
                found.append((name, number, one, wanted(one)[0]))
                break
        else:
            lines.append('the forced inputs of %s: no input of the stream reaches %s' % (rule['name'], name))
    return found, lines


def inputs_of(rule, seeds):
    found = []
    for seed in seeds:
        draw = drawn(seed)
        made = [rule['made'](draw) for _ in range(rule.get('count', COUNT))]
        found.append((seed, [(one,) + tuple(rule['wanted'](one)) for one in made]))
    return found, forced_inputs(rule, rule['kinds'])


def judged(rule, inputs):
    (each, (forced, missing)), name, reach, failed = inputs, rule['name'], {}, 0
    for seed, made in each:
        digests.at(seed)
        lines = []
        for one, want, kinds in made:
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
            lines += safe(rule['compared'], fresh(one), want)
        failed += 1 if lines else 0
        for line in lines:
            print(escaped('seed %d: %s: %s' % (seed, name, line)))
    for line in missing:
        print(line)
    wrong = 0
    digests.at(None)
    for kind, number, one, want in forced:
        lines = safe(rule['compared'], fresh(one), want)
        wrong += 1 if lines else 0
        for line in lines:
            print(escaped('forced %s (seed 2^40+%d): %s: %s' % (kind, number, name, line)))
    print(digests.by_seed([seed for seed, _ in each], each))
    for kind in rule['kinds']:
        print('the reach of %s: %d' % (kind, reach.get(kind, 0)))
    print('the forced inputs of %s: %d, %d fail' % (name, len(forced), wrong + len(missing)))
    print('%s: %d seeds, %d fail' % (name, len(each), failed))


def spots(draw, count, low):
    found = []
    while len(found) < count:
        one = (low + next(draw) % 30, 1 + next(draw) % 20)
        found += [] if one in found else [one]
    return found


def branches_of(probes, hits):
    start, at, every = {}, 0, []
    for path in sorted(probes):
        start[path] = at
        at += 2 * max(1, len(probes[path]))
    for path, rows in probes.items():
        for number, row in enumerate(rows):
            sides = ('false', 'true') if row['kind'] == 'condition' else (row['kind'],)
            for side in sides:
                bit = start[path] + 2 * number + (0 if side == 'false' else 1)
                every.append(((path, row['line'], row['col'], UNREACHED[side]), bool(hits) and hits[bit] != 0, bit))
    return [(fault, reached) for fault, reached, _ in every] if hits is not None else every


def side_of(said):
    return next(side for side, text in UNREACHED.items() if text == said)


def place_of(number):
    return '.toolchain/project.toml:%d' % (11 + 8 * number)


def probes_made(draw):
    probes, turn = {}, next(draw) % len(FILES)
    for path in FILES[turn:] + FILES[:turn]:
        if next(draw) % 3:
            kinds = [pick(draw, ('function', 'case', 'condition', 'condition')) for _ in range(next(draw) % 5)]
            probes[path] = [{'kind': kind, 'line': line, 'col': col}
                            for kind, (line, col) in zip(kinds, spots(draw, len(kinds), 1))]
    full = next(draw) % 3 == 0
    size = sum(2 * max(1, len(rows)) for rows in probes.values())
    return probes, [1 if full or next(draw) % 3 else 0 for _ in range(size)]


def entry_made(draw, every, gaps):
    kind = pick(draw, ('branch', 'branch', 'gap', 'whole', 'may', 'stale'))
    missed = [fault for fault, reached in every if not reached]
    entry = {'rule': 'branches', 'why': WHY}
    shown = [(path, row) for path, rows in gaps.items() for row in rows]
    whole = [path for path, row in shown if row['kind'] == 'unprobed']
    if kind == 'branch' and every:
        path, line, col, said = pick(draw, missed or [fault for fault, _ in every])
        entry.update(path=path, line=line, col=col, side=side_of(said))
    elif kind == 'gap' and shown:
        path, row = pick(draw, shown)
        entry.update(path=path, line=row['line'], col=row['col'], side='macro')
    elif kind == 'whole' and shown:
        entry.update(path=pick(draw, whole or [path for path, _ in shown]),
                     side=pick(draw, ('file', 'file', 'macro')) if whole else 'macro')
    elif kind == 'may' and every:
        path, line, col, said = pick(draw, [fault for fault, reached in every if reached] or missed)
        entry.update(path=path, line=line, col=col, side=side_of(said), may_reach=True)
    else:
        entry.update(path=pick(draw, FILES), line=99, col=9, side='true')
    if next(draw) % 4 == 0:
        entry['path'] = entry['path'].rsplit('/', 1)[0] + '/*'
    entry.update({0: {'system': 'elsewhere'}, 1: {'system': SYSTEM}}.get(next(draw) % 5, {}))
    return entry


def report_made(draw):
    probes, hits = probes_made(draw)
    gaps = {}
    for path in FILES:
        if next(draw) % 4 == 0:
            gaps[path] = [{'kind': pick(draw, ('condition', 'case', 'function', 'decided')), 'line': line, 'col': col}
                          for line, col in spots(draw, 1 + next(draw) % 2, 50)]
        elif next(draw) % 4 == 0:
            gaps[path] = [{'kind': pick(draw, ('unprobed', 'unprobed', 'elsewhere')), 'line': 0, 'col': 0,
                           'foreign': next(draw) % 2 == 0}]
    every = branches_of(probes, hits)
    entries = [entry_made(draw, every, gaps) for _ in range(next(draw) % 4)]
    return {'probes': probes, 'hits': hits, 'gaps': gaps, 'entries': entries, 'system': SYSTEM,
            'named': pick(draw, ((), ('app',), ('app', 'core')))}


def applies(entry, fault, system):
    path, line, col, said = fault
    whole = entry.get('side') in ('macro', 'file') and 'line' not in entry and 'col' not in entry
    side = said == FILE if entry.get('side') == 'file' else said.endswith(MACRO) if entry.get('side') == 'macro' \
        else UNREACHED.get(entry.get('side')) == said
    return ((whole or (entry.get('line'), entry.get('col')) == (line, col)) and side
            and fnmatch.fnmatch(path, entry['path']) and entry.get('system') in (None, system))


def excusing(entries, faults, system):
    left, used = [], []
    for fault in faults:
        user = next((entry for entry in entries if applies(entry, fault, system)), None)
        if user is None:
            left.append(fault)
        else:
            user['hits'] += 1
            used.append(user)
    return left, used


def report_wanted(one):
    every, system = branches_of(one['probes'], one['hits']), one['system']
    gapped = [(path, row['line'], row['col'], FILE if row['kind'] == 'unprobed' else 'this %s %s' % (row['kind'], MACRO))
              for path, rows in one['gaps'].items() for row in rows if row['kind'] not in ('decided', 'elsewhere')]
    other = sorted(path for path, rows in one['gaps'].items() if rows[0]['kind'] == 'elsewhere')
    decided = sorted((path, row['line'], row['col']) for path, rows in one['gaps'].items() for row in rows
                     if row['kind'] == 'decided')
    entries = [dict(entry, hits=0, number=number) for number, entry in enumerate(one['entries'])]
    missed, used = excusing(entries, [fault for fault, reached in every if not reached], system)
    macros, covered = excusing(entries, gapped, system)
    mays = [entry for entry in entries if entry.get('may_reach') and any(applies(entry, fault, system)
                                                                        for fault, _ in every)]
    for entry in mays:
        entry['hits'] += 1
    stale = ["%s: branches the exception for '%s' excuses nothing" % (place_of(entry['number']), entry['path'])
             for entry in entries if not entry['hits'] and entry.get('system') in (None, system)]
    lines = ['branches: measured parts %s' % ', '.join(one['named'])] if one['named'] else []
    lines += ['%s:%d:%d: the build decides this condition, so it has no probe' % spot for spot in decided]
    if decided:
        lines.append('branches: conditions with no probe, because the build decides them: %d' % len(decided))
    if other:
        lines.append('branches: files that only a different target compiles, and this run does not measure: %s'
                     % ', '.join(other))
    strange = [path for path, (row, *_) in one['gaps'].items() if row['kind'] == 'unprobed' and row['foreign']]
    if strange:
        lines.append('branches: files of a different language, whose branches this run does not count: %d' % len(strange))
    lines += ['%s: %s' % (fault[0], FILE) if fault[3] == FILE else '%s:%d:%d: %s' % fault
              for fault in sorted(missed + macros)] + stale
    exempt = len(used) + len(covered)
    lines.append('branches: %d branches, %d reached%s' % (len(every), sum(reached for _, reached in every),
                                                          ', %d exempt' % exempt if exempt else ''))
    whole = len([fault for fault in macros if fault[3] == FILE])
    stop = 'branches not reached: %d; branches not measured: %d' % (len(missed), len(macros) - whole) \
        + ('; files with no probe: %d' % whole if whole else '') if missed or macros or stale else ''
    return (lines, stop), report_kinds(one, every, missed, macros, used + covered, mays, stale, gapped)


def report_kinds(one, every, missed, macros, used, mays, stale, gapped):
    faults = [fault for fault, reached in every if not reached] + gapped
    kinds = {'empty': not every and not one['gaps'], 'gap': any(fault[3] != FILE for fault in macros),
             'file': any(fault[3] == FILE for fault in macros),
             'exempt-file': any(entry.get('side') == 'file' for entry in used),
             'macro-on-file': any(entry.get('side') == 'macro' and 'line' not in entry and fault[3] == FILE
                                  and fnmatch.fnmatch(fault[0], entry['path'])
                                  for entry in one['entries'] for fault in macros),
             'language': any(rows[0].get('foreign') and rows[0]['kind'] == 'unprobed' for rows in one['gaps'].values()),
             'other-target': any(rows[0]['kind'] == 'elsewhere' for rows in one['gaps'].values()),
             'decided': any(row['kind'] == 'decided' for rows in one['gaps'].values() for row in rows), 'stale': bool(stale),
             'all-reached': bool(every) and all(reached for _, reached in every) and not one['gaps'],
             'exempt-branch': any(entry.get('side') not in ('macro', 'file') for entry in used),
             'exempt-gap': any(entry.get('side') == 'macro' and 'line' in entry for entry in used),
             'exempt-whole': any(entry.get('side') == 'macro' and 'line' not in entry for entry in used),
             'may-reach': any(applies(entry, fault, one['system']) for entry in mays for fault, reached in every
                              if reached),
             'elsewhere': any(entry.get('system') == 'elsewhere' and applies(entry, fault, 'elsewhere')
                              for entry in one['entries'] for fault in faults),
             'other-system': any(entry.get('system') == 'elsewhere' for entry in one['entries']),
             'named': bool(one['named']), 'glob': any('*' in entry['path'] for entry in used),
             'empty-file': any(not rows for rows in one['probes'].values())}
    for side, said in UNREACHED.items():
        kinds[side] = any(fault[3] == said for fault in missed)
    return [name for name, hit in kinds.items() if hit]


class Held:
    def __init__(self, data):
        self.data = bytes(data)

    def read_bytes(self):
        return self.data


def report_ran(mods, one, folder):
    hits = Held(one['hits'])
    entries, origin = copy.deepcopy(one['entries']), sys.modules['shared'].ORIGIN
    for number, entry in enumerate(entries):
        origin[id(entry)] = place_of(number)
    try:
        return ran(lambda: mods['branches'].report_branches(copy.deepcopy(one['probes']), copy.deepcopy(one['gaps']),
                                                            hits, entries, one['system'], one['named']))
    finally:
        for entry in entries:
            origin.pop(id(entry), None)


def report_compared(mods, folder):
    def compared(one, want):
        status, lines, stop = report_ran(mods, one, folder)
        lines_wanted, stop_wanted = want
        faults = [] if lines == lines_wanted else ['%r gives %r, not %r' % (one, lines, lines_wanted)]
        if (status, stop.split(': ', 1)[-1]) != (1 if stop_wanted else 0, stop_wanted):
            faults.append('%r ends with %d and %r, not %r' % (one, status, stop, stop_wanted))
        return faults
    return compared


def refusal_made(draw):
    trigger = pick(draw, ('why', 'blank-why', 'may', 'nothing', 'flags', 'flags', 'no-flags'))
    probes, _ = probes_made(draw)
    hits = [1] * sum(2 * max(1, len(rows)) for rows in probes.values())
    every = branches_of(probes, None)
    entry = {'rule': 'branches', 'path': pick(draw, FILES), 'line': 99, 'col': 9, 'side': 'true', 'why': WHY}
    if every and trigger != 'nothing' and next(draw) % 2:
        (path, line, col, said), _, bit = pick(draw, every)
        entry.update(path=path, line=line, col=col, side=side_of(said), held=True)
        hits[bit] = 0
    if trigger in ('why', 'blank-why'):
        entry.pop('why') if trigger == 'why' else entry.update(why=pick(draw, ('', '  ', '\t')))
    if trigger == 'may':
        entry['may_reach'] = pick(draw, ('yes', 1, 'true', 0))
    flags = {name: next(draw) % 2 == 0 for name in ('broken', 'toolchain', 'copies', 'rounds')}
    if trigger == 'flags' and not any(flags.values()):
        flags[pick(draw, sorted(flags))] = True
    if trigger == 'no-flags':
        flags = dict.fromkeys(flags, False)
    return {'trigger': trigger, 'probes': probes, 'hits': hits, 'entry': entry, 'flags': flags}


def refusal_wanted(one):
    entry, place = one['entry'], place_of(0)
    texts = {'why': "%s: the exception for '%s' states no why" % (place, entry['path']),
             'may': "%s: the exception for '%s' has a may_reach that is not true or false" % (place, entry['path']),
             'nothing': "%s: branches the exception for '%s' excuses nothing" % (place, entry['path']),
             'flags': FLAGS}
    text = texts.get(one['trigger'].replace('blank-', ''))
    kinds = [one['trigger']] + (['held'] if entry.get('held') and one['trigger'] not in ('flags', 'no-flags') else [])
    return text, kinds


def refusal_ran(mods, one, folder):
    hits = Held(one['hits'])
    entry = {key: value for key, value in one['entry'].items() if key != 'held'}
    before = copy.deepcopy((one['probes'], entry))
    origin = sys.modules['shared'].ORIGIN
    origin[id(entry)] = place_of(0)
    try:
        status, lines, stop = ran(lambda: mods['branches'].report_branches(one['probes'], {}, hits, [entry], SYSTEM))
    finally:
        origin.pop(id(entry), None)
    changed = [] if (before == (one['probes'], entry) and hits.data == bytes(one['hits'])) \
        else ['the run changes its inputs']
    return status, lines, stop, changed


def flags_ran(mods, one, folder):
    test, calls, was = mods['test'], [], os.environ.get('C23_BRANCHES')
    kept, files = test.probed_tree, sorted(folder.iterdir())

    def probed_tree(args):
        calls.append(args)
        raise LookupError('the tree')
    test.probed_tree = probed_tree
    args = types.SimpleNamespace(part=None, group=None, **one['flags'])
    try:
        status, lines, stop = ran(lambda: test.measured(args))
    except LookupError:
        status, lines, stop = 'the tree', [], ''
    finally:
        test.probed_tree = kept
    changed = [] if os.environ.get('C23_BRANCHES') == was and sorted(folder.iterdir()) == files else [
        'the run left a state']
    return status, lines + [stop] if stop else lines, calls, changed


def refusal_compared(mods, folder):
    def compared(one, text):
        if one['trigger'] in ('flags', 'no-flags'):
            status, lines, calls, changed = flags_ran(mods, one, folder)
            if one['trigger'] == 'no-flags':
                return [] if calls and status == 'the tree' else ['%r refuses: %r' % (one['flags'], lines)]
            found = [line for line in lines if line.endswith(': ' + text)]
            good = len(found) == 1 and status == 1 and not calls and not changed
            return [] if good else ['%r gives %s, %r and %d builds, %s' % (one['flags'], status, lines, len(calls),
                                                                           changed)]
        status, lines, stop, changed = refusal_ran(mods, one, folder)
        faults = [] if lines.count(text) == 1 and status == 1 else ['%r gives %s and %r, not %r' % (
            one['entry'], status, lines, text)]
        held = one['entry'].get('held')
        if held and not any(line.endswith(': ' + side_texts(one['entry'])) for line in lines):
            faults.append('%r excuses its branch: %r' % (one['entry'], lines))
        return faults + changed
    return compared


def side_texts(entry):
    return UNREACHED[entry['side']]


def part_config(draw):
    folders = pick(draw, (('app', 'core'), ('app', 'app/ui', 'core'), ('appx', 'app')))
    return {'parts': {folder.replace('/', '_'): {'folder': folder} for folder in folders}}


def owner_of(config, inner):
    found = [(len(table['folder']), name) for name, table in config['parts'].items()
             if inner == table['folder'] or inner.startswith(table['folder'] + '/')]
    return max(found)[1] if found else None


def probes_scope_made(draw):
    config = part_config(draw)
    names = sorted(config['parts'])
    paths = ['%s/%s/%s' % (pick(draw, ('src', 'include', 'tests')), pick(draw, [table['folder'] for table in
                                                                            config['parts'].values()] + ['']),
                           pick(draw, ('one.c', 'two.h'))) for _ in range(6)]
    paths = [path.replace('//', '/') for path in paths]
    named = [name for name in names if next(draw) % 2] if next(draw) % 3 else []
    claimed = sorted({path for path in paths if next(draw) % 3}) if next(draw) % 2 else None
    return {'kind': 'probes', 'config': config, 'paths': paths, 'named': named, 'claimed': claimed}


def probes_scope_wanted(one):
    found, kinds = {}, set()
    for path in one['paths']:
        top, _, inner = path.partition('/')
        if one['claimed'] is not None and path not in one['claimed']:
            found[path] = False
            kinds.add('claimed-out')
        elif not one['named']:
            found[path] = True
            kinds.add('full-run')
        else:
            owner = owner_of(one['config'], inner)
            found[path] = top in ('src', 'include') and owner in one['named']
            kinds |= {'part-in' if found[path] else 'part-out'} | ({'test-file'} if top == 'tests' else set())
            kinds |= {'nested-part'} if owner and '_' in owner and found[path] else set()
    return found, sorted(kinds)


def probes_scope_compared(mods, one, want):
    claimed = one['claimed']
    got = {path: mods['branches'].gets_probes(one['config'], path, one['named'],
                                              claimed is not None and (lambda path: path in claimed))
           for path in one['paths']}
    return [] if got == want else ['%r gives %r, not %r' % (one, got, want)]


def groups_made(draw):
    names = ['g%d' % number for number in range(2 + next(draw) % 3)]
    found = []
    for name in names:
        code = pick(draw, (None, ['src/one.c'], ['src/*'], ['src/two.c', 'include/*']))
        found.append({'name': name, 'file': 'tests/cases/%s.toml' % name, 'code': code,
                      'whole': code is None and next(draw) % 4 == 0, 'part': None})
    paths = ['src/one.c', 'src/two.c', 'include/three.h', 'tests/cases/g0.toml']
    return {'kind': 'groups', 'found': found, 'paths': paths, 'names': [name for name in names if next(draw) % 2],
            'gaps': paths if next(draw) % 3 == 0 else [path for path in paths if next(draw) % 4 == 0],
            'bare': next(draw) % 3 == 0}


def groups_wanted(one):
    found, kinds, left, names = [], set(), {}, one['names']
    for path in one['paths']:
        testers = []
        for group in one['found']:
            if path in [other['file'] for other in one['found']]:
                hit = path == group['file']
            elif group['code'] is not None:
                hit = any(fnmatch.fnmatch(path, pattern) for pattern in group['code'])
            else:
                hit = not group['whole']
            testers += [group['name']] if hit else []
        named = [name for name in testers if name in names]
        found += [path] if not names or named and len(named) == len(testers) else []
        left.update({path: [name for name in testers if name not in names]} if names and named else {})
        kinds.add('group-none' if not named else 'group-all' if len(named) == len(testers) else 'group-some')
    left = {path: absent for path, absent in left.items() if absent}
    if left and not found and one['bare']:
        kinds.add('group-bare')
    if not left or found or one['bare']:
        return (sorted(path for path in found if path not in one['gaps']),
                sorted(path for path in found if path in one['gaps']), left), sorted(kinds)
    return 'the groups %s measure no file, because other groups test each of their files too: add the groups %s' % (
        ' '.join(names), ' '.join(
            sorted(set(sum(left.values(), []))))), sorted(kinds | {'group-nothing'})


def groups_compared(mods, one, want):
    # A stand-in of probed asks for each path, as the real one does, and gives it as a file with probes or with a gap.
    scope, branches, got = mods['scope'], mods['branches'], []
    kept = scope.groups, branches.probed
    scope.groups = lambda settings, root: copy.deepcopy(one['found'])

    def probed(config, values, named, claimed):
        files = [path for path in one['paths'] if branches.gets_probes(config, path, named, claimed)]
        return [{path: [] for path in files if (path in one['gaps']) == gap} for gap in (False, True)]
    branches.probed = probed
    args = types.SimpleNamespace(part=None, group=one['names'], unmeasured=one['bare'])
    try:
        _, _, stop = ran(lambda: got.extend(mods['test'].probed_of(args, {}, {'root': '.'})))
    finally:
        scope.groups, branches.probed = kept
    got = stop.partition('.py: ')[2] or (sorted(got[0]), sorted(got[1]), got[2])
    return [] if got == want else ['%r gives %r, not %r' % (one, got, want)]


def layers_made(draw):
    edits = {path: {('function', 13): ('function', 14, 4)} for path in LAYERED if next(draw) % 2}
    outers = {path: (0, '/* the block of %s */\n' % path, '/* the tail of %s */\n' % path if next(draw) % 3 else '')
              for path in LAYERED if path.endswith('.c') and next(draw) % 2}
    skips = {path: {0: 'condition'} for path in edits if next(draw) % 3 == 0}
    spots = {path: {(at, 20) for at in (15, 17, 19) if next(draw) % 2} for path in LAYERED if next(draw) % 2}
    for path in edits:
        if spots.get(path) and next(draw) % 2:
            at, end = min(spots[path])
            edits[path][('condition', at, end)] = ('condition', at, end, 0)
    return {'kind': 'layers', 'texts': LAYERED, 'edits': edits, 'outers': outers, 'skips': skips, 'decided': spots}


def layers_wanted(one):
    kinds, start, found = set(), 0, {}
    for path in sorted(one['edits']):
        found[path] = (start, 2 * max(1, len(one['edits'][path])))
        start += found[path][1]
    for path in one['texts']:
        outer = one['outers'].get(path, (0, '', ''))
        kinds.add('probed-layer' if path in one['edits'] and outer[2] else 'probed' if path in one['edits']
                  else 'layer-only' if outer[2] else 'plain-copy')
    kinds |= {'decided-once' if ('condition', at, end) in one['edits'].get(path, {}) else 'decided-each'
              for path, spots in one['decided'].items() for at, end in spots}
    kinds |= {'two-headers'} if len([path for path in one['edits'] if path.endswith('.h')]) > 1 else set()
    return found, sorted(kinds)


def layers_compared(mods, folder, one, want):
    root, where = folder / 'root', folder / 'tree'
    for path, text in one['texts'].items() if not root.is_dir() else ():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding='utf-8', newline='\n')
    probes, gaps = mods['branches'].written(root, where, copy.deepcopy(one['edits']), copy.deepcopy(one['skips']),
                                            copy.deepcopy(one['outers']), copy.deepcopy(one['decided']))
    faults, prefixes = [], {}
    for path, text in one['texts'].items():
        out = (where / path).read_text(encoding='utf-8')
        outer = one['outers'].get(path, (0, '', ''))
        if path in one['edits']:
            chunk = re.search(r'(c23b_\w*?)chunk = \{ (\d+)u, (\d+)u', out)
            prefixes[path] = chunk.group(1) if chunk else None
            plain = re.sub(r' c23b_\w*hit_\(\d+\);|c23b_(h\d+_)?\(\(|\), \d+\)', '', out)
            if not chunk or (int(chunk.group(3)), int(chunk.group(2))) != want[path] or text not in plain \
                    or outer[1] not in out or outer[2] not in out:
                faults.append('%s is not probed in its part %r with its layer: %r' % (path, want[path], out))
        elif outer[2] and not (out.startswith(outer[1]) and text in out and out.endswith(outer[2])):
            faults.append('%s lacks its layer: %r' % (path, out))
        elif not outer[2] and out != text:
            faults.append('%s is not a plain copy: %r' % (path, out))
    heads = [prefixes[path] for path in prefixes if path.endswith('.h')]
    if len(set(heads)) != len(heads) or set(heads) & {prefixes[path] for path in prefixes if path.endswith('.c')}:
        faults.append('2 probed files share the names of their probes: %r' % prefixes)
    left = {path: sorted(at for at, end in spots if ('condition', at, end) not in one['edits'].get(path, {}))
            for path, spots in one['decided'].items()}
    wanted_gaps = {path: [{'kind': 'condition', 'line': 1, 'col': 1}] * (path in one['skips'])
                   + [{'kind': 'decided', 'line': 3, 'col': at - 14} for at in left.get(path, [])]
                   for path in one['texts'] if path in one['skips'] or left.get(path)}
    faults += [] if gaps == wanted_gaps else ['the gaps are %r, not %r' % (gaps, wanted_gaps)]
    faults += [] if sorted(probes) == sorted(one['edits']) else ['the probes name %r' % sorted(probes)]
    return ['%r: %s' % (sorted(one['texts']), fault) for fault in faults]


def glue_made(draw):
    probes, _ = probes_made(draw)
    entries = [{'rule': 'branches', 'path': pick(draw, FILES + ('src/*', 'src/other.c', 'src/gap.wat')), 'why': WHY}
               for _ in range(next(draw) % 3)]
    gaps = {'src/gap.wat': [{'kind': 'unprobed', 'line': 0, 'col': 0}]} if next(draw) % 2 else {}
    return {'kind': 'glue', 'probes': probes, 'gaps': gaps, 'entries': entries,
            'part': pick(draw, (None, ['app'], ['app', 'core'])), 'group': pick(draw, (None, ['app/app'], ['a', 'b'])),
            'left': {path: ['z', 'c'][next(draw) % 2:] for path in ('src/x.c', 'src/y.c') if next(draw) % 2},
            'bare': next(draw) % 3 == 0}


def glue_wanted(one):
    scoped = one['part'] or one['group']
    kept = [entry for entry in one['entries'] if not scoped or any(fnmatch.fnmatch(path, entry['path'])
                                                                    for path in [*one['probes'], *one['gaps']])]
    lines, left = [], one['left']
    if one['group']:
        lines += ['branches: the pull request changes only documents, so this run needs no measured file'] * one['bare']
        lines += ['branches: the groups %s measure %d files' % (' '.join(one['group']), len(one['probes']) + len(one['gaps']))]
        lines += ['branches: %d files of these groups are not measured: the run has not the groups %s, which test them too' % (
            len(left), 'c z' if ['z', 'c'] in left.values() else 'c')] if left else []
    size = sum(2 * max(1, len(rows)) for rows in one['probes'].values())
    kinds = {'group-line': bool(lines), 'left-line': bool(one['group'] and left), 'document-line': bool(one['group']) and one['bare'], 'part-named': bool(one['part']), 'scoped-out': len(kept) < len(one['entries']),
             'gap-named': scoped and any(entry['path'] == 'src/gap.wat' for entry in kept),
             'whole-exemptions': not scoped and bool(one['entries']), 'hits': size > 0}
    return (kept, lines, size), [name for name, hit in kinds.items() if hit]


def glue_compared(mods, folder, one, want):
    test, calls, runs, was = mods['test'], [], [], os.environ.get('C23_BRANCHES')
    folder.mkdir(parents=True, exist_ok=True)
    values = {'out': folder.as_posix(), 'system': SYSTEM}
    config = {'branches': {'exception': copy.deepcopy(one['entries'])}}
    stubs = {'probed_tree': lambda args: (config, values, (one['probes'], one['gaps'], one['left']), {}, []),
             'test': lambda *argv, **words: runs.append((os.environ.get('C23_BRANCHES'),
                                                         (folder / 'hits.bin').read_bytes())) or [],
             'swept': lambda *argv: None,
             'branches': types.SimpleNamespace(parts=mods['branches'].parts, said_groups=mods['branches'].said_groups,
                                               report_branches=lambda *argv: calls.append(argv))}
    kept = {name: getattr(test, name) for name in stubs}
    vars(test).update(stubs)
    args = types.SimpleNamespace(broken=False, toolchain=False, copies=None, rounds=None, workers=1,
                                 part=one['part'], group=one['group'], unmeasured=one['bare'])
    try:
        status, lines, stop = ran(lambda: test.measured(args))
    finally:
        vars(test).update(kept)
        os.environ.pop('C23_BRANCHES', None) if was is None else os.environ.update(C23_BRANCHES=was)
    entries, wanted_lines, size = want
    hits = (folder / 'hits.bin').as_posix()
    good = [(argv[3], argv[5]) for argv in calls] == [(entries, one['part'] or [])] and [
        (seen and Path(seen).as_posix(), data) for seen, data in runs] == [(hits, bytes(size))] \
        and lines == wanted_lines and status == 0
    return [] if good else ['%r gives %s, %r, the runs %r and the calls %r' % (one, status, lines + [stop], runs,
                                                                               calls)]


def scope_made(draw):
    return pick(draw, (probes_scope_made, groups_made, glue_made) * 3 + (layers_made,))(draw)


def scope_wanted(one):
    return {'probes': probes_scope_wanted, 'groups': groups_wanted, 'layers': layers_wanted,
            'glue': glue_wanted}[one['kind']](one)


def scope_compared(mods, folder):
    def compared(one, want):
        if one['kind'] == 'probes':
            return probes_scope_compared(mods, one, want)
        if one['kind'] == 'groups':
            return groups_compared(mods, one, want)
        if one['kind'] == 'layers':
            return layers_compared(mods, folder, one, want)
        return glue_compared(mods, folder, one, want)
    return compared


def dumps_made(draw):
    count = 2 + next(draw) % 3
    rows = [{'name': 'made%d' % number, 'sources': [], 'flags': [], 'inputs': []} for number in range(2)]
    for number in range(count):
        sources = sorted({pick(draw, ('src/one.c', 'src/two.c', 'src/three.h', 'tests/four.c'))
                          for _ in range(1 + next(draw) % 3)})
        row = {'name': 'art%d' % number, 'sources': sources, 'flags': pick(draw, ([], ['-DTURNED'], ['-DOTHER'])),
               'inputs': sorted({pick(draw, ('made0', 'made1')) for _ in range(next(draw) % 3)})}
        row.update({'part': pick(draw, ('app', 'core'))} if next(draw) % 2 else {})
        rows.append(row)
    return {'rows': rows}


def dumps_wanted(one):
    jobs, parts = {}, {}
    for row in one['rows']:
        for source in row['sources']:
            if source.startswith('src/') and source.endswith('.c'):
                jobs.setdefault((source, tuple(row['flags']), tuple(row['inputs'])), row['name'])
                parts.setdefault(source, set()).update([row['part']] if 'part' in row else [])
    variants = {source for source, _, _ in jobs if len([key for key in jobs if key[0] == source]) > 1}
    kinds = {'variants': bool(variants), 'inputs': any(key[2] for key in jobs),
             'shared': any(len([row for row in one['rows'] if source in row['sources']]) > 1 for source in parts),
             'parted': any(parts.values())}
    return (jobs, parts), [name for name, hit in kinds.items() if hit]


def dumps_build(one, folder, searched):
    out = folder / 'out'
    rows = copy.deepcopy(one['rows'])

    def planned(config, values, artifact):
        return {'each': {}}, {'sources': artifact['sources'], 'flags': artifact['flags'], 'inputs': [],
                              'name': artifact['name'], 'work': (out / 'obj' / artifact['name']).as_posix()}
    return types.SimpleNamespace(
        artifacts=lambda config: rows, planned=planned, searched=searched, graphed=lambda *argv: [],
        read=lambda artifact, mine: [(out / name).as_posix() for name in artifact['inputs']],
        output_of=lambda config, values, artifact: ({'name': artifact['name']}, out / artifact['name']))


def dumps_compared(mods, folder):
    def compared(one, want):
        rewrite = mods['rewrite']
        shutil.rmtree(folder, ignore_errors=True)
        (folder / 'out').mkdir(parents=True)
        for name in ('made0', 'made1'):
            (folder / 'out' / name).write_text('the input %s\n' % name, encoding='utf-8')
        kept = rewrite.build
        rewrite.build = dumps_build(one, folder, kept.searched)
        config = {'rewrite': {'dump': ['zig', 'cc', '{flags}', '{inputs}', '-o', '{work}.dump', '{source}']}}
        try:
            jobs = rewrite.dump_jobs(config, {'root': folder.as_posix(), 'out': (folder / 'out').as_posix()})
        finally:
            rewrite.build = kept
        return dumps_judged(one, want, jobs)
    return compared


def dumps_judged(one, want, jobs):
    wanted, parts = want
    faults = [] if len(jobs) == len(wanted) else ['%d dumps, not %d: %r' % (len(jobs), len(wanted), sorted(jobs))]
    for (source, flags, inputs), name in wanted.items():
        found = [command for command, _ in jobs.values() if Path(command[-1]).as_posix() == source
                 and searched_as(command, list(flags), list(inputs))]
        faults += [] if len(found) == 1 else ['%s with %r and the inputs %r has %d dumps' % (source, flags, inputs,
                                                                                            len(found))]
    for command, part in jobs.values():
        source = Path(command[-1]).as_posix()
        if sorted(part) != sorted(parts.get(source, ['a source of no artifact'])):
            faults.append('the dump of %s has the parts %r, not %r' % (source, sorted(part), parts.get(source)))
    return ['%r: %s' % ([row['name'] for row in one['rows']], fault) for fault in faults]


def searched_as(command, flags, inputs):
    given = command[2:command.index('-o')]
    pairs = given[len(flags):]
    folders = [flag[2:] for flag in pairs[::2]]
    return (given[:len(flags)] == flags and len(pairs) == 2 * len(inputs)
            and pairs == [flag + folder for folder in folders for flag in ('-I', '--embed-dir=')]
            and sorted(embedded(command)) == inputs)


def embedded(command):
    found = []
    for flag in command:
        if flag.startswith('--embed-dir='):
            folder = Path(flag[len('--embed-dir='):])
            found += [path.name for path in folder.iterdir() if path.read_text(encoding='utf-8') ==
                      'the input %s\n' % path.name]
    return found


RULES = {
    'report': {'made': report_made, 'wanted': report_wanted, 'compared': report_compared,
               'kinds': ['empty', 'all-reached', 'true', 'false', 'function', 'case', 'gap', 'decided', 'exempt-branch',
                         'exempt-gap', 'exempt-whole', 'file', 'exempt-file', 'macro-on-file', 'language', 'other-target', 'may-reach', 'stale', 'elsewhere', 'other-system', 'named',
                         'glob', 'empty-file']},
    'refusals': {'made': refusal_made, 'wanted': refusal_wanted, 'compared': refusal_compared,
                 'kinds': ['why', 'blank-why', 'may', 'nothing', 'held', 'flags', 'no-flags']},
    'walk': {'made': units.unit_made, 'wanted': units.unit_wanted, 'compared': units.unit_compared,
             'kinds': units.KINDS, 'count': 12},
    'scope': {'made': scope_made, 'wanted': scope_wanted, 'compared': scope_compared, 'count': 16,
              'kinds': ['full-run', 'part-in', 'part-out', 'claimed-out', 'nested-part', 'test-file', 'group-none',
                        'group-some', 'group-all', 'group-nothing', 'group-bare', 'left-line', 'document-line', 'probed', 'probed-layer', 'layer-only', 'plain-copy',
                        'two-headers', 'decided-once', 'decided-each', 'group-line', 'part-named', 'scoped-out',
                        'gap-named', 'whole-exemptions', 'hits']},
    'dumps': {'made': dumps_made, 'wanted': dumps_wanted, 'compared': dumps_compared, 'count': 4,
              'kinds': ['variants', 'inputs', 'shared', 'parted']},
}


def main():
    root, name, case = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[4]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    base = set(sys.modules)
    sys.path.insert(0, str(tools))
    __import__('shared')
    codes, said = {}, {}
    inputs = inputs_of(dict(RULES[name], name=name), seeds)
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        print('row %d:' % number)
        if mode not in said:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                row_ran(tools, name, mode, case / ('row%d' % number), (base, codes, inputs))
            said[mode] = out.getvalue()
        print(said[mode], end='')
        print('row %d done' % number, flush=True)


def row_ran(tools, name, mode, folder, held):
    base, codes, inputs = held
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    mods = loaded(tools, mode, base, codes)
    if mode == 'kept':
        cuts_checked(tools, name)
    rule = dict(RULES[name], name=name)
    rule['compared'] = rule['compared'](mods, folder)
    judged(rule, inputs)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()

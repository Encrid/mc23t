# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import json
from pathlib import Path

from rule_base import drawn, early, pick, report, stopped

import digests

RULE = 'the steps'
CUTS = {'no-contains': ('build', "if 'contains' in step and", 'if False and'),
        'no-section': ('build', "if 'section' in step and not unstamped:", 'if False:'),
        'no-unstamped': ('build', "if 'section' in step and not unstamped:", "if 'section' in step:"),
        'leb-short': ('build', '(0x80 if n >> shift + 7 else 0)', '0'),
        'no-copy': ('build', "    if 'copy' in step:", '    if False:'),
        'no-rename': ('build', "    if 'rename' in step:", '    if False:'),
        'no-wrote': ('build', "        wrote(mine['name'], mine['output'])", '        pass'),
        'no-cwd': ('build', "    if not folder.is_dir():\n        die('%s is not there, and a step",
                   "    if False:\n        die('%s is not there, and a step"),
        'cwd-paths': ('build', "sources=[(root / path).as_posix() for path in values['sources']],",
                      "sources=values['sources'],"),
        'no-known': ('build', "do(known(step, 'step', held['kind_name']), mine, held['unstamped'])",
                     "do(step, mine, held['unstamped'])")}
DATA = {'data/one.txt': b'one two three\n', 'data/two.txt': b'alpha beta\n'}
SAID = ('two', 'beta', 'zeta', 'first,second')
STEPS = ('copy-work', 'rename', 'copy-out', 'section', 'contains', 'cwd', 'run', 'bad-key')
KINDS = ('valid', 'copy', 'rename', 'section', 'section-long', 'unstamped', 'contains-pass', 'contains-fail',
         'wrote', 'cwd-there', 'cwd-gone', 'run-root', 'bad-key', 'leb-1', 'leb-128', 'leb-wide')


def leb_of(n):
    out = bytearray()
    while True:
        low, n = n & 0x7f, n >> 7
        out.append(low | (0x80 if n else 0))
        if not n:
            return bytes(out)


def step_of(name, text):
    return {'copy-work': {'copy': ['{sources}', '{work}.txt']}, 'rename': {'rename': ['{work}.txt', '{output}']},
            'copy-out': {'copy': ['{sources}', '{output}']}, 'section': {'section': 'said', 'text': text},
            'contains': {'contains': '{said}'}, 'cwd': {'run': ['tool', '{sources}', '{output}'], 'cwd': '{side}'},
            'run': {'run': ['tool', '{name}']}, 'bad-key': {'copy': ['{sources}', '{output}'], 'move': 'x'}}[name]


def made(draw):
    names, have = [], set()
    for _ in range(1 + next(draw) % 4):
        name = pick(draw, STEPS)
        needs = {'rename': 'work', 'contains': 'out'}.get(name)
        name = name if needs is None or needs in have else 'copy-out'
        have |= {'copy-work': {'work'}, 'rename': {'out'}, 'copy-out': {'out'}, 'section': {'out'}}.get(name, set())
        have -= {'work'} if name == 'rename' else set()
        names.append(name)
    text = pick(draw, ['{manifest:,}', '{said}', 'x' * (100 + next(draw) % 60)])
    return {'steps': names, 'text': text, 'side': pick(draw, ['sub', 'sub', 'nowhere']), 'said': pick(draw, SAID),
            'unstamped': next(draw) % 4 == 0, 'source': pick(draw, sorted(DATA)),
            'manifest': [pick(draw, ['first', 'second', 'third']) for _ in range(next(draw) % 3)]}


def texts(one):
    return {'{manifest:,}': ','.join(one['manifest']), '{said}': one['said']}.get(one['text'], one['text'])


def wanted(one, root, output):
    files, runs, kinds = {}, [], set()
    for name in one['steps']:
        if name == 'bad-key':
            return 'build.py: k: a step has no key move', files.get('out'), runs, kinds | {'bad-key'}
        if name == 'copy-work':
            files['work'] = DATA[one['source']]
        elif name == 'rename' and 'work' in files:
            files['out'] = files.pop('work')
            kinds.add('rename')
        elif name == 'copy-out':
            files['out'] = DATA[one['source']]
            kinds.add('copy')
        elif name == 'section' and one['unstamped']:
            kinds.add('unstamped')
        elif name == 'section':
            body = b'\x04said' + texts(one).encode('utf-8')
            files['out'] = files.get('out', b'') + b'\0' + leb_of(len(body)) + body
            kinds.add('section-long' if len(body) > 127 else 'section')
        elif name == 'contains' and one['said'].encode('utf-8') not in files.get('out', b'\0'):
            if 'out' not in files:
                return None, None, None, None
            return "build.py: %s does not hold '%s'" % (output, one['said']), files['out'], runs, kinds | {
                'contains-fail'}
        elif name == 'contains':
            kinds.add('contains-pass')
        elif name == 'cwd' and one['side'] == 'nowhere':
            return ('build.py: %s/nowhere is not there, and a step of k runs in it' % root.as_posix(),
                    files.get('out'), runs, kinds | {'cwd-gone'})
        elif name == 'cwd':
            runs.append((['tool', (root / one['source']).as_posix(), output], (root / 'sub').as_posix()))
            kinds.add('cwd-there')
        elif name == 'run':
            runs.append((['tool', 'k'], root.as_posix()))
            kinds.add('run-root')
    if 'out' not in files:
        return 'build.py: the steps of k wrote no out.bin', None, runs, kinds | {'wrote'}
    return None, files['out'], runs, kinds | {'valid'}


def built(build, one, root, folder):
    folder.mkdir(parents=True, exist_ok=True)
    output = (folder / 'out.bin').as_posix()
    steps = [step_of(name, one['text']) for name in one['steps']]
    mine = {'root': root.as_posix(), 'name': 'k', 'sources': [one['source']], 'work': (folder / 'w').as_posix(),
            'link': [], 'archives': [], 'include': [], 'manifest': one['manifest'], 'said': one['said'],
            'side': one['side']}
    spec = folder / 'spec.json'
    spec.write_text(json.dumps({'kind': {'steps': steps}, 'kind_name': 'k', 'values': mine, 'unset': {},
                                'unstamped': one['unstamped'], 'inputs': 0}), encoding='utf-8')
    runs = []
    build.run = lambda argv, where, env=None: runs.append((list(argv), Path(where).as_posix()))
    stop, _, _ = stopped(build.build_one, str(spec), ['steps', output])
    got = Path(output).read_bytes() if Path(output).is_file() else None
    return stop, got, runs, output


def faults_of(build, one, root, folder):
    output = (folder / 'out.bin').as_posix()
    stop, data, runs, kinds = wanted(one, root, output)
    if kinds is None:
        return [], set()
    got = built(build, one, root, folder)
    if got[:3] != (stop, data, runs):
        return ['%r gives %r, not %r' % (one['steps'], got[:3], (stop, data, runs))], kinds
    return [], kinds


def leb_faults(build, n):
    data = digests.gave(build.leb(n))
    kinds = {'leb-1'} if n < 128 else ({'leb-128'} if n == 128 else {'leb-wide'})
    value = sum((byte & 0x7f) << 7 * i for i, byte in enumerate(data))
    size = max(1, -(-n.bit_length() // 7))
    form = all(byte & 0x80 for byte in data[:-1]) and not data[-1] & 0x80 and len(data) == size
    return ([] if value == n and form else ['leb(%d) gives %s' % (n, data.hex())]), kinds


def forced():
    base = {'text': '{said}', 'side': 'sub', 'said': 'two', 'unstamped': False, 'source': 'data/one.txt',
            'manifest': ['first', 'second']}
    rows = [['copy-out'], ['copy-work', 'rename'], ['copy-out', 'section'], ['copy-out', 'contains'],
            ['copy-out', 'cwd'], ['run', 'copy-out'], ['copy-out', 'bad-key'], ['section'], ['run']]
    found = [dict(base, steps=row) for row in rows]
    found += [dict(base, steps=['copy-out', 'section'], unstamped=True), dict(base, steps=['copy-out', 'cwd'],
                                                                                 side='nowhere'),
              dict(base, steps=['copy-out', 'contains'], said='zeta'), dict(base, steps=['section'], text='x' * 130)]
    return found


def checked(shared, build, seeds, work, mode):
    root = work / 'root'
    for path, data in DATA.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(data)
    (root / 'sub').mkdir(exist_ok=True)
    faults, reach, count = {}, {}, 0
    lines, numbers = [], (0, 127, 128, 16383, 16384, (1 << 40) + 3)
    for number, one in enumerate(forced()):
        lines += ['input %d: %s' % (number, fault) for fault in faults_of(build, one, root, work / ('f%d' % number))[0]]
    for n in numbers:
        lines += ['leb %d: %s' % (n, fault) for fault in leb_faults(build, n)[0]]
    stop = early(RULE, mode, lines, KINDS, len(forced()) + len(numbers))
    if stop:
        return stop
    given = []
    digests.fresh()
    for seed in seeds:
        draw = drawn(seed)
        for _ in range(12):
            count += 1
            one, n = made(draw), pick(draw, [next(draw) % 128, 128, next(draw) % (1 << 40)])
            digests.seen(one, n)
            found, kinds = faults_of(build, one, root, work / ('k%d' % count))
            more, leb_kinds = leb_faults(build, n)
            faults.setdefault(seed, []).extend(found + more)
            for kind in kinds | leb_kinds:
                reach[kind] = reach.get(kind, 0) + 1
        given.append(digests.taken(work.resolve()))
    return report(RULE, seeds, faults, lines, reach, KINDS, len(forced()) + len(numbers), given)

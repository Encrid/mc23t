# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
NEW = chr(10)
OPTIONS = ('--debug', '--branches', '--leaks', '--break --masks all', '--build', '--sanitize', '--toolchain')
STOPS = ('"$BASE..$HEAD"', '${{ matrix.target }}', '"$TAG"', '$groups')
UNGATED = ('project.py fetch', 'project.py fetch --llvm', '.toolchain/tools/scope.py --changed x',
           'project.py join --out assets', '.toolchain/tools/repository.py')
NAMES = ('test', 'debug', 'break', 'branches', 'leaks')
TARGETS = ('x86_64-linux-gnu', 'aarch64-macos', 'x86_64-windows-gnu')
CUTS = {'no-order': ('return tuple(sorted(command.split()))', 'return tuple(command.split())'),
        'no-stop': ('''if any(char in word for char in '$"<`'):''', 'if False:'),
        'whole-doc': (r"return rest.split('\n## ')[0] if mark else ''", "return rest if mark else ''"),
        'no-section': (r"return rest.split('\n## ')[0] if mark else ''", 'return text'),
        'no-tool': (r'|\.toolchain/tools/analyze\.py', ''),
        'no-own': (r'|%s)\b', r'|%s(?!))\b'),
        'all-verbs': ('(?:check|test|pack)', r'\w+'),
        'no-lost': ('for gate in steps if gate not in gates]', 'for gate in []]'),
        'no-twice': ('if gates.count(gate) > 1]', 'if False]'),
        'no-step': ('if gate not in steps]', 'if False]'),
        'no-bare': ("if 'target' in row]", "if 'target' in row and 'gates' in row]"),
        'one-job': ("jobs.setdefault(row['target'], []).extend(row.get('gates', '').split())",
                    "jobs[row['target']] = row.get('gates', '').split()"),
        'target-first': ("KEY = r'^%s(?:- |  )(target|gates)", "KEY = r'^%s(?:- (?=target)|  )(target|gates)"),
        'no-gap': (r'(?:\1  .*|[ \t]*(?:#.*)?$)', r'\1  .*'),
        'no-note': (r'(?:\s#.*)?$', '$'),
        'each-target': (r"KEY = r'^%s(?:- |  )", r"KEY = r'^%s(?:- | +)")}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def shuffled(draw, items):
    return sorted(items, key=lambda _: next(draw))


def command(draw):
    if next(draw) % 6 == 0:
        return ['.toolchain/tools/analyze.py']
    if next(draw) % 6 == 0:
        return [pick(draw, ('tests/twin/lock.py', 'tools/reference.py'))] + ['.', '--other'][:next(draw) % 3]
    verb = pick(draw, ('check', 'test', 'test', 'pack'))
    words = []
    for _ in range(next(draw) % 3):
        words += [word for word in pick(draw, OPTIONS).split() if word not in words]
    return ['project.py', verb] + words


def spoken(draw, words, kinds):
    tail = []
    if words[0] == 'project.py' and next(draw) % 3 == 0:
        tail = [pick(draw, STOPS)]
        kinds.add('stop')
    return ' '.join(words + tail)


def workflow(draw, gated, kinds):
    lines = ['jobs:', '  gate:', '    steps:']
    for words in gated:
        if next(draw) % 2:
            lines.append('      - run: python %s' % spoken(draw, words, kinds))
        else:
            lines += ['      - run: |', '          echo start', '          python %s' % spoken(draw, words, kinds)]
    for _ in range(next(draw) % 3):
        lines.append('      - run: python %s' % pick(draw, UNGATED))
        kinds.add('ungated')
    return NEW.join(lines) + NEW


def span(draw, words, kinds):
    head, rest = (words[:2], words[2:]) if words[0] == 'project.py' else (words, [])
    mixed = shuffled(draw, rest)
    kinds |= {'order'} if mixed != rest and len(rest) > 1 else set()
    tail = []
    if next(draw) % 4 == 0:
        tail = [pick(draw, ('<target>', '<base>..HEAD'))]
        kinds.add('placeholder')
    return '`python %s`' % ' '.join(head + mixed + tail)


def document(draw, gated, kinds):
    listed, outside = [], []
    for words in gated:
        where = next(draw) % 4
        (listed if where else outside).append(words)
    has = next(draw) % 8 != 0
    kinds |= {'no-section'} if not has else set()
    parts = ['# Tests', '', 'The text %s.' % ' and '.join(span(draw, words, kinds) for words in outside), '']
    if has:
        parts += ['## The full gate', '', '| Command | Where |', '| --- | --- |']
        parts += ['| %s | here |' % span(draw, words, kinds) for words in listed]
    if next(draw) % 2:
        later = [words for words in gated if words not in listed]
        parts += ['', '## The settings', '', 'Also %s.' % ' '.join(span(draw, words, kinds) for words in later)]
        kinds |= {'later-section'} if later and has else set()
    kinds |= {'outside'} if outside else set()
    return NEW.join(parts) + NEW, (listed if has else [])


def made(draw):
    kinds, gated = set(), []
    for _ in range(1 + next(draw) % 5):
        words = command(draw)
        if not any(sorted(words) == sorted(one) for one in gated):
            gated.append(words)
    kinds |= {'tool'} if any(words[0].startswith('.toolchain') for words in gated) else set()
    kinds |= {'own'} if any(words[0].startswith('t') for words in gated) else set()
    count = 1 + next(draw) % 2
    texts = [workflow(draw, gated[at::count], kinds) for at in range(count)]
    doc, listed = document(draw, gated, kinds)
    missing = [' '.join(words) for words in gated if words not in listed]
    kinds |= {'missing'} if missing else {'listed'}
    want = ['docs/contributing/tests.md: The full gate does not name python %s' % one for one in sorted(missing)]
    return texts, doc, want, kinds


def jobs_of(draw, target, steps, kinds):
    gates = [gate for gate in shuffled(draw, steps) if next(draw) % 8]
    twice = pick(draw, steps) if next(draw) % 4 == 0 else None
    ghost = 'ghost' if next(draw) % 4 == 0 else None
    gates += ([twice] if twice else []) + ([ghost] if ghost else [])
    at = next(draw) % (len(gates) + 1)
    jobs = [part for part in (gates[:at], gates[at:]) if part]
    kinds |= {'split'} if len(jobs) > 1 else set()
    kinds |= {'ghost'} if ghost else set()
    return jobs, gates


def row_of(keys):
    return [('            ' if at else '          - ') + key for at, key in enumerate(keys)]


def parted_by(draw, lines, kinds):
    if next(draw) % 4 == 0:
        lines.insert(len(lines) - 1, ['', '# a note', '    # a note'][next(draw) % 3])
        kinds.add('gap')
    if next(draw) % 4 == 0:
        lines[0] += '  # a note'
        kinds.add('note')
    return lines


def laid(draw):
    steps = sorted({pick(draw, NAMES) for _ in range(1 + next(draw) % 5)})
    kinds, lines, lost, twice, ghosts = set(), ['jobs:', '  gate:', '      matrix:', '        include:'], [], [], []
    for target in TARGETS[:1 + next(draw) % 3]:
        jobs, gates = jobs_of(draw, target, steps, kinds)
        if not jobs or next(draw) % 8 == 0:
            jobs, gates = [], []
            lines += row_of(['target: ' + target, 'runner: r'] + ['gates:'] * (next(draw) % 2))
            kinds.add('bare')
        for job in jobs:
            keys = shuffled(draw, ['target: ' + target, 'runner: r', 'gates: ' + ' '.join(job)])
            kinds |= {'gates-first'} if keys[0].startswith('gates') else set()
            lines += parted_by(draw, row_of(keys), kinds)
        ghosts += ['w.yml: no step runs the gate ghost of ' + target] if 'ghost' in gates else []
        lost += ['w.yml: no job of %s runs the gate %s' % (target, gate) for gate in steps if gate not in gates]
        twice += ['w.yml: %s runs the gate %s %d times' % (target, gate, gates.count(gate)) for gate in steps
                  if gates.count(gate) > 1]
    lines += ['    steps:'] + ["      - if: ${{ contains(steps.scope.outputs.gates, '%s') }}" % gate for gate in steps]
    if next(draw) % 2:
        lines += ['      - uses: a/b', '        with:', '          target: none']
        kinds.add('with')
    kinds |= ({'lost'} if lost else set()) | ({'twice'} if twice else set())
    kinds |= set() if lost + twice + ghosts else {'whole'}
    return NEW.join(lines) + NEW, sorted(lost + twice + ghosts), kinds


def laid_checked(faults, seeds):
    reach, failed = dict.fromkeys(('split', 'ghost', 'lost', 'twice', 'whole', 'bare', 'gates-first', 'gap', 'with', 'note'), 0), 0
    given = []
    for seed in seeds:
        digests.at(seed)
        draw, lines = drawn(seed), []
        for _ in range(64):
            text, want, kinds = laid(draw)
            given.append((seed, text))
            for name in kinds:
                reach[name] += 1
            got = digests.gave(sorted(faults('w.yml', text)))
            lines += ['%r gives %s, not %s' % (text, got, want)] if got != want else []
        failed += 1 if lines else 0
        for line in lines[:3]:
            print('seed %d: the jobs: %s' % (seed, line))
    for name, count in reach.items():
        print('the reach of %s: %d' % (name, count))
    print(digests.by_seed(seeds, given))
    print('the jobs: %d seeds, %d fail' % (len(seeds), failed))


def checked(faults, seeds):
    reach, failed, given = {}, 0, []
    for seed in seeds:
        digests.at(seed)
        draw, lines = drawn(seed), []
        for _ in range(64):
            texts, doc, want, kinds = made(draw)
            given.append((seed, texts, doc))
            for name in kinds:
                reach[name] = reach.get(name, 0) + 1
            got = digests.gave(faults(texts, doc))
            lines += ['%r and %r give %s, not %s' % (texts, doc, got, want)] if got != want else []
        failed += 1 if lines else 0
        for line in lines[:3]:
            print('seed %d: the full gate: %s' % (seed, line))
    for name in ('listed', 'missing', 'stop', 'order', 'placeholder', 'outside', 'no-section',
                 'later-section', 'tool', 'own', 'ungated'):
        print('the reach of %s: %d' % (name, reach.get(name, 0)))
    print(digests.by_seed(seeds, given))
    print('the full gate: %d seeds, %d fail' % (len(seeds), failed))


def main():
    root = Path(sys.argv[1])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    source = (tools / 'workflows.py').read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of workflows.py to change' % mode)
            text = text.replace(old, new)
        space = {'__name__': 'workflows'}
        exec(compile(text, str(tools / 'workflows.py'), 'exec'), space)
        checked(space['gate_faults'], seeds)
        laid_checked(space['job_faults'], seeds)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded()
    main()

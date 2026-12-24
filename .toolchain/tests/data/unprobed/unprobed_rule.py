# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import hashlib
import io
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules

TOOL, BRANCHES, SCAN = ('.toolchain/tools/%s.py' % name for name in ('unprobed', 'branches', 'scan'))
IF, BRANCH = 'int f%d(int x) { if (x) { return 1; } return 0; }\n', '(func (block local.get 0 %s))\n'
CONDITIONS = {'if': IF, 'while': 'int f%d(int x) { while (x) { x--; } return 0; }\n',
              'for': 'int f%d(int x) { for (;x;) { x--; } return 0; }\n',
              'switch': 'int f%d(int x) { switch (x) { default: return 0; } }\n',
              'and': 'int f%d(int x) { return x && g(); }\n', 'or': 'int f%d(int x) { return x || g(); }\n',
              'ternary': 'int f%d(int x) { return x ? 2 : 3; }\n',
              'between separators': 'int f%d(int x) { return x > 1\'000 && x < 2\'000; }\n',
              'after a splice': '#define N%d 1 \\\n + 1\nint h(int x) { if (x) { return 1; } return 0; }\n'}
STOP = 'git did not tell the files that it ignores: '
PLAIN = {'nothing': 'int v%d;\n', 'a comment': '// if (x) or y ? 1 : 2\n/* while (x) */ int v%d;\n',
         'a string': 'const char *t%d = "if (x) && y ?";\n', 'a directive': '#if defined(A) && B > %d\n#endif\nint v;\n',
         'a macro': '#define M%d(x) \\\n    ((x) ? 1 : 2)\nint v;\n',
         'a static_assert': 'static_assert(sizeof(int) == 4 &&\n    %d >= 0);\n'}
OTHER = {'(if': '(func (if $out (local.get 0) (then)))\n', 'br_if': BRANCH % 'br_if 0', 'br_table': BRANCH % 'br_table 0 0',
         'no branch': BRANCH % 'drop'}
TARGETS = {'x86_64-one': {'system': 'one'}, 'x86_64-two': {'system': 'two'}, 'x86_64-three': {'system': 'three'}}
KINDS = ('program', 'library', 'guest', 'bundle')
CUTS = {'no-headers': (BRANCHES, '    if headers:\n', '    if False:\n'),
        'every-source': (BRANCHES, 'picked=unprobed.tests_reading(root, headers)', "picked=lambda *_: True"),
        'no-tested': (BRANCHES, 'tests=rewrite.EVERY', 'tests=True'),
        'every-table': (BRANCHES, "root, headers))], headers)", 'root, headers))])'),
        'only-c': (BRANCHES, "if path.endswith('.h')}\n    if", "if path.endswith('.hh')}\n    if"),
        'no-src': (TOOL, "source.startswith('tests/') and ", ''),
        'no-rows': (BRANCHES, 'values, missing.difference(*found.values()))', 'values, set())'),
        'no-elsewhere': (TOOL, 'missing and missing & elsewhere(config, values)', 'set()'),
        'one-target': (TOOL, 'for name, row in config[\'targets\'].items()\n             if name != here]',
                       'for name, row in list(config[\'targets\'].items())[:2]\n             if name != here]'),
        'no-part': (TOOL, "'.inc', ", ''),
        'any-file': (TOOL, ' if path.endswith(KNOWN)]', ']'),
        'no-ignore': (TOOL, 'if path not in left_out and', 'if'),
        'reads-git': (TOOL, " and '.git' not in path.split('/')]", ']'),
        'no-status': (TOOL, '    if done.returncode:', '    if False:'),
        'foreign-ignore': (TOOL, '    every = kept_files(root)', "    every = [path for path in files(root, [top + '/**/*' for top in KEPT]) if path.endswith(KNOWN)]"),
        'no-separator': (SCAN, r"|\b[0-9](?:\'?[\w.])*", ''),
        'no-foreign': (TOOL, 'found = set(todo)', 'found = set()'),
        'no-foreign-header': (TOOL, 'found | more, left - more', 'found, left - more'),
        'one-foreign-header': (TOOL, 'todo + sorted(more)', 'todo'),
        'part-of-a-name': (TOOL, "('/' + path).endswith('/' + name)", 'path.endswith(name)'),
        'every-foreign': (TOOL, 'return found & missing', 'return missing'),
        'no-here': (TOOL, ' - compiled(config, values, {}, memo)', ''),
        'no-each': (TOOL, " or 'each' not in config['kinds'][artifact['kind']]:", ':'),
        'every-target': (TOOL, "if 'target' in artifact or 'each'", "if 'each'"),
        'no-closure': (TOOL, 'scan.reached(first, folders, memo) or [first]', '[first]'),
        'no-unknown': (TOOL, 'scan.reached(first, folders, memo) or [first]', 'scan.reached(first, folders, memo) or ()'),
        'unknown-unread': (TOOL, 'any(one is None or not', 'any(one is not None and not'),
        'no-folders': (TOOL, "folders = [scan.full(root / folder) for folder in expanded(artifact.get('include', []), "
                       "mine)]", 'folders = []'),
        'no-include': (TOOL, "KEPT = ('src', 'include')", "KEPT = ('src',)"),
        'comments': (TOOL, "scan.COMMENT.sub(b' ', scan.SPLICE.sub(b'', text))", "scan.SPLICE.sub(b'', text)"),
        'splices': (TOOL, "scan.SPLICE.sub(b'', text)", 'text'),
        'directives': (TOOL, "LINES.sub(b'', bare)", 'bare'),
        'asserts': (TOOL, "STATIC.sub(b' ', LINES.sub(b'', bare))", "LINES.sub(b'', bare)"),
        'no-words': (TOOL, r"\b(?:if|while|for|switch)\s*\(|", ''),
        'no-if': (TOOL, r'(?:if|while|', '(?:while|'), 'no-while': (TOOL, 'if|while|', 'if|'),
        'no-for': (TOOL, 'while|for|', 'while|'), 'no-switch': (TOOL, r'for|switch)', 'for)'),
        'no-and': (TOOL, r'|&&|\|\||\?', r'|\|\||\?'), 'no-or': (TOOL, r'|&&|\|\||\?', r'|&&|\?'),
        'no-ternary': (TOOL, r'|&&|\|\||\?', r'|&&|\|\|'), 'no-wat-if': (TOOL, r'|\(if\b', ''),
        'no-br-if': (TOOL, 'br_(?:if|table)', 'br_table'), 'no-br-table': (TOOL, 'br_(?:if|table)', 'br_if')}
rules.CUTS = CUTS


def text_of(draw, forms, reached):
    form = rules.pick(draw, sorted(forms))
    reached.append('the form %s' % form)
    text = forms[form]
    return text % (next(draw) % 90) if '%d' in text else text


def made_file(draw, one, path, headers):
    good = next(draw) % 3 > 0
    forms = OTHER if path.endswith('.wat') else CONDITIONS if good else PLAIN
    taken = sorted({rules.pick(draw, headers) for _ in range(next(draw) % 3)}) if headers else []
    taken = [] if path.endswith('.wat') else taken
    lines = ['#include %s\n' % ('"%s"' if next(draw) % 2 else '<%s>') % (Path(name).name if next(draw) % 2 else name[8:]) for name in taken]
    text = text_of(draw, forms, one['reached'])
    if not path.endswith('.wat') and next(draw) % 8 == 0:
        lines.append('#if 0\n#include (A)\n#endif\n')
        one['unknown'].add(path)
    one['files'][path] = ''.join(lines) + text
    one['includes'][path] = taken
    if text not in (OTHER['no branch'],) and forms is not PLAIN:
        one['conditions'].add(path)


def project(draw, place):
    one = {'left_out': {}, 'notes': {}, 'files': {}, 'includes': {}, 'conditions': set(), 'unknown': set(), 'reached': []}
    headers = []
    for number in range(2 + next(draw) % 5):
        path = 'include/%s%s%d.h' % (rules.pick(draw, ('', '', 'x/')), ('h', 'sh')[number % 2], number // 2)
        made_file(draw, one, path, headers[:])
        headers.append(path)
    names = ['src/a.c', 'src/b.c', 'src/one/s.c', 'src/two/s.c', 'src/two/t.c', 'src/w.wat', 'src/two/v.wat', 'src/c.cpp', 'src/two/d.cpp', 'src/alone.c',
             'src/three/s.c', 'src/three/u.c']
    ends = ('.inc', '.cc', '.cxx', '.hh', '.hpp', '.hxx', '.inl', '.ipp', '.tpp')
    names += ['src/two/part' + ends[place % len(ends)]] + ['tests/%s.c' % name for name in ('p', 'q', 'r', 's')]
    for path in names:
        if next(draw) % 5:
            made_file(draw, one, path, headers)
    # A file of no language that the build knows can hold the words of a condition and of an include.
    if next(draw) % 2:
        path = rules.pick(draw, ('src/notes.md', 'src/one/table.toml', 'include/list.txt'))
        one['notes'][path] = '#include "%s"\n%s' % (rules.pick(draw, headers)[8:], IF % 1)
        one['reached'].append('a file of no known language')
    if place < 2:
        stored(draw, one, headers, place)
    one['stops'] = place == 2
    one['here'] = rules.pick(draw, sorted(TARGETS))
    rows = [artifact_of(draw, number) for number in range(2 + next(draw) % 5)]
    one['artifacts'] = [row for row in rows if matched(one, row, row.get('target', one['here']))]
    return one


def stored(draw, one, headers, place):
    if place:
        one['conditions'].add('src/dep/d.c')
        one['files']['src/dep/d.c'], one['includes']['src/dep/d.c'] = IF % 1, []
        one['reached'].append('a repository in the repository')
    one['conditions'].add('src/two/kept_made.cpp')
    one['files']['src/two/kept_made.cpp'], one['includes']['src/two/kept_made.cpp'] = 'if (x)', []
    text = ''.join('#include "%s"\n' % name[8:] for name in headers) + IF % (next(draw) % 90)
    one['left_out'] = {'src/built/a.cpp': text, 'src/one/b_made.cpp': text, 'include/made.h': text}
    one['reached'].append('files that git ignores')


def written(base, one):
    rules.written(base, {**one['files'], **one['left_out'], **one['notes']})
    if one['left_out']:
        (base / '.gitignore').write_text('/src/built/\n*_made.cpp\n/include/made.h\n', encoding='utf-8')
        # Git writes the message of a commit into a file with the name of the branch, here .git/logs/refs/heads/topic.c.
        inner = [('src/dep', 'init', '-q', '-b', 'topic.c'), ('src/dep', 'add', 'd.c'), (
            'src/dep', '-c', 'user.name=c23', '-c', 'user.email=c23@example.com', '-c', 'commit.gpgsign=false', 'commit',
            '-q', '-m', 'why?')] * ('src/dep/d.c' in one['files'])
        own = [('.', 'init', '-q'), ('.', 'add', '-f', 'src/two/kept_made.cpp')]
        for folder, *words in inner + own + [('.', '-c', 'advice.addEmbeddedRepo=false', 'add', 'src/dep')] * bool(inner):
            subprocess.run(['git', '-C', str(base / folder), *words], check=True, capture_output=True)
    if one['stops']:
        one['reached'].append('a repository that git cannot read')
        (base / '.git').write_text('gitdir: gone\n', encoding='utf-8')
    return base


def artifact_of(draw, number):
    sources = sorted({rules.pick(draw, ('src/a.c', 'src/b.c', 'src/{system}/*.c', 'src/{system}/s.c', 'src/{system}/*.wat',
                                        'src/w.wat', 'tests/p.c', 'tests/q.c', 'tests/r.c', 'tests/s.c'))
                      for _ in range(1 + next(draw) % 3)})
    row = {'name': 'art%d' % number, 'kind': rules.pick(draw, KINDS), 'sources': sources,
           'include': ['include', 'include/x']}
    return dict(row, target='x86_64-two') if next(draw) % 3 == 0 else row


def closed(one, starts):
    seen, todo = set(), list(starts)
    while todo:
        path = todo.pop()
        if path not in seen:
            seen.add(path)
            todo += one['includes'][path]
    return seen


def known(one, starts):
    whole = [closed(one, [path]) for path in starts]
    return set().union(*({path} if all_read & one['unknown'] else all_read for path, all_read in zip(starts, whole)))


def matched(one, row, target):
    found = set()
    for pattern in row['sources']:
        top, _, tail = pattern.replace('{system}', TARGETS[target]['system']).partition('*')
        found |= {path for path in one['files'] if path == top or (tail and path.startswith(top) and path.endswith(tail))}
    return found


def compiled_by(one, target):
    rows = [row for row in one['artifacts'] if 'target' not in row and row['kind'] != 'bundle']
    return set().union(*(matched(one, row, target) for row in rows))


def wanted(one):
    here = compiled_by(one, one['here'])
    dumped = {path for path in here if path.startswith('src/') and path.endswith('.c')}
    probed = closed(one, dumped) & one['conditions']
    kept = {path for path in one['files'] if not path.startswith('tests/')}
    headers = {path for path in one['conditions'] & kept - probed if path.endswith('.h')}
    tests = {path for path in here if path.startswith('tests/') and closed(one, [path]) & (headers | one['unknown'] if headers else headers)}
    more = closed(one, tests) & headers
    left = one['conditions'] & kept - probed - more
    other = set().union(*(known(one, sorted(compiled_by(one, name))) for name in TARGETS if name != one['here']))
    other -= known(one, sorted(here))
    reached = ['a header that only a test reads'] * bool(more) + ['a header that no file reads'] * bool(headers - more)
    reached += ['a file of a different target'] * bool(left & other) + ['no missing file'] * (not left)
    reached += ['a test whose includes are not known'] * bool({path for path in tests if closed(one, [path]) & one['unknown']})
    strange = closed(one, {path for path in kept if not path.endswith(('.c', '.h'))})
    reached += ['a header that only a different language reads'] * bool({path for path in left & strange if path.endswith('.h')})
    reached += ['a source that nothing compiles'] * bool({path for path in left - other if path.endswith('.c')})
    reached += ['a part of a source'] * ('src/two/part.inc' in left - other)
    reached += ['a file of a different language'] * bool({path for path in left - other if path.endswith('.wat')})
    reached += ['a test that reads no such header'] * bool(headers and {
        path for path in here if path.startswith('tests/')} - tests)
    return probed, (probed | more, sorted(tests), {
        path: ('elsewhere' if path in other else 'unprobed', path in strange) for path in sorted(left)}), reached


def answered(branches, one, root, probed):
    rewrite, dumped = branches.rewrite, []
    rewrite.dumps = lambda top, jobs, width, folder, use, mark=None: (range(len(jobs)), {
        at: use(top, source, dumped.append(source)) for at, (source, _) in enumerate(jobs)})
    branches.walked = lambda top, path, tree, cut_files: types.SimpleNamespace(
        skips={}, decided={}, edits={name: {path: path} for name in closed(one, [path]) & one['conditions']})
    rewrite.build.graphed = lambda *given: []
    config = {'kinds': {kind: dict({'output': '{name}'}, **{} if kind == 'bundle' else {'each': {}}) for kind in KINDS},
              'targets': TARGETS, 'artifact': one['artifacts'],
              'rewrite': {'dump': ['zig', 'cc', '{include}', '-o', '{work}.dump', '{source}']}}
    values = {'root': root.as_posix(), 'build': (root / 'build').as_posix(), 'out': (root / 'build/out').as_posix(),
              'target': one['here'], 'jobs': 1, **TARGETS[one['here']]}
    found = {'edits': {path: {'src': 'src'} for path in probed}, 'skips': {}, 'decided': {}}
    rows = branches.headers_probed(config, values, found, ())
    changed = sorted(path for path in probed if found['edits'].get(path) != {'src': 'src'})
    return (set(found['edits']), sorted(set(dumped)), {
        path: (row['kind'], row['foreign']) for path, (row,) in rows.items()}), changed


def judged(branches, one, root):
    probed, want, _ = wanted(one)
    verdict, said = rules.stopped(answered, branches, one, root, probed)
    if one['stops']:
        good = verdict == 'stops' and STOP in str(said)
        return [] if good else ['with no answer of git: %s %s' % (verdict, said)]
    if verdict != 'gives':
        return ['%s: %s' % (verdict, said)]
    got, changed = said
    names = ('the probed files', 'the dumped tests', 'the files with no probe')
    faults = ['%s are %s, not %s' % (name, sorted(have.items()) if isinstance(have, dict) else sorted(have),
                                     sorted(must.items()) if isinstance(must, dict) else sorted(must))
              for name, have, must in zip(names, got, want) if have != must]
    return faults + ['the tests change the probes of %s' % ' '.join(changed)] * bool(changed)


def run_mode(branches, made):
    reach, failed = {}, 0
    for seed, projects in made:
        found = [line for root, one in projects for line in judged(branches, one, root)]
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        for _, one in projects:
            rules.counted(reach, one['reached'] + wanted(one)[2])
    print('inputs: ' + ' '.join(hashlib.sha256(repr([sorted(one['files'].items()) + one['artifacts'] + [one['here']]
                                                     for _, one in projects]).encode()).hexdigest()[:16]
                                for _, projects in made))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the files with no probe: %d seeds, %d fail' % (len(made), failed))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw, projects = rules.drawn(seed), []
        for number in range(24):
            one = project(draw, number)
            projects.append((written(work / ('%d-%d' % (seed, number)), one), one))
        made.append((seed, projects))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            branches = __import__('branches')
            with contextlib.redirect_stdout(out):
                run_mode(branches, made)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    main()

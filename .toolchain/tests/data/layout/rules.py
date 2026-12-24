# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import functools
import importlib.abc
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
LY = '.toolchain/tools/layout.py'
CUTS = {'no-needed': (LY, "    found = ['%s: the layout needs this file' % path for path in needed + readmes "
                      "if path not in paths]", '    found = []'),
        'no-without': (LY, "    off = {path for name in check.get('without', []) for path in SWITCHED.get(name, ())}",
                       '    off = set()'),
        'no-files': (LY, " + tuple(check.get('files', []))", ''),
        'no-readmes': (LY, 'for path in needed + readmes if path not in paths]',
                       'for path in needed if path not in paths]'),
        'no-folder': (LY, "folder in FOLDERS\n", "folder in ()\n"),
        'no-parts-check': (LY, '    build.check_parts(settings)\n', ''),
        'no-allow': (LY, '        if not allowed.fullmatch(path):', '        if False:'),
        'no-third': (LY, "        if path.startswith('third_party/'):\n            continue",
                     "        if False:\n            continue"),
        'no-inside': (LY, "    inside = ''.join('|%s/.+' % re.escape(folder) for folder in folders)",
                      "    inside = ''"),
        'no-guides': (LY, 'map(re.escape, NEEDED + needed + guides)', 'map(re.escape, NEEDED + needed)'),
        'loose-runtime': (LY, r'\.toolchain/runtime/[^/]+\.[ch]', r'\.toolchain/runtime/.+'),
        'loose-docs': (LY, 'docs/(?!contributing/|extern/|intern/|tools/).+', 'docs/.+'),
        'no-snake': (LY, 'if name not in DOTTED and not SNAKE.fullmatch(name)', 'if False'),
        'no-dotted': (LY, 'if name not in DOTTED and not SNAKE', 'if not SNAKE'),
        'no-reuse': (LY, ' and not REUSE.fullmatch(path)]', ']'),
        'no-made': (LY, "        if MADE.fullmatch(path.rsplit('/', 1)[-1]):", '        if False:'),
        'no-mirror': (LY, "            if mirror not in paths:\n                found.append('%s: no document",
                      "            if False:\n                found.append('%s: no document"),
        'no-orphan': (LY, 'if re.fullmatch(DOCUMENT, path) and path not in described]', 'if False]'),
        'no-first': (LY, "split('\\n')[0] != '# ' + described[mirror]:",
                     "split('\\n')[0] != '# ' + described[mirror] and False:"),
        'no-gitkeep': ('.toolchain/tools/shared.py', " or path.endswith('/.gitkeep'):", ':')}
TARGETS = '[project]\nname = "p"\ntargets = ["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", ' \
          '"x86_64-windows-gnu", "aarch64-windows-gnu"]\n'
WORKFLOWS = tuple('.github/workflows/%s.yml' % name for name in ('ci', 'release', 'cla', 'warm', 'pull_request'))
GUIDES = tuple('docs/contributing/%s.md' % name for name in (
    'agreement', 'coding_style', 'coding_style_python', 'commits', 'decisions', 'documentation_style', 'needs',
    'pull_request', 'tests'))
LICENSE = 'LICENSES/AGPL-3.0-only.txt'
BASE = WORKFLOWS + ('.gitattributes', '.gitignore', 'cla.md', LICENSE, 'project.py', '.toolchain/project.toml',
                    'readme.md') + GUIDES
OFF = {'cla': ('.github/workflows/cla.yml', 'cla.md', 'docs/contributing/agreement.md'), 'license': (LICENSE,),
       'workflows': WORKFLOWS}
LOWER = 'abcdefghijklmnopqrstuvwxyz0123456789'
SIDES = {'src': 'docs/intern', 'include': 'docs/extern', 'tools': 'docs/tools'}
NAMES = ('a', 'b_c', 'x9', 'net', 'video')


def drawn(seed):
    state = seed or 1
    for _ in range(8):
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def bit(draw, size):
    return (next(draw) >> 11) % size


def pick(draw, items):
    return items[bit(draw, len(items))]


class Tools(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, folder):
        self.folder, self.texts = folder, {}

    def find_spec(self, name, path, target=None):
        file = self.folder / (name + '.py')
        return importlib.util.spec_from_loader(name, self, origin=str(file)) if file.is_file() else None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        file = self.folder / (module.__name__ + '.py')
        module.__file__ = str(file)
        text = self.texts.get(file.name) or file.read_text(encoding='utf-8')
        exec(compiled(text, str(file)), module.__dict__)


@functools.cache
def compiled(text, name):
    return compile(text, name, 'exec')


def loaded(root, finder, mode):
    for name in [name for name in sys.modules if (finder.folder / (name + '.py')).is_file()]:
        del sys.modules[name]
    finder.texts = {}
    if mode in CUTS:
        where, old, new = CUTS[mode]
        text = (root / where).read_text(encoding='utf-8')
        if old not in text:
            print('the cut %s finds no text of %s to change' % (mode, where))
        finder.texts[Path(where).name] = text.replace(old, new)
    return __import__('layout')


def stopped(call, *args):
    try:
        return 'gives', digests.gave(call(*args))
    except SystemExit as stop:
        text, head = str(stop.code), Path(sys.argv[0]).name + ': '
        return 'stops', digests.gave(text[len(head):] if text.startswith(head) else text)
    except Exception as error:
        return 'crashes', '%s: %s' % (type(error).__name__, error)


def once(given, key, make):
    if key not in given:
        given[key] = make()
    return given[key]


def counted(reach, kinds):
    for kind in kinds:
        reach[kind] = reach.get(kind, 0) + 1


def judged(found, seed, line, kinds):
    reach, failed, faults = found
    if seed == 'forced':
        faults += [line] if line else []
        return
    if line:
        failed.add(seed)
        print('seed %d: %s' % (seed, line))
    counted(reach, kinds)


def project_made(base, check, parts, docs):
    lines = [TARGETS, '[check]'] + ['%s = [%s]' % (key, ', '.join('"%s"' % one for one in check[key]))
                                    for key in sorted(check)]
    for name, (uses, folder) in parts.items():
        lines.append('[parts.%s]\nname = "%s"\nfolder = "%s"\nuses = [%s]\nthird_party = []' % (
            name, name.upper(), folder, ', '.join('"%s"' % one for one in uses)))
    files = {'.toolchain/project.toml': '\n'.join(lines) + '\n'}
    files.update({path: first + '\n' for path, first in docs.items()})
    for name, text in files.items():
        (base / name).parent.mkdir(parents=True, exist_ok=True)
        (base / name).write_text(text, encoding='utf-8', newline='\n')
    return base


def needs_drawn(draw):
    check = {'without': [name for name in ('cla', 'license', 'workflows') if bit(draw, 3) == 0],
             'files': [name for name in ('plugin.json', 'content/a.map') if bit(draw, 2)]}
    parts = {name: ([], name) for name in ('a', 'b_c') if bit(draw, 2)}
    if parts and bit(draw, 2) == 0:
        user = pick(draw, list(parts))
        parts[user][0].append(pick(draw, ['gone', 'zz'] + [name for name in parts if name != user]))
    off = {path for name in check['without'] for path in OFF[name]}
    wanted = [path for path in BASE if path not in off] + check['files']
    wanted += ['docs/usage/%s.md' % folder for _, folder in parts.values()]
    paths = {path for path in wanted if bit(draw, 4)} | {path for path in sorted(off) if bit(draw, 2)}
    paths |= {'.toolchain/tools/check.py'} if bit(draw, 2) else {'src/a.c'}
    return check, parts, paths


def needs_wanted(check, parts, paths):
    for name, (uses, _) in parts.items():
        for other in uses:
            if other not in parts:
                return ('stops', 'no part %s; the parts: %s' % (other, ' '.join(parts))), {'stop'}
    off = {path for name in check['without'] for path in OFF[name]}
    readmes = ['docs/usage/%s.md' % folder for _, folder in parts.values()]
    wanted = [path for path in BASE if path not in off] + check['files'] + readmes
    found = sorted('%s: the layout needs this file' % path for path in wanted if path not in paths)
    tools = any(path.split('/')[:2] == ['.toolchain', 'tools'] and path.count('/') >= 2 for path in paths)
    found += [] if tools else ['.toolchain/tools/: the layout needs this folder']
    kinds = {'needed'} if any(path in BASE and path not in paths for path in wanted) else set()
    kinds |= {'switched'} if any(path not in paths for path in off) else set()
    kinds |= {'file'} if any(path not in paths for path in check['files']) else set()
    kinds |= {'readme'} if any(path not in paths for path in readmes) else set()
    return ('gives', sorted(found)), kinds | (set() if tools else {'folder'})


def needs(layout, given, seeds, work):
    found, made = ({}, set(), []), once(given, 'needs', lambda: needs_made(seeds, work))
    given['drawn'] = [(seed, check, parts, paths) for seed, _, check, parts, paths in made]
    for seed, base, check, parts, paths in made:
        digests.at(seed)
        want, kinds = needs_wanted(check, parts, paths)
        got = stopped(lambda: sorted(fault for fault in layout.faults(base, set(paths))
                                     if fault.endswith((': the layout needs this file', 'needs this folder'))))
        line = 'the needs: %s with %s gives %r, not %r' % (sorted(paths), check, got, want) if got != want else ''
        judged(found, seed, line, kinds)
    return found[0], len(found[1]), found[2]


FORCED_NEEDS = (({'without': [], 'files': []}, {'a': (['gone'], 'a')}, set(BASE)),
                ({'without': ['cla'], 'files': ['plugin.json']}, {'a': ([], 'a'), 'b_c': (['a'], 'b_c')},
                 set(BASE) - set(OFF['cla']) - {'readme.md'}))


def needs_made(seeds, work):
    made = []
    for seed in seeds:
        draw = drawn(seed)
        for index in range(3):
            check, parts, paths = needs_drawn(draw)
            base = project_made(work / 'needs' / ('s%d_%d' % (seed, index)), check, parts, {})
            made.append((seed, base, check, parts, paths))
    for index, (check, parts, paths) in enumerate(FORCED_NEEDS):
        made.append(('forced', project_made(work / 'needs' / ('f%d' % index), check, parts, {}), check, parts, paths))
    return made


def allowed_model(path, check):
    parts, name = path.split('/'), path.rsplit('/', 1)[-1]
    if path in BASE or path in check.get('files', []) or path in ['docs/contributing/' + one
                                                                 for one in check.get('guides', [])]:
        return True
    if any(path.startswith(folder + '/') for folder in check.get('folders', [])):
        return True
    if path in ('architecture.md', 'docs/contributing/coding_style_cxx.md', 'REUSE.toml',
                '.github/workflows/toolchain.yml', '.toolchain/toolchain.toml', '.toolchain/header.txt',
                '.toolchain/graph.zig', 'docs/extern/.gitkeep', 'docs/intern/.gitkeep', 'include/.gitkeep'):
        return True
    if parts[0] in ('src', 'tools') and len(parts) > 1:
        return True
    if parts[0] == 'include' and len(parts) > 1 and name.endswith(('.h', '.hpp')) and name not in ('.h', '.hpp'):
        return True
    if parts[0] == 'docs' and len(parts) > 2 and parts[1] in ('extern', 'intern', 'tools'):
        return name.endswith('.md')
    if parts[0] == 'docs' and len(parts) > 1:
        return parts[1] != 'contributing'
    if parts[0] == 'LICENSES' and len(parts) == 2:
        return name.endswith('.txt') and all(char.isascii() and (char.isalnum() or char in '.+-') for char in name)
    return parts[0] == '.toolchain' and (
        (parts[1:2] == ['tools'] and len(parts) == 3 and name.endswith('.py'))
        or (parts[1:2] == ['config'] and len(parts) > 2 and name.endswith('.toml'))
        or (parts[1:2] == ['docs'] and len(parts) == 3 and name.endswith('.md'))
        or (parts[1:2] == ['runtime'] and len(parts) == 3 and name.endswith(('.c', '.h'))))


SHAPES = ('src/{d}/{n}.c', 'include/{n}.h', 'include/{n}.hpp', 'include/{n}.c', 'tools/{n}', '.toolchain/tools/{n}.py',
          '.toolchain/tools/{d}/{n}.py', '.toolchain/config/{n}.toml', '.toolchain/config/{d}/{n}.toml',
          '.toolchain/docs/{n}.md', '.toolchain/runtime/{n}.c', '.toolchain/runtime/{n}.h',
          '.toolchain/runtime/{n}.txt', '.toolchain/runtime/{d}/{n}.c', 'docs/{d}/{n}.md', 'docs/{n}.md',
          'docs/intern/{n}.c.md', 'docs/contributing/{n}.md', 'docs/contributing/timings.md', 'LICENSES/MIT.txt',
          'REUSE.toml', 'architecture.md', '{n}.md', 'notes.txt', '.github/workflows/toolchain.yml',
          '.github/workflows/{n}.yml', 'include/.gitkeep', 'docs/extern/.gitkeep', 'content/{d}/{n}.map',
          'plugin.json', 'third_party/{d}/{n}.exe', 'third_party/{n}', '.toolchain/graph.zig', 'docs/usage/{n}.md')


def allowed_drawn(draw):
    check = {'folders': ['content'] if bit(draw, 2) else [], 'guides': ['timings.md'] if bit(draw, 2) else [],
             'files': ['plugin.json'] if bit(draw, 2) else []}
    paths = {pick(draw, SHAPES).format(d=pick(draw, NAMES), n=pick(draw, NAMES)) for _ in range(24)}
    paths |= {pick(draw, CHECKED).format(d=pick(draw, NAMES), n=pick(draw, NAMES)) for _ in range(4)}
    return check, paths | {pick(draw, BASE)}


CHECKED = ('docs/contributing/timings.md', 'docs/contributing/timings.md', 'content/{d}/{n}.map', 'plugin.json',
           'docs/contributing/{n}.md')
FORCED_PATHS = {'docs/contributing/timings.md', 'content/x/a.map', 'plugin.json', 'docs/contributing/notes.md',
                '.toolchain/runtime/notes.txt', 'third_party/x/y.exe', 'notes.txt'}
FORCED_ALLOWED = (({'folders': ['content'], 'guides': ['timings.md'], 'files': ['plugin.json']}, FORCED_PATHS),
                  ({'folders': [], 'guides': [], 'files': []}, FORCED_PATHS))


def allowed_kinds(path, check, good):
    kinds = {'third'} if path.startswith('third_party/') else {'allowed' if good else 'refused'}
    kinds |= {'inside'} if good and path.startswith('content/') else set()
    kinds |= {'guide'} if good and path == 'docs/contributing/timings.md' else set()
    kinds |= {'runtime'} if not good and path.startswith('.toolchain/runtime/') else set()
    kinds |= {'contributing'} if not good and path.startswith('docs/contributing/') else set()
    return kinds


def allowed(layout, given, seeds, work):
    found = ({}, set(), [])
    made = once(given, 'allowed', lambda: [(seed,) + allowed_drawn(drawn(seed)) for seed in seeds]
                + [('forced',) + one for one in FORCED_ALLOWED])
    given['drawn'] = made
    for index, (seed, check, paths) in enumerate(made):
        digests.at(seed)
        base = once(given, ('allowed', index), lambda: project_made(work / 'allowed' / str(index), check, {}, {}))
        got = stopped(lambda: sorted(fault for fault in layout.faults(base, paths)
                                     if fault.endswith('allow this file')))
        goods = {path: path.startswith('third_party/') or allowed_model(path, check) for path in paths}
        want = ('gives', sorted('%s: the layout does not allow this file' % path for path in paths if not goods[path]))
        line = 'the allowed: %s with %s gives %r, not %r' % (sorted(paths), check, got, want) if got != want else ''
        judged(found, seed, line, {kind for path in paths for kind in allowed_kinds(path, check, goods[path])})
    return found[0], len(found[1]), found[2]


def snake_model(path):
    if path.startswith('third_party/'):
        return []
    if path == 'REUSE.toml' or path.startswith('LICENSES/') and path.count('/') == 1 and path.endswith('.txt') and all(
            char.isascii() and (char.isalnum() or char in '.+-') for char in path[len('LICENSES/'):]):
        return []
    bad = []
    for name in path.split('/'):
        first, *rest = name.split('.')
        good = first != '' and all(char in LOWER + '_' for char in first) and all(
            one != '' and all(char in LOWER for char in one) for one in rest)
        if not good and name not in ('.github', '.gitattributes', '.gitignore', '.gitkeep', '.toolchain'):
            bad.append(name)
    return bad


NAMED = ('a', 'b_c', 'x9', 'Notes', 'A', 'x y', 'a-b', '.hidden', '.github', '.gitkeep', 'a.', 'a.tar.gz', 'a.C',
         'a.x_y', 'a.md', '_a', 'LICENSES')


def names_drawn(draw):
    paths = {'/'.join(pick(draw, NAMED) for _ in range(1 + bit(draw, 3))) for _ in range(16)}
    paths |= {pick(draw, ('REUSE.toml', 'LICENSES/MIT.txt', 'LICENSES/Apache-2.0.txt', 'LICENSES/x y.txt'))
              for _ in range(2)}
    return paths | {pick(draw, ('third_party/A b/X.exe', 'third_party/x/Y Z', 'third_party/Notes'))}


def names(layout, given, seeds, work):
    found = ({}, set(), [])
    base = once(given, 'names', lambda: project_made(work / 'names', {}, {}, {}))
    forced = {'third_party/A b/X.exe', 'src/Notes.c', 'LICENSES/MIT.txt', '.github/x', 'LICENSES/x y.txt'}
    given['drawn'] = [(seed, names_drawn(drawn(seed))) for seed in seeds]
    for seed, paths in given['drawn'] + [('forced', forced)]:
        digests.at(seed)
        got = stopped(lambda: sorted(fault for fault in layout.faults(base, paths) if 'snake_case' in fault))
        want = ('gives', sorted("%s: '%s' is not in snake_case" % (path, name) for path in paths
                                for name in snake_model(path)))
        line = 'the names: %s gives %r, not %r' % (sorted(paths), got, want) if got != want else ''
        judged(found, seed, line, {kind for path in paths for kind in names_kinds(path)})
    return found[0], len(found[1]), found[2]


def names_kinds(path):
    if path.startswith('third_party/'):
        return {'third'}
    if path.startswith('LICENSES/') or path == 'REUSE.toml':
        return {'reuse' if not snake_model(path) else 'snake'}
    kinds = {'snake' if snake_model(path) else 'clean'}
    return kinds | ({'dotted'} if any(name in ('.github', '.gitkeep') for name in path.split('/')) else set())


MADE = ('a.o', 'a.obj', 'b.a', 'x.so', 'x.dll', 'x.dylib', 'x.exe', 'x.gch', 'x.d', 'x.pyc', 'x~', '#x#', 'a.out',
        '.o', 'a.c', 'a.od', 'a.outx', 'o', 'x.pyc.md', '#x', 'x.D', 'obj')


def made_model(name):
    head, dot, ext = name.rpartition('.')
    compiled_ext = dot and ext in ('o', 'obj', 'a', 'so', 'dll', 'dylib', 'exe', 'gch', 'd', 'pyc')
    return bool(compiled_ext or name.endswith('~') or len(name) > 1 and name[0] == name[-1] == '#' or name == 'a.out')


def made(layout, given, seeds, work):
    reach, failed, given['drawn'] = {}, set(), []
    base = once(given, 'names', lambda: project_made(work / 'names', {}, {}, {}))
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        paths = {'%s/%s' % (pick(draw, ('src', 'src/a', 'third_party/x', 'tools')), pick(draw, MADE))
                 for _ in range(12)}
        given['drawn'].append((seed, paths))
        got = stopped(lambda: sorted(fault for fault in layout.faults(base, paths) if 'compiled or temporary' in fault))
        want = ('gives', sorted('%s: a compiled or temporary file' % path for path in paths
                                if not path.startswith('third_party/') and made_model(path.rsplit('/', 1)[-1])))
        if got != want:
            failed.add(seed)
            print('seed %d: the made: %s gives %r, not %r' % (seed, sorted(paths), got, want))
        for path in paths:
            name = path.rsplit('/', 1)[-1]
            kind = 'third' if path.startswith('third_party/') else 'clean' if not made_model(name) else (
                'temporary' if name.endswith('~') or name.startswith('#') else 'compiled')
            counted(reach, [kind])
    return reach, len(failed), None


def mirror_drawn(draw):
    paths, docs, kinds = set(), {}, []
    for _ in range(8):
        top = pick(draw, ('src', 'include', 'tools'))
        folders = [pick(draw, NAMES) for _ in range(bit(draw, 3))]
        ext = {'src': '.c', 'include': pick(draw, ('.h', '.hpp')), 'tools': '.py'}[top]
        rest = '/'.join(folders + [pick(draw, NAMES) + ext])
        path, state = '%s/%s' % (top, rest), pick(draw, ('right', 'right', 'wrong', 'none', 'side'))
        side = SIDES[top] if state != 'side' else pick(draw, [one for one in SIDES.values() if one != SIDES[top]])
        paths.add(path)
        if state != 'none':
            docs['%s/%s.md' % (side, rest)] = '# ' + path + ('x' if state == 'wrong' else '')
        kinds += [state] + (['deep'] if folders else [])
    for _ in range(2):
        docs['%s/%s/%s.c.md' % (pick(draw, tuple(SIDES.values())), pick(draw, NAMES), pick(draw, NAMES))] = '# gone'
    paths |= {pick(draw, ('src/.gitkeep', 'include/.gitkeep', 'src/net/.gitkeep', 'tools/.gitkeep'))}
    return paths | set(docs), docs, kinds + ['gitkeep']


def mirror_wanted(paths, docs):
    found, described = [], set()
    for path in paths:
        top, _, rest = path.partition('/')
        if top in SIDES and not path.endswith('/.gitkeep'):
            mirror = '%s/%s.md' % (SIDES[top], rest)
            described.add(mirror)
            if mirror not in paths:
                found.append('%s: no document %s' % (path, mirror))
            elif docs[mirror] != '# ' + path:
                found.append('%s: the first line is not # %s' % (mirror, path))
    found += ['%s: no file has this document' % path for path in paths
              if path.split('/')[1:2] in (['extern'], ['intern'], ['tools']) and path not in described
              and path.startswith('docs/') and path.endswith('.md')]
    return sorted(found)


def mirrors(layout, given, seeds, work):
    reach, failed = {}, set()
    made = once(given, 'mirror', lambda: [(seed,) + mirror_drawn(drawn(seed)) for seed in seeds])
    given['drawn'] = [one[:3] for one in made]
    for seed, paths, docs, kinds in made:
        digests.at(seed)
        base = once(given, ('mirror', seed), lambda: project_made(work / 'mirror' / ('s%d' % seed), {}, {}, docs))
        got = stopped(lambda: sorted(fault for fault in layout.faults(base, paths) if fault.endswith(
            'has this document') or ': no document ' in fault or ': the first line is not ' in fault))
        want = ('gives', mirror_wanted(paths, docs))
        if got != want:
            failed.add(seed)
            print('seed %d: the mirror: %s gives %r, not %r' % (seed, sorted(paths), got, want))
        counted(reach, kinds)
    return reach, len(failed), None


def main():
    root, work = Path(sys.argv[1]).resolve(), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, given, kept, cut = Tools(root / '.toolchain' / 'tools'), {}, {}, None
    sys.meta_path.insert(0, finder)
    rules = {'needs': needs, 'allowed': allowed, 'names': names, 'made': made, 'mirror': mirrors}
    for number, line in enumerate(sys.stdin, 1):
        group, _, mode = line.strip().partition(' ')
        print('row %d:' % number)
        key = (group, mode if mode in CUTS else '')
        if key not in kept:
            if key[1] != cut:
                layout, cut = loaded(root, finder, key[1]), key[1]
            reach, failed, faults = rules[group](layout, given, seeds, work)
            lines = ['the forced %s: %s' % (group, fault) for fault in faults or []]
            lines += ['the reach of %s: %d' % (kind, reach[kind]) for kind in sorted(reach)]
            lines += [] if faults is None else ['the forced %s: %d faults' % (group, len(faults))]
            lines.append(digests.by_seed(seeds, given['drawn'], work))
            kept[key] = lines + ['the %s: %d seeds, %d fail' % (group, len(seeds), failed)]
        print('\n'.join(kept[key]))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()

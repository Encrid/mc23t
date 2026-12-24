# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import hashlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
FILES = ('a.txt', 'b.bin', 'sub/c.txt')
PACKAGES = ('alpha', 'alphabet', 'beta')
CUTS = {'no-optional-dir': ("if dependency.get('optional') and not source.is_dir():", 'if False:'),
        'no-list-check': ("if not listing.is_file() and not dependency.get('optional'):", 'if False:'),
        'no-skip': ('if copy.is_file() and sha256(copy.read_bytes()) == digest:', 'if False:'),
        'no-source': ('if not source.is_file():', 'if False:'),
        'no-digest': ('if sha256(source.read_bytes()) != digest:', 'if False:'),
        'no-agree': ('if len(set(said.values())) > 1:', 'if False:'),
        'no-length': ("[:rule['length']]", ''),
        'no-make': ("run(expanded(dependency['make'], values), values['root'])", 'None'),
        'no-values': ("values[dependency['name']] = into.as_posix()", 'into.as_posix()'),
        'list-in-source': ("listing = source / expand(dependency['list'], values)",
                           "listing = source / expand(dependency['list'], values).rsplit('/', 1)[-1]"),
        'no-empty-key': ("['keys'].get(key.split('.')[1], '')", "['keys'][key.split('.')[1]]"),
        'no-optional-list': ("if not listing.is_file():\n            print('not taken",
                             "if False:\n            print('not taken")}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Disk:
    def __init__(self, files):
        self.files, self.dirs, self.writes = dict(files), set(), []
        for path in files:
            self.made(path.rsplit('/', 1)[0])

    def made(self, folder):
        parts = folder.split('/')
        self.dirs |= {'/'.join(parts[:end]) for end in range(2, len(parts) + 1)}


class Place:
    def __init__(self, disk, text):
        self.disk, self.text = disk, text.rstrip('/')

    def __truediv__(self, other):
        return Place(self.disk, other if other.startswith('/') else self.text + '/' + other)

    def is_dir(self):
        return self.text in self.disk.dirs

    def is_file(self):
        return self.text in self.disk.files

    def read_bytes(self):
        return self.disk.files[self.text]

    def read_text(self, encoding):
        return self.read_bytes().decode(encoding)

    def write_bytes(self, data):
        if self.text.rsplit('/', 1)[0] not in self.disk.dirs:
            raise FileNotFoundError(self.text)
        self.disk.files[self.text] = data
        self.disk.writes.append(self.text)

    @property
    def parent(self):
        return Place(self.disk, self.text.rsplit('/', 1)[0])

    def mkdir(self, parents=False, exist_ok=False):
        self.disk.made(self.text)

    def as_posix(self):
        return self.text


def dependency(draw, name, files, kinds):
    made = next(draw) % 4 == 0
    row = {'name': name, 'from': ('{build}/' if made else '{src}/') + name, 'into': '{build}/taken/' + name,
           'list': pick(draw, ('package.txt', '{root}/%s.txt' % name))}
    if made:
        kinds.add('made')
        row['make'] = ['copy', '{src}/%s_made' % name, '{build}/' + name]
    if next(draw) % 3 == 0:
        row['optional'] = True
    source = '/src/%s%s' % (name, '_made' if made else '')
    if next(draw) % (2 if row.get('optional') else 10) == 0:
        return row
    held = {'package': pick(draw, PACKAGES)} if next(draw) % 5 else {}
    held.update({'version': '1.%d' % (next(draw) % 3)} if next(draw) % 2 else {})
    lines = ['%s %s' % pair for pair in held.items()]
    for file in sorted({pick(draw, FILES) for _ in range(1 + next(draw) % 3)}):
        data = bytes([next(draw) % 256 for _ in range(1 + next(draw) % 6)])
        lines += [''] if next(draw) % 4 == 0 else []
        lines.append('%s  %s' % (sha(data) if next(draw) % 12 else sha(data + b'x'), file))
        if next(draw) % 14:
            files[source + '/' + file] = data
        copy = '/build/taken/%s/%s' % (name, file)
        files.update({copy: data} if next(draw) % 4 == 0 else {copy: b'old'} if next(draw) % 6 == 0 else {})
    listing = source + '/package.txt' if row['list'] == 'package.txt' else '/proj/%s.txt' % name
    if next(draw) % 10:
        files[listing] = '\n'.join(lines).encode()
    elif row['list'] == 'package.txt':
        files[source + '/other.txt'] = b'x'
    return row


def project(draw):
    files, kinds = {'/proj/keep.txt': b''}, set()
    names = ['d%d' % index for index in range(1 + next(draw) % 4)]
    rows = [dependency(draw, name, files, kinds) for name in names]
    agree = []
    if next(draw) % 3:
        keys = [name + '.package' for name in names if next(draw) % 3] + (['dz.package'] if next(draw) % 4 == 0 else [])
        agree.append({'keys': keys, 'length': 3 + next(draw) % 4})
    return {'dependency': rows, 'agree': agree}, files, kinds


def forced(draw):
    files, rows = {}, []
    for name, package in (('d0', 'alpha'), ('d1', 'alphabet')):
        data = bytes([next(draw) % 256])
        files['/src/%s/a.txt' % name] = data
        files['/src/%s/package.txt' % name] = ('package %s\n%s  a.txt' % (package, sha(data))).encode()
        rows.append({'name': name, 'from': '{src}/' + name, 'into': '{build}/taken/' + name, 'list': 'package.txt'})
    files['/src/d2/a.txt'] = b'x'
    rows.append({'name': 'd2', 'from': '{src}/d2', 'into': '{build}/taken/d2', 'list': 'package.txt',
                 'optional': True})
    agree = [{'keys': ['d0.package', 'd1.package'], 'length': 4 + next(draw) % 2}]
    return {'dependency': rows, 'agree': agree}, files, set()


def wanted(config, files, kinds):
    disk = Disk(files)
    lines, found, values = [], {}, {}
    for row in config['dependency']:
        if 'make' in row:
            copied(disk, '/src/%s_made' % row['name'], '/build/' + row['name'])
        source = row['from'].replace('{build}', '/build').replace('{src}', '/src')
        listing = row['list'].replace('{root}', '/proj') if row['list'].startswith('{') else source + '/' + row['list']
        values[row['name']] = '/build/taken/' + row['name']
        if row.get('optional') and source not in disk.dirs:
            kinds.add('optional-gone')
            lines.append('not taken: %s is not there' % source)
            continue
        if listing not in disk.files:
            kinds.add('list-gone' if not row.get('optional') else 'optional-list-gone')
            if not row.get('optional'):
                return lines, '%s is not there' % listing, values, []
            lines.append('not taken: %s is not there' % listing)
            continue
        keys, digests = listed(disk.files[listing])
        kinds |= {'project-list'} if row['list'].startswith('{root}') else set()
        found[row['name']] = (source, listing, keys, digests)
    for rule in config['agree']:
        said = {key: found[key.split('.')[0]][2].get('package', '')[:rule['length']]
                for key in rule['keys'] if key.split('.')[0] in found}
        whole = {found[key.split('.')[0]][2].get('package', '') for key in rule['keys'] if key.split('.')[0] in found}
        kinds |= {'prefix-agree'} if len(whole) > 1 and len(set(said.values())) == 1 else set()
        kinds |= {'empty-key'} if '' in whole and len(whole) > 1 else set()
        if len(set(said.values())) > 1:
            kinds.add('disagree')
            return lines, 'refused: the dependencies do not agree: ' + ', '.join(
                '%s %s' % pair for pair in said.items()), values, []
    writes, stop = copies_wanted(disk, found, kinds)
    if stop:
        return lines, stop, values, []
    for name, (_, _, keys, _) in found.items():
        kinds.add('taken')
        lines.append('taken: %s, %s' % (name, ', '.join('%s %s' % pair for pair in keys.items())))
    return lines, None, values, writes


def listed(data):
    keys, digests = {}, {}
    for line in data.decode().splitlines():
        if len(line) > 66 and line[64:66] == '  ':
            digests[line[66:]] = line[:64]
        elif line:
            keys[line.partition(' ')[0]] = line.partition(' ')[2]
    return keys, digests


def copies_wanted(disk, found, kinds):
    writes = []
    for name, (source, listing, _, digests) in found.items():
        for file, digest in digests.items():
            copy = '/build/taken/%s/%s' % (name, file)
            if copy in disk.files and sha(disk.files[copy]) == digest:
                kinds.add('copy-kept')
                continue
            if source + '/' + file not in disk.files:
                kinds.add('source-gone')
                return [], '%s/%s is not there' % (source, file)
            if sha(disk.files[source + '/' + file]) != digest:
                kinds.add('tampered')
                return [], 'refused: %s/%s is not what %s states' % (source, file, listing)
            kinds |= {'made-copy'} if source.startswith('/build/') else set()
            writes.append((copy, disk.files[source + '/' + file]))
    return writes, None


def copied(disk, source, into):
    for path, data in list(disk.files.items()):
        if path.startswith(source + '/'):
            disk.files[into + path[len(source):]] = data
            disk.made((into + path[len(source):]).rsplit('/', 1)[0])


def ran(space, config, files):
    disk = Disk(files)
    out, err, old = io.StringIO(), io.StringIO(), sys.argv
    values = {'root': '/proj', 'build': '/build', 'src': '/src'}
    space['located'] = lambda text, held: Place(disk, space['expand'](text, held))
    space['run'] = lambda argv, root: copied(disk, argv[1], argv[2])
    sys.argv, status = ['fetch.py'], 0
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            space['take'](config, values)
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
        err.write('' if isinstance(stop.code, int) or stop.code is None else str(stop.code))
    except Exception as error:
        status = 'a stop by %s: %s' % (type(error).__name__, error)
    finally:
        sys.argv = old
    if not isinstance(status, str):
        digests.gave((status, out.getvalue(), err.getvalue(), sorted(disk.writes)))
    return status, out.getvalue().splitlines(), err.getvalue(), values, disk


def fault(space, config, files, want):
    lines, stop, values, writes = want
    status, said, err, got, disk = ran(space, config, files)
    held = said == lines and all(got.get(name) == value for name, value in values.items())
    if stop:
        held = held and status not in (0, None) and err == 'fetch.py: ' + stop and not disk.writes
    else:
        held = held and status == 0 and not err and sorted(disk.writes) == sorted(copy for copy, _ in writes) and all(
            disk.files[copy] == data for copy, data in writes)
    if held:
        return None
    return '%s with %d files: status %s, %r %r, wrote %s, not %r %r, writes %s' % (
        [row['name'] + ('?' if row.get('optional') else '') for row in config['dependency']], len(files), status,
        said, err, sorted(disk.writes), lines, stop, sorted(copy for copy, _ in writes))


@functools.cache
def compiled(tools, mode):
    text = (tools / 'dependencies.py').read_text(encoding='utf-8')
    if mode in CUTS:
        old, new = CUTS[mode]
        if old not in text:
            print('the cut %s finds no text of dependencies.py to change' % mode)
        text = text.replace(old, new)
    space = {'__name__': 'dependencies'}
    exec(compile(text, str(tools / 'dependencies.py'), 'exec'), space)
    return space


def main():
    root, seeds = Path(sys.argv[1]), Path(sys.argv[2])
    seeds = [int(one) for one in seeds.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    made, reach = [], {}
    for seed in seeds:
        draw = drawn(seed)
        for index in range(24):
            config, files, kinds = forced(draw) if index == 23 else project(draw)
            made.append((seed, config, files, wanted(config, files, kinds)))
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
    answers = {}
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        if mode not in answers:
            held = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')
            with contextlib.redirect_stdout(held):
                answer(tools, mode, made, reach, seeds)
            held.flush()
            answers[mode] = held.buffer.getvalue().decode('utf-8')
        print('row %d:' % number)
        sys.stdout.write(answers[mode])
        print('row %d done' % number, flush=True)


def answer(tools, mode, made, reach, seeds):
    space, failed = compiled(tools, mode), set()
    for seed, config, files, want in made:
        digests.at(seed)
        found = fault(space, config, files, want)
        if found:
            failed.add(seed)
            print('seed %d: the dependencies: %s' % (seed, found))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print(digests.by_seed(seeds, [one[:3] for one in made]))
    print('the dependencies: %d seeds, %d fail' % (len(seeds), len(failed)))


if __name__ == '__main__':
    guard.guarded()
    main()

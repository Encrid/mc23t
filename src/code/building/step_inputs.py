# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""step_inputs plans an artifact: its sources, its flags, and the inputs of each
of its steps.

zig finds a compile in its cache by the text of the command. So a command has
only what its source reads, and 2 artifacts share the object of a source.

step_values     What a name in braces means in the steps of 1 artifact. It
                reads no file, so it is there for each target.
probed          The step gets it only in a run that measures, with the changed
                copy of the sources in {tree}.
tested          The step gets it in such a run too, and for each artifact of
                the tests.
searched        The flags before the folder of a made file. A language whose
                compiler has other flags states searches.
leb             A number as an unsigned LEB128, the form of the numbers of
                WebAssembly.
copy_file       The owner can write the copy, so that a later build replaces
                it. The execute bits stay.
moved           The path of a file in a changed copy of the sources.
made_source     A source in {out}: a step of this build makes it, or a command
                made it before. made_sources says what its compile waits for.
shadowed        A made header that a compile cannot reach, because a header
                with the same name comes first. The case of the letters does
                not count, as on Windows, so each machine answers the same.
forced          A flag that includes a header before the source.
headers_reached Refuses a forced header that a step cannot find.
changed_in      The files of a changed copy with other bytes than in the
                project. A source that reads none of them compiles from the
                project, and its object is there already.
files_beside    Each file that an include can mean, also a hidden one. Else a
                new header in an earlier folder changes no input, and the old
                object stays.
reach           The files that a source includes. If the scan cannot tell
                them, the source gets the whole command.
shaped          The command of 1 source: a -D goes only to a source that can
                read its macro.
object_names    An object has the name of its source, so it has the same name
                in each artifact.
links_of        Stops at a file to link that is not there.
"""
import json
import stat
from pathlib import Path

from building.cxx.library_forms import folder_flag, library_forms
from core.files import files
from core.languages import LANGUAGES, language_named, title_of
from core.own_writes import cleared, data_written, own_path, rights_given, text_written
from core.report import die
from core.variables import expand, expanded
from syntax.c import included_files

MARKS = {'source': '\x01source\x01', 'object': '\x01object\x01', 'deps': '\x01deps\x01'}
INPUT = '\x01input\x01'
SEARCHES = ('-I', '--embed-dir=')


def leb(n):
    return bytes((n >> shift & 0x7f) | (0x80 if n >> shift + 7 else 0) for shift in range(0, max(n.bit_length(), 1), 7))


def flag_apart(flag):
    start = next(one for one in ('-isystem', '-I') if flag.startswith(one))
    return start, flag[len(start):]


def rooted(values):
    root = Path(values['root'])
    return dict(values, sources=[(root / path).as_posix() for path in values['sources']],
                include=[flag + (root / folder).as_posix() for flag, folder in map(flag_apart, values['include'])],
                output=(root / values['output']).as_posix(),
                objects=[(root / path).as_posix() for path in values['objects']],
                link=[(root / path).as_posix() for path in values['link']],
                archives=[(root / path).as_posix() for path in values['archives']])


def copy_file(path, source):
    data = source.read_bytes()
    if not path.is_file() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        data_written(path, data)
    rights_given(path, stat.S_IMODE(source.stat().st_mode) | stat.S_IWUSR)


def moved(path, tree):
    if tree and (path.split('/', 1)[0] in ('src', 'include') or (Path(tree) / path).exists()):
        return (Path(tree) / path).as_posix()
    return path


def output_of(config, values, artifact):
    mine = dict(values)
    if 'target' in artifact:
        mine.update(config['targets'][artifact['target']], target=artifact['target'])
    mine['name'] = expand(artifact['name'], mine)
    return mine, Path(values['out']) / artifact.get('folder', '') / expand(config['kinds'][artifact['kind']]['output'],
                                                                           mine)


def made_source(values, pattern):
    root, path = Path(values['root']).resolve(), Path(values['root'], pattern).resolve()
    if not path.is_relative_to(Path(values['out']).resolve()):
        return None
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()


def step_values(values, artifact, kind, mine, output, sources, tree=None):
    included = expanded(artifact.get('include', []), mine)
    found = dict(mine, sources=[moved(source, tree) for source in sources], output=output.as_posix(),
                 work=(Path(values['out']) / 'obj' / output.relative_to(values['out'])).as_posix(), plain=sources,
                 plain_include=[folder_flag(folder, artifact, values) + folder for folder in included],
                 defines=['-D' + define for define in expanded(artifact.get('defines', []), mine)],
                 include=[folder_flag(folder, artifact, values) + moved(folder, tree) for folder in included],
                 objects=[],
                 **{name: expanded(artifact.get(name, []), mine) for name in ('link', 'archives', 'manifest')})
    if tree:
        found['tree'] = Path(tree).as_posix()
    found['probed'] = expanded(kind.get('probed', []), found) if tree else []
    found['linked'] = ['-r:' + path for path in found['link']]
    found['tested'] = expanded(kind.get('tested', []), found) if tree or artifact.get('test') else []
    found['flags'] = expanded(kind.get('flags', []) + artifact.get('flags', []), found)
    return found


def planned(config, values, artifact, tree=None):
    kind = config['kinds'][artifact['kind']]
    mine, output = output_of(config, values, artifact)
    name = mine['name']
    patterns = expanded(artifact['sources'], mine)
    built = {pattern: made_source(values, pattern) for pattern in patterns}
    sources = (files(Path(values['root']), [item for item in patterns if not built[item]])
               + [built[item] for item in patterns if built[item]])
    empty = [item for item in patterns if not built[item] and not files(Path(values['root']), [item])]
    if empty or not patterns:
        die('%s: no file matches its sources %s' % (name, ' '.join(empty)))
    form = artifact['kind'].partition('.')[2]
    other = next((path for path in sources if form and language_named(path) not in (form, None)), None)
    if other:
        die('%s compiles %s only, and its source %s is of %s' % (name, title_of(form), other,
                                                                 title_of(language_named(other))))
    mine['inputs'] = searched(dict.fromkeys(Path(file).parent.as_posix() for file in read(artifact, mine)),
                              artifact['kind'])
    mine.update(library_forms(config, values, artifact, mine, output_of))
    mine.update(step_values(values, artifact, kind, mine, output, sources, tree))
    looked = [Path(values['root'], folder) for folder in expanded(artifact.get('include', []), mine)]
    if '{inputs}' in json.dumps(kind):
        shadowed(name, read(artifact, mine), looked + [Path(values['root'], source).parent for source in sources])
    flag = next((flag for flag in mine['flags'] if forced(flag)), None)
    if read(artifact, mine) and flag:
        headers_reached(name, artifact['kind'], kind, flag)
    return kind, mine


def shadowed(name, inputs, folders):
    names = [Path(file).name.casefold() for file in inputs]
    for file, leaf in zip(inputs, names):
        if names.count(leaf) > 1:
            die('%s: 2 inputs have the name %s, and the compile finds only the first' % (name, Path(file).name))
        found = [entry for folder in dict.fromkeys(folders) for entry in named_in(folder, leaf)
                 if entry.resolve() != Path(file).resolve()]
        if found:
            die('%s: the input %s has the name of %s, which the compile finds first'
                % (name, file, found[0].as_posix()))


def forced(flag):
    return (flag.startswith(included_files.FORCED) and not flag.startswith(included_files.PRECOMPILED)
            or flag in included_files.FORCED_LONG
            or flag.startswith(tuple(long + '=' for long in included_files.FORCED_LONG)))


def headers_reached(name, kind_name, kind, flag):
    commands = [kind['each']['run']] if 'each' in kind else []
    commands += [step['run'] for step in kind.get('steps', []) if 'run' in step]
    if any('{flags}' in command and '{inputs}' not in command for command in commands):
        die('%s: the flag %s can name a made input, and a step of the kind %s has {flags} '
            'with no {inputs}' % (name, flag, kind_name))


def named_in(folder, leaf):
    if not folder.is_dir():
        return []
    return [entry for entry in folder.iterdir() if entry.name.casefold() == leaf and entry.is_file()]


def searched(folders, kind_name):
    flags = LANGUAGES.get(kind_name.partition('.')[2], {}).get('searches', SEARCHES)
    return [flag + folder for folder in folders for flag in flags]


def read(artifact, mine):
    return [Path(mine['root'], file).as_posix() for file in expanded(artifact.get('inputs', []), mine)]


def wrote(name, output):
    if not Path(output).is_file():
        die('the steps of %s wrote no %s' % (name, Path(output).name))


def specified(config, values, artifact, tree=None):
    kind, mine = planned(config, values, artifact, tree)
    spec = Path(mine['work'] + '.json')
    spec.parent.mkdir(parents=True, exist_ok=True)
    own_path(mine['output'], values['out']).parent.mkdir(parents=True, exist_ok=True)
    stated = {name: value for name, value in mine.items() if name != 'jobs'}
    text = json.dumps({'kind': kind, 'kind_name': artifact['kind'], 'values': stated,
                       'unstamped': artifact.get('unstamped', False), 'inputs': len(read(artifact, mine))},
                      sort_keys=True)
    if not spec.is_file() or spec.read_text(encoding='utf-8') != text:
        text_written(spec, text)
    cleared(mine['work'] + '.said')
    return kind, mine, spec


def arg(kind, value, prefix=''):
    return {'kind': kind, 'prefix': prefix, 'value': str(value)}


def changed_in(root, tree, memo):
    key = ('changed', tree)
    if key not in memo:
        memo[key] = {path for path in tree.rglob('*') if path.is_file()
                       and not ((root / path.relative_to(tree)).is_file()
                                and (root / path.relative_to(tree)).read_bytes() == path.read_bytes())}
    return memo[key]


def reach(root, source, flags, memo):
    dirs, kept, headers, embeds = included_files.split(root, flags)
    if not (root / source).is_file() or not all(path.is_file() for path in headers):
        return None
    starts = [included_files.full(root / source)] + headers
    sets = [included_files.reached(one, dirs, memo, embeds) for one in starts]
    if None in sets or included_files.unscannable(starts, dirs, kept, memo, embeds):
        return None
    return tuple(sorted({path for one in sets for path in one}))


def files_beside(mine, sources, include, memo):
    root = included_files.full(mine['root'])
    dirs, _, headers, embeds = included_files.split(root, include + mine['flags'] + mine['defines'])
    own, found = [included_files.full(root / source) for source in sources], set()
    for start in [path for path in own + headers if path.is_file()]:
        if included_files.reached(start, dirs, memo, embeds) is None:
            found.update(path for folder in {start.parent, *dirs, *embeds} for path in folder_files(folder, memo))
        found.update(path for _, paths in memo.get(('looked', start, tuple(dirs), tuple(embeds)), ()) for path in paths)
    return sorted(path.as_posix() for path in found.union(headers) - set(own) if path.is_file())


def folder_files(folder, memo):
    if ('files', folder) not in memo:
        memo[('files', folder)] = [included_files.full(path) for path in folder.glob('**/*') if path.is_file()]
    return memo[('files', folder)]


def shaped(mine, number, memo):
    root, source, plain = included_files.full(mine['root']), mine['sources'][number], mine['plain'][number]
    include = mine['include']
    reached = None if mine['inputs'] else reach(root, source, include + mine['flags'] + mine['defines'], memo)
    if (source, include) != (plain, mine['plain_include']) and reached is not None:
        changed = changed_in(root, included_files.full(root / mine['tree']), memo)
        if not changed.intersection(reached):
            source, include = plain, mine['plain_include']
            reached = reach(root, source, include + mine['flags'] + mine['defines'], memo)
    defines = [one for one in mine['defines']
               if reached is None or included_files.system_read(one, mine.get('zig'))
               or included_files.macro_used(one, reached, memo)]
    return source, include, defines


def object_names(sources):
    names = [Path(source).name for source in sources]
    return [name if names.count(name) == 1 else '%d_%s' % (number, name) for number, name in enumerate(names)]


def marked(item, source, name):
    for mark, kind, value in (('source', 'file', source), ('object', 'output', name + '.o'), ('deps', 'deps',
                                                                                              name + '.d')):
        if item.endswith(MARKS[mark]):
            return arg(kind, value, item[:-len(MARKS[mark])])
    if INPUT in item:
        return arg('folder', item.split(INPUT)[1], item.split(INPUT)[0])
    return arg('text', item)


def makers_of(artifact, mine, makers, index):
    found = []
    for file in read(artifact, mine):
        maker = makers.get(Path(mine['root'], file).resolve())
        if maker is None or int(maker[1:]) >= index:
            die('%s is not there, and %s reads it' % (file, mine['name']))
        found.append(maker)
    return list(dict.fromkeys(found))


def links_of(mine, makers):
    links = [Path(mine['root'], file).resolve() for file in mine['link'] + mine['archives']]
    missing = [file for file, path in zip(mine['link'] + mine['archives'], links)
               if path not in makers and not path.is_file()]
    if missing:
        die('%s is not there, and %s is linked with it' % (missing[0], mine['name']))
    return links

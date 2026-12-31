# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""all_targets: each of the 4 machines can build for each of the 4 targets.

The rule builds 1 project for each target. It has each kind of output, in each
language of the kind. Then it reads the head of each file: the form and the
processor must be those of the target, and the name too.

A run proves this only for the machine that it runs on, so it says which one
that is. CI runs it on each of the 4.

TARGETS  The endings, and what the head of a file says, as the systems define
         them. They come from no setting of the tools, which can be wrong.
FREE     A program of C# and a shader hold no code of a processor, so only the
         first bytes tell what they are.
kinds_of  Each kind that the settings of the tools have. A kind that the rule
         did not judge breaks the rule, so a new one cannot stay untested.
OWN      1 library states a target of its own. It stays for that target in each
         build.
packed_sources
         The source of each target has an archive of its own, and the text in it
         names the target. The archives are files, so nothing asks the network. The
         store of the rule has a folder of its own for them.
long_words
         More words than a command of Windows can have. The compiler of C# gets
         such a command, and so does zig, in a kind of the project. A build
         also has one if its store has a long path or if it has many sources.
head_of  An archive has a head for each member. The first one with code counts.
"""
import dataclasses
import hashlib
import platform
import tomllib
import zipfile

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.put_files import put_text
from projects.small_projects import draw_project
from projects.toml_text import toml_text

HEAD, OWN = 'each output is for its target', 'an artifact with a target of its own is for that target'
NAMED = 'each %s has the name that its target needs'
FORM, JUDGED = 'each output for all targets has its form', 'the rule judges each kind of output'
FETCHED = 'fetch gets the source of the target that it names'
LONG = 'a command with more words than Windows takes builds its output'
STORES = {'archives': ('archives',)}
CLAIMS = FETCHED, HEAD, OWN, *(NAMED % one for one in ('program', 'library', 'archive')), FORM, JUDGED, LONG
WINDOWS = platform.system() == 'Windows'
FAULTS = {
    'fetch gets the sources of this machine': (
        'fetching/fetch.py', 'values = variables(config, args, target, zig)',
        'values = variables(config, args, home, zig)',
        FETCHED),
    'the triple of 1 target is that of another processor': (
        'toolchain.toml', 'triple = "aarch64-linux.5.10.0...6.19.0-gnu.2.31.0"\ncpu = "generic"',
        'triple = "x86_64-linux.5.10.0...6.19.0-gnu.2.31.0"\ncpu = "x86_64"', HEAD),
    'a program has the ending of the machine that builds': (
        'core/variables.py', "    values.update(config['targets'][target])\n",
        "    values.update(config['targets'][target])\n"
        "    values.update(exe=config['targets'][this_target(config['targets'])]['exe'])\n", NAMED % 'program'),
    'a tool knows 1 target by its name': (
        'core/variables.py', "    values.update(config['targets'][target])\n",
        "    values.update(config['targets'][target])\n"
        "    values.update({'library': '.so'} if target != 'x86_64-windows-gnu' else {})\n", NAMED % 'library'),
    'an artifact with a target of its own gets the flags of the build': (
        'building/step_inputs.py', "mine.update(config['targets'][artifact['target']], target=artifact['target'])",
        "mine.update(target=artifact['target'])", OWN)}
FAULTS |= {
    'only zig reads its words from a file': (
        'building/build_steps.py', 'argv.index(compiler) if compiler in argv else None', 'None', LONG),
    'zig gets each word in its command': (
        'building/build_steps.py', "1 if argv[0] == values['zig'] else", '', LONG)} if WINDOWS else {}


@dataclasses.dataclass(frozen=True)
class Target:
    program: str
    library: str
    head: tuple


TARGETS = {'x86_64-windows-gnu': Target('.exe', '.dll', ('PE', 0x8664)),
           'aarch64-windows-gnu': Target('.exe', '.dll', ('PE', 0xAA64)),
           'x86_64-linux-gnu': Target('', '.so', ('ELF', 62)),
           'aarch64-linux-gnu': Target('', '.so', ('ELF', 183))}
ENDS = {row.source[0].rpartition('.')[2]: name for name, row in LANGUAGES.items()}
COFF = {row.head[1]: row.head for row in TARGETS.values() if row.head[0] == 'PE'}
FREE = {'csharp': ('.dll', b'MZ'), 'slang': ('.spv', b'\x03\x02\x23\x07')}
SHARP = '''public static class {name}
{{
	public const int Number = {number};
}}
'''
MOST = 32767
OWN_KIND = '''
[kinds.long]
output = "{name}.o"
steps = [{ run = ["{zig}", "cc", "-c", "-target", "{triple}", "{flags}", "{sources}", "-o", "{output}"] }]
'''
WORDS = 'The words of {name}, {number} times.\n'
SOURCED = '''[[source]]
name = "{one}"
url = "third_party/{one}-{target}.zip"
sha256 = "{{one}_digest}"
into = "{build}/third_party/{one}/{target}"
license = "{{one}}/license"
'''
SOURCE = '''int {name}_number(void);

int {name}_number(void)
{{
    return ({number});
}}
'''


def word_at(data, at, size=2):
    return int.from_bytes(data[at:at + size], 'little')


def members_of(data):
    at = 8
    while at < len(data):
        size = int(data[at + 48:at + 58])
        yield data[at + 60:at + 60 + size]
        at += 60 + size + size % 2


def head_of(data):
    if data.startswith(b'!<arch>\n'):
        return next(filter(None, map(object_head, members_of(data))), None)
    return object_head(data)


def object_head(data):
    if data.startswith(b'\x7fELF'):
        return 'ELF', word_at(data, 18)
    if data.startswith(b'MZ'):
        return 'PE', word_at(data, word_at(data, 60, 4) + 4)
    return COFF.get(word_at(data, 0))


def output_rows(draw):
    files, rows = {}, []
    for ending, text, kinds in (('c', SOURCE, ('library', 'archive')), ('cs', SHARP, ('library',)),
                                ('txt', WORDS, ('file',)), ('cpp', SOURCE, ('library', 'archive'))):
        name = draw.word()
        path = 'src/%s/%s.%s' % (name, name, ending)
        files[path] = text.format(name=name, number=draw.below(1000))
        rows += [{'name': '%s_%s' % (name, kind), 'kind': kind, 'sources': [path]} for kind in kinds]
        if ending == 'cs':
            rows[-1]['flags'] = long_words(draw, '-define:%s_%d')
    long = {'name': draw.word(), 'kind': 'long', 'sources': [path], 'flags': long_words(draw, '-D%s_%d')}
    rows.append({'name': draw.word(), 'kind': 'library', 'sources': [path], 'target': draw.pick(TARGETS)})
    files['.toolchain/config/outputs.toml'] = toml_text({'artifact': [*rows, long]}) + OWN_KIND
    return files, rows, long['name'] + '.o'


def long_words(draw, form):
    word = '_'.join(draw.word() for _ in range(9))
    return [form % (word, at) for at in range(1 + MOST // len(word))]


def packed_sources(draw, root):
    name, table = draw.word(), ''
    for target in TARGETS:
        archive = root / 'third_party' / ('%s-%s.zip' % (name, target))
        archive.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive, 'w') as packing:
            packing.writestr(zipfile.ZipInfo('license'), 'Each person can use this code.\n')
            packing.writestr(zipfile.ZipInfo('words.txt'), 'The words of %s.\n' % target)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        table += '[targets.%s]\n%s_digest = "%s"\n\n' % (target, name, digest)
    table += SOURCED.replace('{one}', name)
    put_text(root / '.toolchain' / 'config' / 'sources.toml', table)
    return lambda target: root / 'build' / 'third_party' / name / target / 'words.txt'


def wrong_fetched(world, root, place, target):
    world.need_good(root, 'fetch', '--target', target)
    path = place(target)
    held = path.read_text(encoding='utf-8') if path.is_file() else 'nothing'
    return [] if held == 'The words of %s.\n' % target else ['%s: for %s it is %s' % (FETCHED, target, held)]


def kinds_of(tools):
    kinds = tomllib.loads((tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))['kinds']
    return {kind if 'output' in table else '%s.%s' % (kind, form) for kind, table in kinds.items() for form in table}


def wrong_native(files, name, kind, target, right):
    row = TARGETS[target]
    path = name + {'program': row.program, 'library': row.library, 'archive': '.a'}[kind]
    if path not in files:
        return ['%s: no %s' % (OWN if right == OWN else NAMED % kind, path)]
    head = head_of(files[path])
    return [] if head == row.head else ['%s: %s is for %s' % (right, path, head)]


def wrong_free(files, path, first):
    return [] if files.get(path, b'').startswith(first) else ['%s: %s is not there or differs' % (FORM, path)]


def wrong_of(files, texts, rows, target):
    for row in rows:
        [source, *_], kind = row['sources'], row['kind']
        language = ENDS.get(source.rpartition('.')[2])
        if not language:
            yield kind, wrong_free(files, row['name'], texts[source].encode())
        elif language in FREE:
            ending, first = FREE[language]
            yield '%s.%s' % (kind, language), wrong_free(files, row['name'] + ending, first)
        else:
            own = row.get('target')
            wrong = wrong_native(files, row['name'], kind, own or target, OWN if own else HEAD)
            yield '%s.%s' % (kind, language), wrong


def holds(draw, world):
    texts, rows, long = output_rows(draw.inner('outputs'))
    world.tools = world.tools.with_store('archives')
    project = draw_project(draw, least=len(LANGUAGES)).changed(more=tuple(texts.items()))
    rows += [{'name': one.name, 'kind': 'program', 'sources': [LANGUAGES[one.language].source[0]]}
             for one in project.programs if LANGUAGES[one.language].built]
    root, answers, judged = world.folder('project', project), [], set()
    place = packed_sources(draw.inner('sources'), root)
    for target in draw.order(TARGETS):
        answers += wrong_fetched(world, root, place, target)
        claim(not answers, *answers)
        said = world.run(root, 'build', '--target', target)
        claim('characters of arguments' not in said.text, '%s: %s' % (LONG, said.text[:900]))
        claim(said.status == 0, 'a good project gives no error: build for %s: %s' % (target, said.text[-2000:]))
        out = 'build/%s/scratch/' % target
        files = {path.removeprefix(out): data for path, data in world.outputs(root).items() if path.startswith(out)}
        claim(long in files, '%s: no %s' % (LONG, long))
        for kind, wrong in wrong_of(files, texts, rows, target):
            judged.add(kind)
            answers += ['%s, in the build for %s' % (one, target) for one in wrong]
        claim(not world.aimed or not any(one.startswith(world.aimed) for one in answers), *answers)
    claim(not answers, *answers)
    missed = kinds_of(world.tools) - judged
    claim(not missed, JUDGED + ': not %s' % ' '.join(sorted(missed)))
    print('built %d kinds of output for %d targets on a machine with %s %s' % (
        len(judged), len(TARGETS), platform.system(), platform.machine()))
    return repr((project.programs, rows))

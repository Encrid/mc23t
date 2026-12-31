# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""one_adapter: only 1 folder uses a library of others.

The rule gives a project 4 libraries as archives: 1 for C#, 1 for Slang, 1 for C
or C++, and 1 that is ours. It draws the files that use them, and the files that
use those files. The check must give each library with more than 1 folder, with
its users, and no other. In the first project of a seed all users of a library
are in 1 folder. That project shows no fault about a second folder, so a run with
such a fault leaves it out.

ours      A library with the name of our own maker is ours. Each folder can use
          it, so it is in more than 1.
users     The files that name the library. In C and C++, a file that includes
          such a file has the library too.
close     The users of 1 language stand only in the 2 folders of the pair. These
          are 2 levels in 1 folder, which is no level. A user in another folder
          would hide a check that takes them for 1 place.
passed_on In C and C++, only 1 file names the library, and a file of another
          folder includes that file.
compiled  C# reads a library in its compiled form, so the rule builds it first.
STORES    fetch keeps the archives of the rule in a store of its own. Its path
          is long, since a command of Windows with all paths of .NET is then too
          long. Linux has no such limit here, so only Windows has that fault.
FRESH     A store keeps the program that reads C#, so only its first run compiles
          it. For a fault of that run, the project adds this rule. The program
          with it is a new one, and a compile that fails leaves none.
"""
import hashlib
import io
import zipfile

from checks.folder_order import USES, Folders, stated, text_of, words_of
from projects.claims import claim
from projects.languages import C_NOTICE, PYTHON_NOTICE, SHARP_NOTICE
from projects.rule import ENDED, ended
from projects.small_projects import Project
from projects.toml_text import toml_text

SPREAD, ALSO = 'a library in more than 1 folder is not named', 'the check names a library that is in 1 folder'
REFUSED, USERS = 'fetch refuses a good project', 'the check gives other users'
CLOSE = 'a library in 2 levels of 1 folder is not named'
RED, GREEN = 'the check of a good project is red', 'the check of a wrong project is green'
CLAIMS = (*(SPREAD + ' of ' + one for one in ('C or C++', 'C#', 'Slang')), CLOSE, ALSO, REFUSED, USERS, RED, GREEN)
FAULTS = {
    'the table of C# has a wrong form': (
        'core/settings.py', "('each', TEXTS) if table in own", 'dict.fromkeys(own[table], TEXTS) if table in own',
        REFUSED),
    'each folder can use a library of others': (
        'checks/project/outside_libraries.py', 'if of_others(args.root, file, holders):', 'if False:',
        SPREAD + ' of Slang'),
    'our own library counts as one of others': (
        'checks/project/outside_libraries.py', 'if of_others(args.root, file, holders):', 'if True:', ALSO),
    '2 folders of src are 1 place': (
        'checks/project/outside_libraries.py', '(not levels or place_of(levels, folder))', 'True', CLOSE),
    'a header does not pass a library on': (
        'building/c/file_uses.py', 'in includes.includers(root, paths, ()).items():', 'in ():',
        SPREAD + ' of C or C++'),
    'a library of C# is not read': (
        'building/csharp/file_uses.py', "for answer in (read_csharp(config, values) if paths else []) for use in answer"
        "['outside'])", 'for use in ())', SPREAD + ' of C#'),
    'a library of Slang is not read': (
        'building/slang/file_uses.py', 'return {path: files - set(paths) for', 'return {path: set() for',
        SPREAD + ' of Slang')}
FAULTS_OF = {'Windows': {
    'the program that reads C# gets all paths in its command': (
        'syntax/csharp/csharp_program.py', "'@%s' % (folder / 'given.rsp').as_posix()", '*given, *map(str, sources)',
        ENDED)}}
STORE = 'archives_of_a_store_that_has_a_long_path'
STORES = {STORE: ('archives',)}
FRESH = 'rules/Fresh.cs', SHARP_NOTICE + '''using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Fresh
{
	public static void Read( SyntaxNode node, Report report )
	{
	}
}
'''
NOTICES = {'csharp': SHARP_NOTICE, 'python': PYTHON_NOTICE}
SPOKEN = {'c': 'C or C++', 'cxx': 'C or C++', 'csharp': 'C#', 'slang': 'Slang'}
NATIVE = '#include <{name}/{name}.{ending}>\n'
ASKS = {'c': NATIVE.replace('{ending}', 'h'), 'cxx': NATIVE.replace('{ending}', 'hpp'), 'slang': 'import {name};\n',
        'csharp': '\t\tnumber += {title}.Get( number ).Number;\n'}
GIVES = {'c': 'int {name}(int number);\n', 'cxx': 'int {name}(int number);\n',
         'slang': 'module {name};\n\npublic int {name}_get(int number)\n{{\n    return number;\n}}\n',
         'csharp': 'public sealed class {title}\n{{\n\tpublic int Number;\n\tpublic string Maker = "{maker}";\n\n'
                   '\tpublic static {title} Get( int number )\n\t{{\n\t\treturn new {title} {{ Number = number }};\n'
                   '\t}}\n}}\n'}
ARTIFACTS, SOURCES = '.toolchain/config/artifacts.toml', '.toolchain/config/sources.toml'


def compiled(world, name, text):
    artifact = toml_text({'artifact': [{'name': name, 'kind': 'library', 'sources': ['src/part.cs']}]})
    root = world.folder(name, Project(name, (), (('src/part.cs', text), (ARTIFACTS, artifact))))
    world.need_good(root, 'build')
    return next((root / 'build').glob('*/scratch/%s.dll' % name)).read_bytes()


def library_of(world, language, name, ours):
    words = {**words_of(name), 'maker': 'A Holder' if ours else 'Somebody'}
    text = GIVES[language].format(**words)
    if language == 'csharp':
        return {name + '.dll': compiled(world, name, text)}
    text = '// SPDX-FileCopyrightText: 2026 %s\n%s' % (words['maker'], text)
    path = USES[language][0].format(**words)
    return {path if language == 'slang' else '%s/%s' % (name, path): text.encode()}


def packed(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for path, one in files.items():
            archive.writestr(zipfile.ZipInfo(path), one)
    return data.getvalue()


def spread(folders, libraries, uses):
    found = {}
    for name, (language, ours, users) in libraries.items():
        users = set(users)
        while language in ('c', 'cxx') and (more := {
                path for path, others in uses.items() if path not in users and users & set(others)}):
            users |= more
        if not ours and len({folders.files[path][1] for path in users}) > 1:
            found[name] = users
    return found


def text_with(folders, path, uses, libraries):
    language, _, name = folders.files[path]
    text = text_of(language, name, [folders.files[one][2] for one in uses[path]])
    asks = ''.join(ASKS[language].format(**words_of(one)) for one, (_, _, users) in libraries.items() if path in users)
    mark = '\t\treturn number;' if language == 'csharp' else USES[language][1].partition(' ')[0]
    head, found, rest = text.partition(mark)
    return NOTICES.get(language, C_NOTICE) + (head + asks + found + rest if found else text + asks)


def project_of(folders, libraries, archives, uses, fresh):
    texts = {path: text_with(folders, path, uses, libraries) for path in uses}
    sharp = [path for path in texts if path.endswith('.cs')]
    texts[ARTIFACTS] = toml_text({'artifact': [
        {'name': 'parts', 'kind': 'library', 'sources': sharp}] if sharp else []})
    texts.update(stated(folders.levels))
    texts['.toolchain/config/csharp.toml'] = toml_text({'csharp': {
        'rules': [path for path, _ in fresh],
        'references': ['{build}/third_party/%s/%s.dll' % (name, name) for name, (language, *_) in libraries.items()
                       if language == 'csharp']}})
    texts[SOURCES] = toml_text({'source': [
        {'name': name, 'url': 'third_party/%s.zip' % name, 'sha256': hashlib.sha256(data).hexdigest(),
         'into': '{build}/third_party/%s' % name, 'license': 'license'} for name, data in archives.items()]})
    return Project('adapters', (), (*texts.items(), *fresh, *(
        ('third_party/%s.zip' % name, data) for name, data in archives.items())))


def drawn_users(draw, folders, languages, inside):
    libraries, close = {}, draw.pick(('csharp', 'slang'))
    for at, language in enumerate(languages):
        mine = [path for path, row in folders.files.items() if row[0] == language]
        home = folders.files[draw.pick(mine)][1]
        near = [path for path in mine if folders.files[path][1] == home]
        pair = [next(path for path in mine if folders.files[path][1] == one) for one in folders.pair]
        more = [] if language == close else draw.some(mine)[:draw.below(3)]
        users = near[:1] if inside else list(dict.fromkeys(pair + more))
        libraries[at] = language, users
    return libraries


def passed_on(folders, second, libraries, uses):
    name = next(name for name, row in libraries.items() if row[:2] == (second, False))
    user, other = (next(path for path, row in folders.files.items() if row[:2] == (second, one))
                   for one in folders.pair)
    libraries[name] = (*libraries[name][:2], [user])
    uses[other] = [user]


def judged(folders, libraries, uses, said):
    lines = [line for line in said.lines() if 'these files use it from more than 1 folder' in line]
    told = {line.split(' is a library of others')[0].strip(): set(line.split('folder: ')[1].split()) for line in lines}
    wanted = spread(folders, libraries, uses)
    rows = ['%s of %s: %s: %d %s' % (SPREAD, SPOKEN[libraries[name][0]], name, said.status, said.text[-900:])
            for name in wanted if name not in told]
    rows += ['%s: %s' % (CLOSE, name) for name, users in wanted.items()
             if name not in told and {folders.files[path][1] for path in users} == set(folders.pair)]
    claim(not rows, *rows)
    claim(set(told) <= set(wanted), '%s: %s' % (ALSO, sorted(set(told) - set(wanted))))
    for name, users in wanted.items():
        claim(told[name] == users or len(users) > 8, '%s: %s has %s, and the check gives %s' % (
            USERS, name, sorted(users), sorted(told[name])))
    claim(bool(said.status) == bool(wanted), '%s: %d %s' % (
        GREEN if wanted else RED, said.status, said.text[-2000:]))


def holds(draw, world):
    second = ('c', 'cxx')[int(draw.seed) % 2]
    folders, tools = Folders(draw, ('csharp', 'slang', second)), world.tools.with_store(STORE)
    languages = draw.order(['csharp', 'slang', second]) + [draw.pick(('csharp', 'slang', second))]
    names, owned, archives, answers = [draw.word() for _ in languages], [False, False, False, True], {}, []
    for name, language, ours in zip(names, languages, owned):
        archives[name] = packed(library_of(world, language, name, ours))
    for inside in (False,) if world.aimed.startswith((SPREAD, CLOSE, ALSO)) else (True, False):
        libraries = {names[at]: (language, owned[at], users) for at, (language, users) in drawn_users(
            draw, folders, languages, inside).items()}
        uses = {path: [] for path in folders.files} if inside else folders.drawn(draw, False)
        if not inside:
            passed_on(folders, second, libraries, uses)
        root = world.folder('project', project_of(folders, libraries, archives, uses,
                                                   [FRESH] if world.aimed == ENDED else []))
        said = tools.run(root, 'fetch')
        claim(said.status == 0, '%s: %d %s' % (
            REFUSED, said.status, said.text[-2000:]))
        judged(folders, libraries, uses, ended(tools.run(root, 'outside_libraries'), 'outside_libraries'))
        answers.append((libraries, uses))
    return repr(answers)

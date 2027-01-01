# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""small_projects makes small projects, with any mix of languages. A project is
a value: its files depend on nothing else. So the same value in an empty folder
is what a build from nothing starts with.

draw_project  1 program or more, each in a language and a folder of its own.
draw_program  A project with only C# has folders with the names of C#.
files_of      The path and the text of each file.
made          An artifact copies the part of such a program into the build, and
              the program reads the copy. The part has an other name than the
              copy, so only the build gives the name that the program includes.
proof_of      The package starts each program that it ships.
unreleased    The project states no package, so it has no releases.
only_tested   The programs of these names are only for the tests. A run always
              builds a program that the project ships.
sources_of    A hidden number stands in a part that no program reads.
write         Changes only what differs, as a person does. It leaves the build
              folder alone.
"""
import dataclasses
import os
import tomllib
from pathlib import Path

from projects.languages import BAR, LANGUAGES
from projects.put_files import put_data
from projects.toml_text import toml_text

HERE = Path(__file__).resolve().parents[2]
README = '''# {name}

It writes numbers, and has nothing else to do.

## Security

Report a vulnerability in private: https://example.org/{name}/advisories.

## Install

Python and git.

## Usage

Run `python project.py build`.

## Contributing

Ask for a change: https://example.org/{name}/issues.

## License

AGPL-3.0-only. The file `license` holds the text.
'''
SETTINGS = '''[toolchain]
repository = "https://example.org/tools"
commit = "0123456789012345678901234567890123456789"

[project]
name = "{name}"
license = "AGPL-3.0-only"
notice = ["SPDX-FileCopyrightText: <year> <holder>", "", "SPDX-License-Identifier: AGPL-3.0-only"]
targets = ["x86_64-windows-gnu", "x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-windows-gnu"]

[check]
layers = [[{layers}]]

[test]
timeout = 60
'''
ARTIFACT = '''[[artifact]]
name = "{name}"
kind = "program"
sources = [{sources}]
{more}
'''
GIVEN = ('_part.', '_given.'), ('_PART_', '_GIVEN_')
COPIED = '''[[artifact]]
name = "{name}_part.{header}"
kind = "file"
sources = [{sources}]
'''
CASE = '''[[case]]
name = "{name} writes its number"
run = [{run}]
process = "status"
kind = "whole"
catches = "a program that does not start"
claims = {{ status = 0, line = ["{line}"] }}
false = {{ run = ["{{python}}", "-c", "print()"], breaks = "line" }}

'''


PACKAGE = '.toolchain/config/package.toml'


@dataclasses.dataclass(frozen=True)
class Program:
    name: str
    language: str
    folder: str
    number: int
    hidden: int = None
    made: bool = False

    def words(self):
        title = ''.join(part.title() for part in self.name.split('_'))
        source = LANGUAGES[self.language].part[0].rpartition('.')[2]
        return {'name': self.name, 'title': title, 'upper': self.name.upper(), 'folder': self.folder,
                'number': self.number, 'next': self.number + 1, 'bar': BAR, 'header': source, 'ending': source.upper()}

    def line(self):
        return LANGUAGES[self.language].line.format(**self.words())


@dataclasses.dataclass(frozen=True)
class Project:
    name: str
    programs: tuple
    more: tuple = ()

    def changed(self, **keys):
        return dataclasses.replace(self, **keys)


def draw_program(draw, language, sharp):
    program = Program(draw.word(), language, '', draw.below(1000))
    return dataclasses.replace(program, folder='src/' + program.words()['title' if sharp else 'name'])


def draw_project(draw, least=1, languages=tuple(LANGUAGES)):
    chosen = draw.some(languages, least)
    return Project(draw.word(), tuple(draw_program(draw, language, set(chosen) == {'csharp'}) for language in chosen))


def quoted(paths, words):
    return ', '.join('"%s"' % path.format(**words) for path in paths)


def part_of(program):
    path, text = LANGUAGES[program.language].part
    for name, given in GIVEN if program.made else ():
        path, text = path.replace(name, given), text.replace(name, given)
    return path, text


def sources_of(program):
    row, words = LANGUAGES[program.language], program.words()
    texts = {path.format(**words): text.format(**words) for path, text in (row.source, part_of(program))}
    texts.update({path.format(**words) + '/place.txt': 'A file that hides another one can come here.\n'
                  for path in row.near[:1] if not program.made})
    if program.hidden is not None:
        far = row.part[0].format(**words)
        texts[far.replace('/far/', '/near/')] = texts[far]
        texts[far] = row.part[1].format(**{**words, 'number': program.hidden})
    return texts


def artifact_of(program):
    row, words = LANGUAGES[program.language], program.words()
    named = [row.source[0]] + [row.part[0]] * (row.name == 'csharp')
    if program.made:
        copied = '{out}/%s_part.%s' % (program.name, words['header'])
        return COPIED.format(sources=quoted(part_of(program)[:1], words), **words) + '\n' + ARTIFACT.format(
            name=program.name, more='include = ["{out}"]\ninputs = ["%s"]\n' % copied, sources=quoted(named, words))
    return ARTIFACT.format(name=program.name, more='include = [%s]\n' % quoted(row.near, words) if row.near else '',
                           sources=quoted(named, words))


def proof_of(program):
    words = LANGUAGES[program.language].run.format(**program.words())
    return '    { run = [%s], claims = { status = 0, line = ["%s"] } },\n' % (
        words.replace('{out}', '{package}'), program.line())


def files_of(project):
    texts = {name: (HERE / name).read_bytes() for name in ('license', 'project.py', '.gitattributes', '.gitignore')}
    texts['readme.md'] = README.format(name=project.name)
    texts['.toolchain/project.toml'] = SETTINGS.format(name=project.name, layers=', '.join(
        '"%s"' % program.folder for program in project.programs))
    built = [program for program in project.programs if LANGUAGES[program.language].built]
    texts['.toolchain/config/artifacts.toml'] = '\n'.join(map(artifact_of, built))
    texts[PACKAGE] = '[package]\nrun = [\n%s]\n' % ''.join(map(proof_of, built))
    cases = [CASE.format(name=program.name, run=LANGUAGES[program.language].run.format(**program.words()),
                         line=program.line())
             for program in project.programs]
    texts['tests/cases/main.toml'] = 'code = ["src/*/*"]\n\n' + ''.join(cases)
    for program in project.programs:
        texts.update(sources_of(program))
    texts.update(project.more)
    return texts


def unreleased(project):
    return project.changed(more=(*project.more, (PACKAGE, '')))


def only_tested(project, names):
    path = '.toolchain/config/artifacts.toml'
    table = tomllib.loads(files_of(project)[path])
    for row in table['artifact']:
        row.update({'test': True} if row['name'] in names else {})
    return project.changed(more=(*project.more, (path, toml_text(table))))


def write(folder, texts):
    there = {path.relative_to(folder).as_posix(): path for path in folder.rglob('*') if path.is_file()
             and path.relative_to(folder).parts[0] not in ('build', '.git')} if folder.is_dir() else {}
    for name in set(there) - set(texts):
        there[name].unlink()
        parent = there[name].parent
        while parent != folder and not os.listdir(parent):
            parent.rmdir()
            parent = parent.parent
    for name, text in texts.items():
        path = folder / name
        data = text if isinstance(text, bytes) else text.encode()
        if not path.is_file() or path.read_bytes() != data:
            path.parent.mkdir(parents=True, exist_ok=True)
            put_data(path, data)

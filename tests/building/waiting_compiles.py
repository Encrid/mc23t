# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""waiting_compiles: a source that the build makes is compiled when its maker has
written it, and never from an old file.

Each program gives the number of its source as its status, and its case knows
the number. So a program from an old text is not as written.

beside   The maker writes the source beside its output, and the program names the
         output in inputs. A second program names the same output.
itself   The source is the output of its maker.
WAITS    Without the wait, the first build is right or wrong by luck. So the rule
         reads the steps of the build, and looks what each of them waits for.
STAGED   The outputs go into their place at once, or all of them at the end.
sharp    A library of C# uses a type whose source the build makes. A check reads
         the code before a build, so it lets the build make that source first.
         The same library with that source written gives the right answer. No
         check judges the text of the made source. The maker also writes it
         beside its output. If it is gone then, the maker runs again. With no
         maker, or with one that does not write it, the check says what to do.
changes  What happens between 2 builds of a project. gone removes each made
         source, and old writes a different number into it.
commanded
         The source is in a folder of its own, and inputs names nothing. So a
         command must have made it before the build. The rule writes it, and then
         takes it away.
"""
import json
import tomllib

from projects.claims import claim, need_refusal
from projects.put_files import put_data
from projects.small_projects import Project, draw_program, files_of
from projects.toml_text import toml_text

EMPTY = 'a made source is compiled in an empty folder'
CHANGED = 'a program has the last text of its made source'
GONE = 'a made source that is gone or old is made again'
WAITS = 'each step that reads a made source waits for its maker'
NAMED = 'a source that an artifact makes and inputs does not name is refused'
ABSENT, COMMAND = 'a source that nobody makes is refused', 'a source that a command made before the build is compiled'
SHARP = 'a check of C# reads a made source as the build does'
SHARP_GONE = 'a check of C# lets the maker write a source again that is gone'
SHARP_ABSENT = 'a check of C# refuses a source that is not there and has no maker'
CLAIMS = EMPTY, CHANGED, GONE, WAITS, NAMED, ABSENT, COMMAND, SHARP, SHARP_GONE, SHARP_ABSENT
FAULTS = {
    'a made source waits for the end of the build': (
        'building/build_graph.py', 'place if placed is None or output in placed else', 'place if placed is None else',
        EMPTY),
    'a source is no input of its maker': (
        'building/build_graph.py', "read_files = [(root / source).as_posix() for source in mine['sources']]",
        'read_files = []', CHANGED),
    'nobody looks if a made source is still there': (
        'building/made_sources.py', 'if None in now.values() or any(held.get(path) != state for path, state in '
        'now.items()):', 'if False:', GONE),
    'an old text counts as the made one': (
        'building/made_sources.py', 'if None in now.values() or any(held.get(path) != state for path, state in '
        'now.items()):', 'if None in now.values():', GONE),
    'a compile does not wait for a made source': (
        'building/made_sources.py', "step['args'] += waits if source in made else []", "step['args'] += []", WAITS),
    'an output that is a source needs no name in inputs': (
        'building/made_sources.py', 'if full in makers and full not in given:', 'if False:', NAMED),
    'a source that is not there is no fault': (
        'building/made_sources.py', 'if not (root / path).is_file():', 'if False:', ABSENT),
    'each source in the folder of the outputs needs a maker': (
        'building/made_sources.py', 'if not (root / path).is_file():', 'if True:', COMMAND),
    'a check of C# looks for the files of a made source': (
        'building/csharp/compile_groups.py', " if not made_source(values, one)]", ']', 'NotImplementedError: ', SHARP),
    'a check of C# runs before the source is made': (
        'building/csharp/compile_groups.py', '    inputs_made(config, values, needing)\n', '', SHARP),
    'a check of C# compiles without the made source': (
        'building/csharp/compile_groups.py', "values['csharp_usings'] + sources_made[output]",
        "values['csharp_usings']", 'System.IO.InvalidDataException: ', SHARP),
    'a check does not look if a made source is still there': (
        'building/made_inputs.py', ', readers=[(artifact, None, mine, None) for artifact, mine in needing]', '',
        SHARP_GONE),
    'a check of C# reads a source that is not there': (
        'building/csharp/compile_groups.py', "            need_there(mine['name'], Path(values['root']), path)\n",
        '            pass\n', SHARP_ABSENT)}
NOT_THERE = ('that file is not there: run the command that makes it, or name in inputs of %s the output of an artifact '
             'that writes it')
SHARP_CHECKS, SHARP_PATH = ('csharp_style', 'csharp_analyzers'), 'src/Uses/Uses.cs'
SHARP_MADE = '''namespace Uses;

internal static class Made
{
	internal const int Number = %d;
}
'''
SHARP_USES = '''namespace Uses;

public static class Uses
{
	public static int GetNumber()
	{
		return %s;
	}
}
'''
STAGED = False, True
CODE = '''int main(void)
{
    return (%d);
}
'''
MAKES = '''import sys
from pathlib import Path

folder = Path(sys.argv[1])
folder.mkdir(parents=True, exist_ok=True)
(folder / 'types.c').write_text(Path('data/beside.c').read_text(encoding='utf-8'), encoding='utf-8')
Path(sys.argv[2]).write_text('{}', encoding='utf-8')
'''
KIND = {'makes': {'output': '{name}.json', 'steps': [
    {'run': ['{python}', '-I', 'tools/makes.py', '{manifest}', '{output}']}]}}
BESIDE, ITSELF = '{out}/%s/types.c', '{out}/%s.c'
ARTIFACTS = '.toolchain/config/artifacts.toml'


class Shape:
    def __init__(self, draw, staged):
        self.staged, self.maker, self.copied = staged, draw.word(), draw.word()
        self.beside, self.itself, self.second = draw.word(), draw.word(), draw.word()
        self.folder, self.numbers = self.maker, [1 + one for one in draw.order(range(90))]
        self.given = {self.beside: ['{out}/%s/%s.json' % (self.maker, self.maker)],
                      self.itself: [ITSELF % self.copied], self.second: ['{out}/%s/%s.json' % (self.maker, self.maker)]}

    def texts(self, number):
        sources = {self.beside: BESIDE % self.folder, self.itself: ITSELF % self.copied,
                   self.second: 'src/%s/main.c' % self.second}
        rows = [{'name': self.maker, 'kind': 'makes', 'sources': ['tools/makes.py', 'data/beside.c'],
                 'folder': self.maker, 'manifest': ['{out}/' + self.maker]},
                {'name': self.copied + '.c', 'kind': 'file', 'sources': ['data/itself.c']}]
        rows += [{'name': name, 'kind': 'program', 'sources': [source], **(
            {'inputs': self.given[name]} if self.given[name] else {})} for name, source in sources.items()]
        status = {self.beside: number, self.itself: number + 1, self.second: 0}
        settings = files_of(Project(self.maker, ()))['.toolchain/project.toml'].replace(
            'layers = [[]]', 'layers = [["src/%s"]]' % self.second)
        return {ARTIFACTS: toml_text({'kinds': KIND, 'artifact': rows}),
                '.toolchain/project.toml': settings + '\n[build]\nstaged = true\n' * self.staged,
                'tests/cases/main.toml': 'code = ["src/*/*"]\n' + toml_text({'case': [
                    case_with(name, one) for name, one in status.items()]}),
                'tools/makes.py': MAKES, 'data/beside.c': CODE % number, 'data/itself.c': CODE % (number + 1),
                'src/%s/main.c' % self.second: CODE % 0}


def case_with(name, status):
    return {'name': name, 'run': ['{out}/%s{exe}' % name], 'process': 'status', 'kind': 'whole',
            'catches': 'a program from an old text', 'claims': {'status': status},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(99)'], 'breaks': 'status'}}


def tested(world, shape, name, number):
    root = world.folder(name, Project(shape.maker, (), tuple(shape.texts(number).items())))
    return world.run(root, 'test')


def need_number(world, shape, name, number, why):
    said = tested(world, shape, name, number)
    if why == EMPTY:
        need_waits(shape, outputs_in(world, name))
    claim(said.status == 0, '%s: %d in a %s build: %s' % (
        why, number, 'staged' if shape.staged else 'plain', said.text[-2000:]))


def outputs_in(world, name):
    return next((world.place / name / 'build').glob('*-*/scratch'))


def made_ones(shape, out):
    return [out / shape.maker / 'types.c', out / (shape.copied + '.c')]


def need_waits(shape, out):
    steps = json.loads((out / 'obj' / 'graph.json').read_text(encoding='utf-8'))['steps']
    for path in made_ones(shape, out):
        readers = [step for step in steps if any(
            one['kind'] in ('file', 'input') and one['value'].endswith('/%s' % path.relative_to(out).as_posix())
            for one in step['args'])]
        lone = [step['name'] for step in readers if not any(one['kind'] == 'placed' for one in step['args'])]
        claim(readers and not lone, '%s: %s: %s of %d' % (WAITS, path.name, lone, len(readers)))


def changes(world, shape, name):
    first, second, old = shape.numbers[:3]
    need_number(world, shape, name, first, EMPTY)
    if world.aimed in ('', CHANGED):
        need_number(world, shape, name, second, CHANGED)
        need_number(world, shape, name, first, CHANGED)
    for text in (None, CODE % old) if world.aimed in ('', GONE) else ():
        for path in made_ones(shape, outputs_in(world, name)):
            path.unlink()
            if text:
                put_data(path, text.encode())
        need_number(world, shape, name, first, GONE)


def commanded(world, shape, name):
    number = shape.numbers[0]
    given = dict(shape.given)
    shape.given[shape.itself] = []
    said = tested(world, shape, name, number)
    need_refusal(said, NAMED, 'the artifact %s.c makes it: name that file in inputs of %s too' % (
        shape.copied, shape.itself))
    shape.given, shape.folder = {**given, shape.beside: []}, 'given_' + shape.maker
    source = outputs_in(world, name) / shape.folder / 'types.c'
    source.parent.mkdir()
    put_data(source, (CODE % number).encode())
    need_number(world, shape, name, number, COMMAND)
    source.unlink()
    said = tested(world, shape, name, number)
    need_refusal(said, ABSENT, NOT_THERE % shape.beside)


def sharp_root(world, way, table, rows, texts):
    return world.folder(way, Project(way, (), (
        (ARTIFACTS, toml_text({**table, 'kinds': KIND, 'artifact': [*table['artifact'], *rows]})),
        ('tools/makes.py', MAKES.replace('types.c', 'Made.cs').replace('beside.c', 'made.txt')), *texts.items())))


def sharp_answers(world, root, why, answers):
    for check in SHARP_CHECKS:
        said = world.run(root, check)
        found = sorted(line for line in said.lines() if line.startswith(SHARP_PATH))
        claim(said.status in (0, 1) and 'error CS' not in said.text and 'CS0103' not in said.text,
              '%s: %s: %s' % (why, check, said.text[-2000:]))
        claim(answers.setdefault(check, found) == found, '%s: %s: %s, and not %s' % (
            why, check, found, answers[check]))
        named = [line for line in said.lines() if 'build/' in line and '.cs:' in line]
        claim(not named, '%s: nobody wrote that file, and a check names it: %s' % (why, named))


def sharp_checked(draw, world):
    project = Project(draw.word(), (draw_program(draw, 'csharp', True),))
    texts, name, maker, answers = files_of(project), draw.word(), draw.word(), {}
    table, written = tomllib.loads(texts.pop(ARTIFACTS)), 'src/Uses/Made.cs'
    number = draw.pick(('Made.Number', 'Made.Number + 1'))
    texts.update({SHARP_PATH: SHARP_USES % number, 'data/made.txt': SHARP_MADE % draw.below(90)})
    library = {'name': name, 'kind': 'library', 'sources': [SHARP_PATH, written]}
    sharp_answers(world, sharp_root(world, 'written', table, [library], {**texts, written: texts['data/made.txt']}),
                  SHARP, answers)
    if world.aimed in ('', SHARP):
        given = '{out}/%s.cs' % name
        rows = [{'name': name + '.cs', 'kind': 'file', 'sources': ['data/made.txt']},
                {**library, 'sources': [SHARP_PATH, given], 'inputs': [given]}]
        sharp_answers(world, sharp_root(world, 'made', table, rows, texts), SHARP, answers)
    makes = {'name': maker, 'kind': 'makes', 'sources': ['tools/makes.py', 'data/made.txt'], 'folder': maker,
             'manifest': ['{out}/' + maker]}
    library['sources'] = [SHARP_PATH, '{out}/%s/Made.cs' % maker]
    rows = [makes, {**library, 'inputs': ['{out}/%s/%s.json' % (maker, maker)]}]
    sharp_answers(world, sharp_root(world, 'beside', table, rows, texts), SHARP, answers)
    source = outputs_in(world, 'beside') / maker / 'Made.cs'
    source.unlink()
    root = sharp_root(world, 'beside', table, rows, texts)
    if world.aimed in ('', SHARP_GONE):
        sharp_answers(world, root, SHARP_GONE, answers)
    source.unlink(missing_ok=True)
    root = sharp_root(world, 'beside', table, [makes, library], texts)
    need_refusal(world.run(root, SHARP_CHECKS[0]), SHARP_ABSENT, NOT_THERE % name)
    other = {**rows[1], 'sources': [SHARP_PATH, '{out}/%s/%s.cs' % (maker, name)]}
    root = sharp_root(world, 'beside', table, [makes, other], texts)
    need_refusal(world.run(root, SHARP_CHECKS[0]), SHARP_ABSENT, NOT_THERE % name)
    return number


def holds(draw, world):
    numbers, shapes = [], [Shape(draw.inner(str(staged)), staged) for staged in STAGED]
    sharp = SHARP, SHARP_GONE, SHARP_ABSENT
    if world.aimed in ('', *sharp):
        numbers = [sharp_checked(draw.inner('csharp'), world)]
    for shape in shapes if world.aimed not in sharp else ():
        name = 'staged' if shape.staged else 'plain'
        changes(world, shape, name)
    if world.aimed in ('', NAMED, ABSENT, COMMAND):
        commanded(world, shapes[-1], 'staged')
    return repr(numbers + [(shape.numbers, shape.maker, shape.copied) for shape in shapes])

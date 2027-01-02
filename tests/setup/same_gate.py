# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""same_gate: CI runs the commands that a person can run, on each target of the
project, and a green CI means that all of them passed.

The rule runs the steps of ci.yml for a drawn project, and `gate` as a person
does. In a copy of the tools, 5 tools have a new end: they write down how they
were called, and stop as the rule tells. So the rule sees each command and
compiles nothing.

GATES     What each gate runs, for which branch, language and system. The rule
          states it a second time, and compares it with what the CI did.
row_faults    The CI makes a job for each gate and each target, on a machine of
              that target. 1 project has C and a shader, and 1 has only Python.
fetch_faults  Only 1 gate needs LLVM, and it is for Linux. So the rule runs the
              fetch step of each gate on each machine.
gate_faults   Each gate of CI runs its commands. A branch of the releases has all
              gates, so the rule runs these steps and the fetch steps for it.
PROJECTS      The name of each one, if it has only Python, and if it has
              releases. With none, it has 1 branch, and that branch gets the
              gates of both. A person then names no branch.
page_faults   A change of a page alone. No group then measures a file, so the command
              that measures gets a word for it, and each other one refuses that.
person_faults A person gets the commands of all gates of that branch, for each
              branch. The project of Python has fewer jobs, and no command of
              its own.
red_faults    Each command of the first gate ends red 1 time. Then the gate is
              red, and it still runs the commands after it.
wrong_parts   A run with a planted fault needs only the part with its claim.
last_faults   The job that the rules of a branch ask for. It must run after a red
              gate too, and its name must hold the branch. So a pull request
              that gets a new base is not green with the result of the old one.
"""
import dataclasses
import json
import platform
import tomllib

from projects.claims import claim
from projects.drawn_repository import committed, pointed, repository
from projects.put_files import put_text
from projects.small_projects import draw_project, files_of, unreleased, write
from setup.git_repository import GIT, need_git
from setup.workflow_files import LINUX, READABLE, SAID, Job, filled, workflow_read

CI = '../../.github/workflows/ci.yml'
JOBS = '          rows=$(python project.py gate --jobs --into "$INTO")\n          echo "rows=$rows" >>'
ROWS, RUNS = 'CI has a job for each gate and target', 'CI runs each command of a gate'
FETCHES = 'CI fetches what a gate needs'
PERSON, RED = 'a person runs what CI runs', 'a red command makes its gate red'
AFTER, LAST = 'a gate runs the commands after a red one', 'the last job runs after a red gate'
RESULT, NAME = 'the last job is green only after a green gate', 'the last job has a name for each branch'
ONLY = 'the only branch of a project gets each gate'
TOLD = 'a gate for a branch that is not there names each branch of the project 1 time'
LISTED = 'a list of jobs that fails makes its step red'
PAGES = 'only a command that measures may measure no file'
MACHINE, STEPS = 'each job is on a machine of its target', 'each step of a good project is green'
CLAIMS = (ROWS, RUNS, FETCHES, PERSON, RED, AFTER, LAST, RESULT, NAME, ONLY, TOLD, LISTED, PAGES, MACHINE, STEPS, GIT,
          *READABLE)
FAULTS = {
    'a gate runs only for the first target': (
        'setup/gate.py', "for target, row in config['targets'].items()",
        "for target, row in [*config['targets'].items()][:1]",
        ROWS),
    'a gate of the releases runs for each branch': (
        'setup/gate.py', "if sides & set(gate['into']) and", 'if', ROWS),
    'the only branch gets the gates of a work branch': (
        'setup/gate.py', "if sides & set(gate['into']) and", "if max(sides) in gate['into'] and", ONLY),
    'a person gets the gates of a branch that is not there': (
        'setup/gate.py', "args.into or branches_of(config)['work']", "args.into or config['branches']['work']", ONLY),
    'the only branch is named 2 times': (
        'setup/gate.py', "' or '.join(dict.fromkeys(branches.values()))", "' or '.join(branches.values())", TOLD),
    'a gate for C runs in each project': (
        'setup/gate.py', "and set(gate.get('languages', languages)) & set(languages)", '', ROWS),
    'a gate with a sanitizer runs where there is none': (
        'setup/gate.py', "and ('needs' not in gate or row[gate['needs']])", '', ROWS),
    'a gate runs no group of cases': (
        'setup/gate.py', 'words[:-1] + [one', 'words[:-1] + [one[:0]', RUNS),
    'each command may measure no file': (
        'setup/gate.py', ' if one != NO_FILE or MEASURES & {*words}]', ']', PAGES),
    'CI gets no LLVM for its gate': (
        CI, "run: python project.py fetch --tests ${{ matrix.gate == 'sanitize' && '--llvm' || '' }}",
        'run: python project.py fetch --tests', FETCHES),
    'a person gets only the first gate': (
        'setup/gate.py', "names = [row['gate'] for row in rows if row['target'] == target] or",
        "names = [row['gate'] for row in rows if row['target'] == target][:1] or", PERSON),
    'a red command leaves its gate green': (
        'setup/gate.py', "return die('failed: ' + ', '.join(failed)) if failed else", 'return', RED),
    'the first red command ends its gate': (
        'setup/gate.py',
        "failed = [' '.join(words) for name in names for words in commands(name, target, commits, groups)\n"
        '              if not ran(args.root, words)]',
        "failed = next(([' '.join(words)] for name in names for words in commands(name, target, commits, groups)\n"
        '                   if not ran(args.root, words)), [])', AFTER),
    'a red gate skips the last job': (
        CI, '    needs: gate\n    if: always()\n', '    needs: gate\n', LAST),
    'the last job takes a gate that did not run': (
        CI, 'test "$RESULT" = success', 'test "$RESULT" != failure',
        RESULT),
    'the last job has 1 name for each branch': (
        CI, 'name: check (${{ github.base_ref }})', 'name: check', NAME)}
FAULTS_OF = {'Linux': {'a list of jobs that fails leaves its step green': (
    CI, JOBS, '          echo "rows=$(python project.py gate --jobs --into "$INTO")" >>',
    LISTED)}}
STAND_IN = '''

def main():
    import json
    import pathlib
    import sys
    place = pathlib.Path('{place}')
    words = ['{name}', *sys.argv[1:]]
    if '--root' in words:
        at = words.index('--root')
        del words[at:at + 2]
    with open(place / 'calls.txt', 'a', encoding='utf-8') as file:
        file.write(json.dumps(words) + '\\n')
    red = place / 'red.txt'
    if red.is_file() and red.read_text(encoding='utf-8') == ' '.join(words[:2]):
        sys.exit('{name} is red')
'''
PROJECTS = ('first', False, True), ('second', True, True), ('third', False, False)
ALONE = 'only'
LOCAL = '[toolchain]\nfolder = "%s"\nstore = "%s"\n'


@dataclasses.dataclass(frozen=True)
class Gate:
    runs: tuple
    into: tuple = ('work', 'release')
    only_c: bool = False


GATES = {'test': Gate(('check --commits {commits}', 'test {groups}', 'build --pack --target {target}')),
         'debug': Gate(('test --debug {groups}',)),
         'sanitize': Gate(('clang_tidy', 'test --sanitize {groups}'), only_c=True),
         'break': Gate(('test --break --masks all {groups}',), into=('release',)),
         'measure': Gate(('test --branches --leaks {groups}',), into=('release',))}


@dataclasses.dataclass(frozen=True)
class Case:
    root: object
    side: str
    into: str
    base: str
    head: str
    page: str
    targets: tuple
    only_python: bool

    def rows(self):
        return {(name, target) for name, gate in GATES.items() for target in self.targets
                if self.side in (*gate.into, ALONE) and (not gate.only_c or 'linux' in target and not self.only_python)}

    def commands(self, name, target):
        words = {'commits': '%s..%s' % (self.base, self.head), 'target': target, 'groups': '--group main'}
        return [line.format(**words) for line in GATES[name].runs]

    def names(self, row):
        return {'github.base_ref': self.into, 'github.event.pull_request.base.sha': self.base,
                'github.event.pull_request.head.sha': self.head, **{'matrix.' + key: one for key, one in row.items()}}


def stand_ins(tools, place):
    home = tools.home / 'src' / 'code'
    for name in ('fetching/fetch', 'checks/check', 'testing/test', 'building/build', 'checks/c/clang_tidy'):
        path = home / (name + '.py')
        put_text(path, path.read_text(encoding='utf-8') + STAND_IN.format(
            name=name.rpartition('/')[2], place=place.as_posix()))


def called(path):
    lines = path.read_text(encoding='utf-8').splitlines() if path.is_file() else []
    path.unlink(missing_ok=True)
    return [' '.join(json.loads(line)) for line in lines]


def commands_run(calls):
    return [one for one in called(calls) if not one.startswith('fetch')]


def cases_of(draw, world, kind, branches, targets):
    name, only_python, released = kind
    tools, languages = world.tools, ('python',) if only_python else ('c', 'slang')
    project = draw_project(draw, least=len(languages), languages=languages)
    root, texts = world.place / name / 'work', files_of(project if released else unreleased(project))
    branches = branches if released else {ALONE: branches['release']}
    stated = '.toolchain/project.toml'
    texts[stated] = '\n'.join('targets = %s' % json.dumps(targets) if line.startswith('targets = ') else line
                              for line in texts[stated].splitlines()) + '\n'
    source = next(path for path in sorted(texts) if path.startswith('src/') and path.endswith(('.c', '.py')))
    changed = {**texts, source: texts[source] + '\n'}
    write(root, changed)
    put_text(root / '.toolchain' / 'config' / 'toolchain.local.toml', 
        LOCAL % (tools.home.as_posix(), tools.store.as_posix()))
    repository(root)
    base = committed(root, 'the first one', texts=texts)
    head = committed(root, 'the second one', base, texts=changed)
    page = committed(root, 'the third one', head, texts={**changed, 'docs/page.md': '# The page\n'})
    pointed(root, 'mine', {'heads/mine': head, **{'heads/' + one: base for one in branches.values()}})
    need_git(root, 'read-tree', 'HEAD')
    return [Case(root, side, into, base, head, page, tuple(targets), only_python) for side, into in branches.items()]


def row_faults(case, rows):
    found = {(row['gate'], row['target']) for row in rows}
    what = 'a project of %s into %s' % ('Python' if case.only_python else 'C', case.side)
    if found != case.rows() or len(found) != len(rows):
        yield '%s: %s has %s, and not %s' % (ONLY if case.side == ALONE else ROWS, what, sorted(found),
                                             sorted(case.rows()))
    for row in rows:
        right = ('windows' if 'windows' in row['target'] else 'ubuntu', 'aarch64' in row['target'])
        if (row['runner'].partition('-')[0], row['runner'].endswith('-arm')) != right:
            yield '%s: that for %s is on %s' % (MACHINE, row['target'], row['runner'])


def fetch_faults(workflow, case, rows, calls):
    for row in {row['gate']: row for row in rows}.values():
        passes, said = Job(workflow, 'gate', case.root, case.names(row)).step('Fetch')
        claim(passes, '%s: Fetch: %s' % (STEPS, said[-2000:]))
        ran, llvm = called(calls), ' --llvm' if row['gate'] == 'sanitize' else ''
        if ran != ['fetch --tests' + llvm]:
            yield '%s: the gate %s gets %s' % (FETCHES, row['gate'], ran)


def gate_faults(workflow, case, mine, calls):
    for row in mine:
        passes, said = Job(workflow, 'gate', case.root, case.names(row)).step('Gate')
        claim(passes, '%s: Gate: %s' % (STEPS, said[-2000:]))
        ran, wanted = commands_run(calls), case.commands(row['gate'], row['target'])
        if ran != wanted:
            yield '%s: %s runs %s, and not %s' % (RUNS, row['gate'], ran, wanted)


def person_faults(world, case, mine, calls):
    alone = case.side == ALONE
    said = world.run(case.root, 'gate', *() if alone else ('--into', case.into))
    ran = [one.replace('..HEAD', '..' + case.head) for one in commands_run(calls)]
    wanted = [one for row in mine for one in case.commands(row['gate'], row['target'])]
    if said.status or sorted(ran) != sorted(wanted):
        yield '%s: into %s it is %s, and not %s: %s' % (
            ONLY if alone else PERSON, case.side, ran, wanted, said.text[-1000:])


def page_faults(world, case, mine, calls):
    said = world.run(case.root, 'gate', '--into', case.into, '--commits', '%s..%s' % (case.head, case.page))
    more = {'base': case.head, 'head': case.page}
    wanted = [one + ' --unmeasured' * ('--branches' in one) for row in mine for one in dataclasses.replace(
        case, **more).commands(row['gate'], row['target'])]
    ran = commands_run(calls)
    if said.status or sorted(ran) != sorted(wanted):
        yield '%s: it is %s, and not %s: %s' % (PAGES, ran, wanted, said.text[-1000:])


def told_faults(world, case, name):
    said = world.run(case.root, 'gate', '--jobs', '--into', name)
    if not said.status or not said.text.rstrip().endswith('no gate is for the branch %s: name %s' % (name, case.into)):
        yield '%s: %s' % (TOLD, said.text)


def red_faults(workflow, case, mine, calls):
    for row in mine[:1]:
        wanted = case.commands(row['gate'], row['target'])
        for red in dict.fromkeys(' '.join(one.split()[:2]) for one in wanted):
            put_text(calls.with_name('red.txt'), red)
            passes, _ = Job(workflow, 'gate', case.root, case.names(row)).step('Gate')
            calls.with_name('red.txt').unlink()
            ran = commands_run(calls)
            if passes:
                yield '%s: %s is green, and %s is red' % (RED, row['gate'], red)
            if ran != wanted:
                yield '%s: %s runs with the red %s only %s' % (AFTER, row['gate'], red, ran)


def last_faults(workflow, case):
    last = workflow['jobs']['check']
    if last.get('if') != 'always()' or last.get('needs') != 'gate':
        yield '%s: it needs %s, if %s' % (LAST, last.get('needs'), last.get('if'))
    for result in ('success', 'failure', 'cancelled', 'skipped'):
        passes, _ = Job(workflow, 'check', case.root, {'needs.gate.result': result}).step('Gates')
        if passes != (result == 'success'):
            yield '%s: it is %s after %s' % (RESULT, 'green' if passes else 'red', result)
    if len({filled(last['name'], {'github.base_ref': one}) for one in ('dev', 'main')}) < 2:
        yield '%s: so a new base starts no gate' % NAME
    passes, _ = Job(workflow, 'jobs', case.root, {'github.base_ref': 'no_branch'}).step('The jobs of this project')
    if passes:
        yield '%s: no gate is for that branch' % LISTED


def wrong_parts(world, workflow, case, jobs, calls):
    rows, mine = jobs
    first, last = case.side == 'work', case.side == 'release'
    for claims, runs, part in (
            ((FETCHES, STEPS), last, lambda: fetch_faults(workflow, case, rows, calls)),
            ((RUNS, STEPS), last, lambda: gate_faults(workflow, case, mine, calls)),
            ((ONLY if case.side == ALONE else PERSON,), True, lambda: person_faults(world, case, mine, calls)),
            ((PAGES,), last, lambda: page_faults(world, case, mine, calls)),
            ((TOLD,), case.side == ALONE, lambda: told_faults(world, case, 'no_branch')),
            ((RED, AFTER), first, lambda: red_faults(workflow, case, mine, calls)),
            ((LAST, RESULT, NAME, LISTED), first, lambda: last_faults(workflow, case))):
        if runs and (not world.aimed or world.aimed in claims):
            yield from part()


def holds(draw, world):
    tools = world.tools.copied(world.place / 'tools')
    stand_ins(tools, world.place)
    world.tools, calls = tools, world.place / 'calls.txt'
    workflow = workflow_read(tools.home / '.github' / 'workflows' / 'ci.yml')
    table = tomllib.loads((tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))
    machine = [platform.system(), platform.machine()]
    here = next(name for name, row in table['targets'].items() if row['runs_on'] == machine)
    wrong, answers = [], []
    for kind in draw.order(PROJECTS):
        others = draw.some([one for one in table['targets'] if one != here], 1)
        targets = draw.order([here, *others, *({'x86_64-linux-gnu', 'x86_64-windows-gnu'} - {here, *others})])
        for case in cases_of(draw, world, kind, table['branches'], targets):
            job = Job(workflow, 'jobs', case.root, case.names({}))
            passes, said = job.step('The jobs of this project')
            claim(passes, '%s: the list of jobs: %s' % (STEPS, said))
            rows = json.loads(job.outputs()['rows'])
            mine = [row for row in rows if row['target'] == here]
            wrong += row_faults(case, rows)
            wrong += [] if case.only_python else wrong_parts(world, workflow, case, (rows, mine), calls)
            answers.append([kind, case.side, targets])
    claim(not wrong, *wrong)
    print('bash ran each step' if LINUX else SAID)
    return repr(answers)

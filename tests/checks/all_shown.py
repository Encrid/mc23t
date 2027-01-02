# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""all_shown: a check says how many things it read, or what the project does not
have. All faults of all checks are shown, each 1 time and always in the same
order.

The rule puts some faults into a good project, each in a file of its own, and
runs check 2 times. One of the faults is there 2 times, in 2 files.

PLANTS   The texts with a fault, and the check that must show it. {word} is a
         drawn word, and the place of the machine is put together here. LONG
         has the word so often that 2 documents share no passage.
WAYS     How a check says that it is green, or that it is not.
TIME     What can differ: the seconds, a wait for another run, and how many
         answers of slangc the run kept. The number that it needs is the same.
         A run with the facts of each tree says nothing of the trees.
OVER     In a copy of the tools, 1 drawn check ends its whole process. The checks
         after it still run.
GOOD     Only the checks of the plants are red. So the good project is good, also
         with a header that an artifact copies into the build.
LEFT     Some checks build a header first, and hold the build folder for that.
         Each one gives it back at its end, else the others wait for ever. The
         run of the fault ends after PATIENCE seconds. So the long work is done
         before: BUILDER runs alone and has no such limit, and its end gives the
         folder back. Then 2 checks that need the folder have little to do.
chosen   A run with a planted fault asks only what its claim needs: the checks
         that show the plants and FEW more, or 1 run in place of 2.
NEEDED   The checks that show a claim: commit_messages reads nothing here,
         stated_names looks for the header of the build, and 2 checks need the
         build folder. They come first, so each has a process of its own.
BUILDER  A check that makes this header. It runs alone between the 2 runs that
         must be equal, so the first one is always before the build.
"""
import re

from checks.planted_faults import TABLES
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.made_headers import started_made
from projects.put_files import put_text
from projects.small_projects import README, draw_project
from projects.tools import LIMIT

SAME = 'the second run says the same'
READ, COUNTS = 'each check says what it read', 'a check counts the files of its language'
SHOWN, ORDER = 'each fault is shown 1 time', 'the checks have the same order'
OVER = 'a check that ends its process is red, and the others still run'
GOOD = 'only the checks of the planted faults are red'
LEFT, PATIENCE = 'each check ends, also beside one that builds', 30
FAULTS = {
    'a check that read nothing does not say so': (
        'core/report.py', "print('nothing to read: %s' % absent)", "print('no fault in %d %s' % (count, items))",
        READ),
    'only the first fault of a check is shown': (
        'core/report.py', '    for fault in faults:\n', '    for fault in faults[:1]:\n',
        SHOWN),
    'the checks have no order': (
        'checks/check.py', 'in zip(tools, pool.map(lambda tool: checked(tool, args, servers, words), tools)):',
        'in sorted(zip(tools, pool.map(lambda tool: checked(tool, args, servers, words), tools)), '
        'key=lambda one: hash(one[0])):',
        ORDER),
    'a check that ends its process is green': (
        'checks/check.py', "return 1, '%sthe process", "return 0, '%sthe process", OVER),
    'a header of the build counts only after a build': (
        'building/c/file_uses.py',
        "output_of(config, values, artifact)[1].as_posix() for artifact in artifacts(config)]",
        "path.as_posix() for path in Path(values['out']).rglob('*')]", SAME),
    'a kind that only copies is a build of others': (
        'core/other_builds.py', "return 'each' not in kind and (bool(runs_of(kind)) or 'commands' in artifact)",
        "return 'each' not in kind", GOOD),
    'a check keeps the build folder': ('checks/check_server.py', '        folders_left()\n', '', LEFT)}
CLAIMS = READ, COUNTS, SHOWN, ORDER, SAME, OVER, GOOD, LEFT
MOST, FEW = 3, 5
BUILDER = 'code_in_trees'
NEEDED = {READ: ('commit_messages',), SAME: ('stated_names',), GOOD: (BUILDER,),
          LEFT: (BUILDER, 'data_rows')}
LONG = ' '.join(['The program gives a number to {word}'] + ['and to {word}'] * 7) + '.'
ENDER = '''

def main():
    print('%s', flush=True)
    __import__('os')._exit(3)
'''
PLANTS = (
    ('document_links', 'The file [{word}]({word}_none.md) is not there.'),
    ('simplified_english', LONG),
    ('machine_paths', 'The program is in `' + 'C' + ':/Users/{word}/place`.'))
WAYS = re.compile(r'^(no fault in [1-9]\d* |nothing to read: |faults: [1-9])', re.M)
TIME = re.compile(r'\b[\d.]+ s\b|\d+ (?=of them kept from)|^(?:the trees: |[^:\n]+: waits for |waits for ).*\n', re.M)
COUNT = re.compile(r'^no fault in (\d+) ', re.M)


def parts_of(text, tools):
    found, name = {}, None
    for line in text.splitlines():
        name = line if line in tools else name
        found[name] = found.get(name, '') + line + '\n'
    return found


def documents(draw):
    picked = draw.order(PLANTS)[:1 + draw.below(len(PLANTS))]
    return [(tool, 'docs/%s.md' % word, '# The page of %s\n\n%s\n' % (word, text.replace('{word}', word)))
            for tool, text in [picked[0], *picked] for word in [draw.word()]]


def wrong_parts(parts, programs):
    wrong = ['%s: not %s: %s' % (READ, tool, text)
             for tool, text in parts.items() if not WAYS.search(text)]
    for language in {program.language for program in programs}:
        tool = next(iter(TABLES[language]['checks']))
        count = COUNT.search(parts.get(tool, ''))
        wrong += [] if count else ['%s: not %s for %s' % (COUNTS, tool, language)]
    return wrong


def chosen(draw, world, names, plants):
    needed = [*NEEDED.get(world.aimed, ()), *(tool for tool, *_ in plants)]
    more = draw.order(names)[:0 if world.aimed in (SAME, GOOD, LEFT) else FEW]
    return dict.fromkeys(needed + more) if world.aimed in (SHOWN, ORDER, OVER, *NEEDED) else ()


def run(world, tools, root, only=()):
    words = [word for name in only for word in ('--only', name)]
    most = PATIENCE if world.aimed == LEFT and only != (BUILDER,) else LIMIT
    return tools.end(tools.begin(root, 'check', *words), most, LEFT)


def ended_early(draw, world, root, names, only):
    tools, name, word = world.tools.copied(world.place / 'tools'), draw.pick(only or names), draw.word()
    path = next((tools.home / 'src' / 'code' / 'checks').glob('*/%s.py' % name))
    put_text(path, path.read_text(encoding='utf-8') + ENDER % word)
    said = run(world, tools, root, only)
    parts = parts_of(said.text, names)
    claim(said.status and '%s\nthe process of the check ended with 3 ' % word in parts.get(name, '')
          and re.search(r'^check\.py: failed: .*\b%s\b' % name, said.text, re.M), '%s: %s: %s' % (
              OVER, name, said.text[-3000:]))
    claim([one for one in parts if one] == list(only or names), '%s: only %s' % (OVER, list(parts)))
    return name


def holds(draw, world):
    project, plants = started_made(draw, draw_project(draw, languages=draw.order(LANGUAGES)[:MOST])), documents(draw)
    links = ''.join('\nThe page `%s` tells more.\n' % path for _, path, _ in plants)
    more = [('readme.md', README.format(name=project.name).replace('\n## Security', links + '\n## Security'))]
    root = world.folder('project', project.changed(more=(*project.more, *more,
        *((path, text) for _, path, text in plants))))
    checks = {path.stem: path.read_text(encoding='utf-8')
              for path in (world.tools.home / 'src' / 'code' / 'checks').glob('*/*.py')}
    names = sorted(name for name, text in checks.items() if '\ndef main(' in text and '\nDEMAND = ' not in text)
    only = chosen(draw.inner('only'), world, names, plants)
    if world.aimed == OVER:
        return ended_early(draw, world, root, names, only)
    if world.aimed == LEFT:
        before = run(world, world.tools, root, (BUILDER,))
        claim(WAYS.search(before.text), '%s: not %s alone: %s' % (LEFT, BUILDER, before.text[-2000:]))
    runs = {'': [only] * 2, ORDER: [only] * 2, SAME: [only, (BUILDER,), only]}.get(world.aimed, [only])
    said = [TIME.sub('', run(world, world.tools, root, one).text) for one in runs]
    parts = [parts_of(text, checks) for text in said]
    claim(list(parts[0]) == list(parts[-1]) and (not only or list(parts[0])[-len(only):] == list(only)),
          '%s: %s and %s' % (ORDER, list(parts[0]), list(parts[-1])))
    parts[0] = {name: text for name, text in parts[0].items() if name is not None}
    last = list(parts[0])[-1]
    parts[0][last] = parts[0][last].split('\ncheck.py: ')[0]
    wrong = wrong_parts(parts[0], () if only else project.programs)
    for tool, path, _ in plants:
        times = sum(line.startswith(path + ':') for line in parts[0].get(tool, '').splitlines())
        wrong += [] if times == 1 else ['%s: %s of %s %d times: %s' % (SHOWN, tool, path, times, parts[0].get(tool))]
    claim(not wrong, *wrong)
    claim(said[0] == said[-1], '%s: %s\n%s' % (SAME, said[0], said[-1]))
    red = {*(re.findall(r'^check\.py: failed: (.*)$', said[-1], re.M) or [''])[-1].split()}
    planted = {tool for tool, *_ in plants}
    claim(red == planted, '%s: %s, and planted are %s' % (GOOD, sorted(red), sorted(planted)))
    ended = '' if world.aimed else ended_early(draw, world, root, [*parts[0]], ())
    return repr(sorted(parts[0].items())) + ended

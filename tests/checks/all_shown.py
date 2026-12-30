# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""all_shown: a check says how many things it read, or what the project does not
have. All faults of all checks are shown, each 1 time and always in the same
order.

The rule puts some faults into a good project, each in a file of its own, and
runs check 2 times. One of the faults is there 2 times, in 2 files.

PLANTS   The texts with a fault, and the check that must show it. {word} is a
         drawn word, and the place of the machine is put together here.
WAYS     How a check says that it is green, or that it is not.
TIME     The seconds that a run took. They can differ.
"""
import re

from checks.planted_faults import TABLES
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import README, draw_project

FAULTS = {
    'a check that read nothing does not say so': (
        'core/report.py', "print('nothing to read: %s' % absent)", "print('no fault in %d %s' % (count, items))",
        'each check says what it read'),
    'only the first fault of a check is shown': (
        'core/report.py', '    for fault in faults:\n', '    for fault in faults[:1]:\n',
        'each fault is shown 1 time'),
    'the checks have no order': (
        'checks/check.py', 'in zip(tools, pool.map(lambda tool: checked(tool, args), tools)):',
        'in sorted(zip(tools, pool.map(lambda tool: checked(tool, args), tools)), key=lambda one: hash(one[0])):',
        'the checks have the same order')}
CLAIMS = ('each check says what it read', 'a check counts the files of its language', 'each fault is shown 1 time',
          'the checks have the same order', 'the second run says the same')
MOST = 3
LONG = ' '.join(['The program adds a number to a sum'] + ['and to a sum'] * 8) + '.'
PLANTS = (
    ('document_links', 'The file [{word}]({word}_none.md) is not there.'),
    ('simplified_english', LONG),
    ('machine_paths', 'The program is in `' + 'C' + ':/Users/{word}/place`.'))
WAYS = re.compile(r'^(no fault in [1-9]\d* |nothing to read: |faults: [1-9])', re.M)
TIME = re.compile(r'\b[\d.]+ s\b|^the trees: .*\n', re.M)
COUNT = re.compile(r'^no fault in (\d+) ', re.M)


def parts_of(text, tools):
    found, name = {}, None
    for line in text.splitlines():
        name = line if line in tools else name
        found[name] = found.get(name, '') + line + '\n'
    return found


def documents(draw):
    chosen = draw.order(PLANTS)[:1 + draw.below(len(PLANTS))]
    return [(tool, 'docs/%s.md' % word, '# The page of %s\n\n%s\n' % (word, text.replace('{word}', word)))
            for tool, text in [chosen[0], *chosen] for word in [draw.word()]]


def wrong_parts(parts, project):
    wrong = ['each check says what it read: not %s: %s' % (tool, text)
             for tool, text in parts.items() if not WAYS.search(text)]
    for language in {program.language for program in project.programs}:
        tool = TABLES[language]['checks'][0]
        count = COUNT.search(parts.get(tool, ''))
        wrong += [] if count else ['a check counts the files of its language: not %s for %s' % (
            tool, language)]
    return wrong


def holds(draw, world):
    project, plants = draw_project(draw, languages=draw.order(LANGUAGES)[:MOST]), documents(draw)
    links = ''.join('\nThe page `%s` tells more.\n' % path for _, path, _ in plants)
    more = [('readme.md', README.format(name=project.name).replace('\n## Security', links + '\n## Security'))]
    root = world.folder('project', project.changed(more=(*more, *((path, text) for _, path, text in plants))))
    tools = {path.stem for path in (world.tools.home / 'src' / 'code' / 'checks').glob('*/*.py')}
    said = [TIME.sub('', world.run(root, 'check').text) for _ in range(2)]
    parts = [parts_of(text, tools) for text in said]
    claim(list(parts[0]) == list(parts[1]), 'the checks have the same order: %s and %s' % (
        list(parts[0]), list(parts[1])))
    parts[0].pop(None, None)
    last = list(parts[0])[-1]
    parts[0][last] = parts[0][last].split('\ncheck.py: ')[0]
    wrong = wrong_parts(parts[0], project)
    for tool, path, _ in plants:
        times = sum(line.startswith(path + ':') for line in parts[0].get(tool, '').splitlines())
        wrong += [] if times == 1 else ['each fault is shown 1 time: %s of %s %d times: %s' % (
            tool, path, times, parts[0].get(tool))]
    claim(not wrong, *wrong)
    claim(said[0] == said[1], 'the second run says the same: %s\n%s' % (said[0], said[1]))
    return repr(sorted(parts[0].items()))

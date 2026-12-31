# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pull_requests gives read_commits the texts of pull requests, and says what
the check must tell of each one.

BEFORE      What can stand before a mark at the start of a line.
marked      A line for each mark and for each sign before it. A mark of the
            second list counts at each place of a line. The marks come from the
            settings, so this file holds none.
unmarked    Lines that look like a mark and are none.
wrong_pulls The faults of 1 description are in 1 text, so 1 run shows them all.
            The rule knows the number of each line.
"""
import json

from projects.put_files import put_text

HEADED = '## %s\n\nText.\n'
BEFORE = ('', '> ', '- ', '* ', '| ', '# ', '[ ] ', '[x] ', '1. ', '2) ', '<b>', '<a title="<x>">', '> - **')
MARKED, SPELLED = 'a line of attribution is found', 'a mark counts in each form'
TAGGED, WIDE = 'a mark counts behind a tag', 'a character that is not ASCII is found'
LONGER, WITHIN, PLAIN = 'a longer word is no mark', 'a mark in the middle of a line is none', 'a plain line is good'
TITLE, HEADING, ORDER = 'a wrong title is found', 'a lost heading is found', 'the headings have their order'
GOOD_PULL = 'a good pull request passes'
PULLS = MARKED, SPELLED, TAGGED, WIDE, LONGER, WITHIN, PLAIN, TITLE, HEADING, ORDER, GOOD_PULL


def marked(draw, starts, anywhere):
    rows = [(TAGGED if '<' in before else MARKED, before + draw.pick(starts)) for before in BEFORE]
    rows += [(SPELLED, form) for mark in starts for form in (mark.upper(), mark.lower(), mark.replace('-', '  '),
                                                             mark.replace(' ', '-'))]
    rows += [(MARKED, '%s <%s' % (draw.word(), mark + ('>' if mark[-1].isalnum() else draw.word())))
             for mark in anywhere]
    return rows + [(MARKED, '%s %s' % (starts[-1], anywhere[0])), (WIDE, 'caf\xe9 \xe9t\xe9')]


def unmarked(draw, starts):
    worded = [mark for mark in starts if mark[-1].isalnum()]
    return [(LONGER, mark + 'ing') for mark in worded] + [
        (WITHIN, '%s %s' % (draw.word(), mark)) for mark in worded] + [(PLAIN, draw.word()), (PLAIN, '')]


def judged_pull(world, root, title, body):
    put_text(root / 'event.json', json.dumps({'pull_request': {'title': title, 'body': body}}))
    return world.run(root, 'commit_messages', '--event', str(root / 'event.json'))


def lines_named(said):
    start = 'the description line '
    return sorted(int(line[len(start):].split()[0]) for line in said.lines() if line.startswith(start))


def wrong_pulls(draw, world, root, rules, title):
    heads, starts, own = rules['headings'], rules['attribution'], draw.word()
    good = ''.join(HEADED % head for head in heads)
    calm = unmarked(draw, starts)
    lines = draw.order([(*one, True) for one in marked(draw, starts, rules['attribution_anywhere'])]
                       + [(*one, False) for one in calm])
    said = judged_pull(world, root, title, (good + '\n'.join(one for _, one, _ in lines)).replace(
        '\n', draw.pick(('\r\n', '\r'))))
    named, first = lines_named(said), good.count('\n') + 1
    wrong = ['%s: line %d gives %d faults: %s' % (why, at, named.count(at), ascii(text))
             for at, (why, text, faulty) in enumerate(lines, first) if named.count(at) != faulty]
    said = judged_pull(world, root, title, HEADED % own + good.replace('## ' + heads[1], '## %s\n\n## %s' % (
        own, heads[1])) + '\n'.join(one for _, one in calm))
    wrong += ['%s: %s' % (GOOD_PULL, said.text)] if said.status else []
    rows = ((TITLE, 'the title: ', own, good), (HEADING, 'no heading ## ' + heads[-1], title,
                                                          good.replace('## ' + heads[-1], '# ' + heads[-1])),
            (ORDER, 'not in the order', title, ''.join(HEADED % one for one in heads[::-1])),
            (ORDER, 'not in the order', title, good + HEADED % draw.pick(heads[:-1])))
    for why, words, given, body in rows:
        said = judged_pull(world, root, given, body)
        wrong += [] if said.status and words in said.text else ['%s: %s' % (why, said.text)]
    return wrong

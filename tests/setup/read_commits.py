# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""read_commits: the check of the messages reads the commits of the branch and no
other one. The title and the text of a pull request have rules of the same kind.

A person and the workflow start this check, and no hook does. refused_commits
has the rule about the hooks.

wrong_words  1 commit for each fault of WRONG, on 1 branch. 1 run of the check
             reads them all, and must name each one 1 time. A message with 2
             faults would hide that the check lost 1 of them.
wrong_spans  Each commit of the repository has a wrong message. So the commits
             that the check names are those that it reads. A project with no
             releases has no branch `work`, whatever name is there.
wrong_reads  At its end, git looks for a fault in each object of this
             repository. So this rule also proves drawn_repository.
holds        A run with a planted fault needs only the part with its claim, and
             of SPANS only the row with it.
"""
from projects.claims import claim
from projects.drawn_repository import committed, pointed, repository, tagged
from projects.put_files import put_text
from projects.small_projects import PACKAGE, draw_project, files_of, write
from setup.drawn_messages import message_of, table_rules
from setup.git_repository import GIT, need_git
from setup.pull_requests import HEADING, LONGER, MARKED, ORDER, PULLS, SPELLED, TAGGED, TITLE, WITHIN, wrong_pulls

MESSAGES = 'checks/project/commit_messages.py'
TAKES = 'a message with the fault "%s" is refused'
READS = 'the check reads only the commits of the branch, with %s'
WHOLE = 'the check reads the whole message of a commit'
OUTER = 'the check reads no commit of a repository around the project'
UNKNOWN, EMPTY = 'a range that git does not know is red', 'a repository with no commit passes'
WRONG = ('no type', 'no scope', 'wide scope', 'other type', 'no verb', 'second line', 'no ascii', 'empty')
SPANS = ('only this clone has the branch', 'a branch from the releases', 'no commit of its own',
         'the server has the branch', 'a stated range', 'no other branch', 'a project with no releases')
CLAIMS = (*(READS % one for one in SPANS), OUTER, WHOLE, UNKNOWN, EMPTY, GIT, *(TAKES % one for one in WRONG), *PULLS)
FAULTS = {
    'a message can have any type': (
        MESSAGES, "elif line.group(1) not in rules['types']:", 'elif False:', TAKES % 'other type'),
    'a message can have any form': (
        MESSAGES, "        found.append('the line is not type(scope): description')", '        pass',
        TAKES % 'no type'),
    'a message can have a text below its line': (
        MESSAGES, "if '\\n' in message else []", 'if False else []', TAKES % 'second line'),
    'a message can have each character': (MESSAGES, 'if ord(char) > 127', 'if False', TAKES % 'no ascii'),
    'the description can start with any word': (
        MESSAGES, "if line and first not in rules['verbs']:", 'if False:', TAKES % 'no verb'),
    'a range that git does not know has no commit': (
        MESSAGES, "answer(args.root, 'log', '-z', '--format=%h%n%B', *span)",
        "(answer(args.root, 'log', '-z', '--format=%h%n%B', *span, fine=range(256)) or b'')", UNKNOWN),
    'a repository with no commit is a fault': (
        MESSAGES, 'repository(args.root) and commit_named(', 'repository(args.root) or commit_named(', EMPTY),
    'the commits of others are read': (
        MESSAGES, "return ['HEAD', '--not'] + refs if", "return ['HEAD'] if", READS % 'the server has the branch'),
    'only the last commit is read': (
        MESSAGES, "return ['HEAD', '--not'] + refs if", "return ['-1', 'HEAD'] if",
        READS % 'only this clone has the branch'),
    'the commits of the releases are read': (
        MESSAGES, "for branch in (branches['work'], branches['release']):", "for branch in (branches['work'],):",
        READS % 'a branch from the releases'),
    'a project with no releases has 2 branches': (
        MESSAGES, 'own_span(args.root, branches_of(settings))', "own_span(args.root, settings['branches'])",
        READS % 'a project with no releases'),
    'the branch of this clone comes before that of the server': (
        MESSAGES, "for name in ('origin/' + branch, branch):", "for name in (branch, 'origin/' + branch):",
        READS % 'the server has the branch'),
    'with no other branch, all commits are read': (
        MESSAGES, "    if not refs:\n        return ['-1', 'HEAD']", "    if not refs:\n        return ['HEAD']",
        READS % 'no other branch'),
    'a branch with no commit of its own reads nothing': (
        MESSAGES, "*refs) else ['-1', 'HEAD']", '*refs) or True else []', READS % 'no commit of its own'),
    'a stated range does not count': (
        MESSAGES, '[args.commits] if args.commits is not None else own_span(', 'own_span(', READS % 'a stated range'),
    'a repository around the project counts': (
        MESSAGES, 'repository(args.root) and commit_named(', 'True and commit_named(', OUTER),
    'the text below the line of a commit is not read': (
        MESSAGES, '--format=%h%n%B', '--format=%h%n%s', WHOLE),
    'a title can have any text': (
        MESSAGES, 'for fault in faults(title.strip(), rules)]', 'for fault in ()]', TITLE),
    'a pull request needs no heading': (
        MESSAGES, 'for head in wanted if head not in heads]', 'for head in ()]', HEADING),
    'the headings can have any order': (
        MESSAGES, '    if not found and [head', '    if False and [head', ORDER),
    'a line of attribution is no fault': (
        MESSAGES, 'for mark in attributed(text, starts, anywhere)[:1]]', 'for mark in ()]', MARKED),
    'a mark counts in the middle of a line': (
        MESSAGES, 'if mark_pattern(mark).match(start)]', 'if mark_pattern(mark).search(start)]', WITHIN),
    'a mark can be a part of a word': (MESSAGES, "r'(?![A-Za-z0-9])' if", "'' if", LONGER),
    'a mark has only 1 form': (MESSAGES, "+ end, re.I)", '+ end)', SPELLED),
    'a tag hides a mark': (
        MESSAGES, r"""|<(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>""", '', TAGGED)}


def drawn_line(draw, root, count, *parents):
    made = []
    for _ in range(count):
        made.append(committed(root, draw.word(), *(made[-1:] or parents)))
    return made


def named(said, commits):
    found = {line.partition(': ')[0] for line in said.lines()}
    return {one for one in commits if any(len(name) > 6 and one.startswith(name) for name in found)}


def wrong_words(draw, world, root, rules):
    rows, last = {}, committed(root, message_of(draw, rules, ''))
    for wrong in draw.order(WRONG):
        last = committed(root, message_of(draw, rules, wrong), last)
        rows[last] = wrong
    pointed(root, 'words', {'heads/words': last})
    said = world.run(root, 'commit_messages', '--commits', 'words')
    told = [name for line in said.lines() for name in rows if name.startswith(line.partition(': ')[0] or '?')]
    for name, wrong in rows.items():
        if told.count(name) != 1:
            yield '%s: %d times: %s' % (TAKES % wrong, told.count(name), said.text)


def wrong_spans(draw, world, root, table):
    work, release = ('heads/' + one for one in table.values())
    old = drawn_line(draw, root, 2)
    others, repair = drawn_line(draw, root, 2, old[1]), drawn_line(draw, root, 2, old[1])
    mine, here = drawn_line(draw, root, 3, others[1]), {work: others[1], release: old[1]}
    there = {**here, 'remotes/origin/' + table['work']: mine[0]}
    rows = (('only this clone has the branch', mine, here, mine, ()),
            ('a branch from the releases', repair, {**here, work: old[0]}, repair, ()),
            ('no commit of its own', others, here, others[1:], ()),
            ('the server has the branch', mine, there, mine[1:], ()),
            ('a stated range', mine, there, mine[:1], ('--commits', '%s..%s' % (others[1], mine[0]))),
            ('no other branch', mine, {}, mine[2:], ()),
            ('a project with no releases', mine, here, [*others, *mine], ()))
    package = (root / PACKAGE).read_text(encoding='utf-8')
    for what, line, names, wanted, more in rows:
        if world.aimed not in ('', READS % what):
            continue
        branch = table['work'] if line is others else 'mine'
        pointed(root, branch, {**names, 'heads/' + branch: line[-1]})
        put_text(root / PACKAGE, '' if what == SPANS[-1] else package)
        said = world.run(root, 'commit_messages', *more)
        found = named(said, [*old, *others, *mine, *repair])
        if found != set(wanted) or not said.status:
            yield '%s: %d and not %d: %s' % (READS % what, len(found), len(wanted), said.text)


def wrong_reads(draw, world, root, rules):
    texts = files_of(draw_project(draw, languages=('python',)))
    one, inner = committed(root, message_of(draw, rules, 'second line'), texts=texts), root / 'inner'
    pointed(root, 'mine', {'heads/mine': one, 'tags/v1.2.3': tagged(root, 'v1.2.3', one, 'v1.2.3\n\nThe notes.')})
    said = world.run(root, 'commit_messages')
    if 'more than 1 line' not in said.text:
        yield '%s: %s' % (WHOLE, said.text)
    said = world.run(root, 'commit_messages', '--commits', 'gone..HEAD')
    if not said.status or 'gone..HEAD' not in said.text:
        yield '%s: %s' % (UNKNOWN, said.text)
    write(inner, texts)
    said = world.run(inner, 'commit_messages')
    if said.status or named(said, [one]):
        yield '%s: %s' % (OUTER, said.text)
    need_git(root, 'fsck', '--strict', '--full')


def holds(draw, world):
    rules, wrong = table_rules(world), []
    title, root = message_of(draw, rules, ''), world.place / 'project'
    write(root, files_of(draw_project(draw, languages=('python',))))
    repository(root)
    if world.aimed in ('', EMPTY):
        said = world.run(root, 'commit_messages')
        wrong += ['%s: %s' % (EMPTY, said.text)] if said.status else []
    for claims, part in (
            ([TAKES % one for one in WRONG], lambda: wrong_words(draw.inner('words'), world, root, rules)),
            ([READS % one for one in SPANS],
             lambda: wrong_spans(draw.inner('spans'), world, root, table_rules(world, 'branches'))),
            ((OUTER, WHOLE, UNKNOWN), lambda: wrong_reads(draw.inner('reads'), world, root, rules)),
            (PULLS, lambda: wrong_pulls(draw.inner('pulls'), world, root, rules, title))):
        if not world.aimed or world.aimed in claims:
            wrong += part()
    claim(not wrong, *wrong)
    return repr([rules['types'], title])

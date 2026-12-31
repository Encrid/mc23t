# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""block_answers: the questions about a new block of memory come to an end, and
the answer has each end that they reach.

What becomes of a block depends on other questions, and those can come back to
the first one. No code of C that we know has the hard forms. So this rule draws
the questions themselves, and gives them to the part of the tools that answers.

Question  after has the questions that it asks. ends has what it says itself. A
          question with bare says an end only if the others say nothing, as a
          variable that nobody frees. So 2 of them can change each other. One
          with more asks 1 more question only if the others say nothing, as a
          call that gives its block to a different one. If the others are open
          at that time, it must ask later.
SCRIPT    Answers each graph. It stops a graph after MOST turns for each
          question, since the tools have no limit of their own.
"""
import dataclasses
import json
import subprocess
import sys

from projects.claims import claim

ENDED, REACHED = 'the answers about a block end by themselves', 'an answer has each end that its questions reach'
ONLY, SAID = 'an answer has no end that its questions do not reach', 'each question about a block gets an answer'
WHOLE = 'an answer has the whole answer of each question that it asks'
LAST = 'a question with no circle behind it says its bare end only if the others say nothing'
CLAIMS = ENDED, REACHED, ONLY, SAID, WHOLE, LAST
PLACE = 'syntax/c/block_owners.py'
FAULTS = {
    'a decided answer gets no more ends': (
        PLACE, 'ASKED[kind](self, *asked) - self.no_end()',
        'ASKED[kind](self, *asked) - self.no_end() if OPEN in before else before', WHOLE),
    'an answer is open again': (PLACE, 'if OPEN in found & before', 'if OPEN in found', ONLY),
    'a question that waits for itself stays open': (
        PLACE, 'ASKED[kind](self, *asked) - self.no_end()', 'ASKED[kind](self, *asked)', ENDED),
    'a changed answer goes to no other question': (
        PLACE, 'self.left += self.waits[self.row]', 'self.left += []', REACHED),
    'an answer that waits is a whole one': (
        PLACE, 'answer = found | before if OPEN in found & before else (found | before) - {OPEN}',
        'answer = (found | before) - {OPEN}', LAST)}
GRAPHS, WIDEST, MOST = 150, 30, 400
SCRIPT = '''
import json, sys, types
sys.path.insert(0, sys.argv[1])
from syntax.c import block_owners
from syntax.c.block_owners import OPEN, End, Owners
class Endless(Exception):
    pass
class Question:
    def __init__(self, at, row):
        self.at, self.said, (self.after, self.ends, self.bare, self.more) = at, str(at), row
def answer(owners, one):
    counted[0] += 1
    if counted[0] > int(sys.argv[2]) * len(questions):
        raise Endless
    found = {End('late', None, end) for end in one.ends}.union(*[owners.ask('one', questions[at]) for at in one.after])
    found -= {OPEN} if one.bare and owners.row == owners.closing else set()
    if not found and one.more:
        return owners.ask('one', questions[one.more[0]])
    return found or ({End('lost', None, one.at)} if one.bare else set())
block_owners.ASKED = {'one': answer}
memory, answers = types.SimpleNamespace(locals={}, reaching=lambda names: set()), []
for rows in json.load(open('graphs.json')):
    questions, counted = [Question(at, row) for at, row in enumerate(rows)], [0]
    owners = Owners(memory)
    try:
        answers.append([sorted([str(end.kind), end.at] for end in owners.answered('one', one)) for one in questions])
    except Endless:
        answers.append(None)
print(json.dumps(answers))
'''


@dataclasses.dataclass(frozen=True)
class Question:
    after: tuple
    ends: tuple
    bare: bool
    more: tuple


def graph(draw):
    count, most = 2 + draw.below(WIDEST), 1 + draw.below(5)
    found = []
    for at in range(count):
        bare = draw.happens()
        found.append(Question(
            tuple(draw.below(count) for _ in range(draw.below(most + 1))), (at,) if draw.happens() else (), bare,
            (draw.below(count),) if not bare and draw.happens() else ()))
    return found


def reached(questions, first, more):
    found = [first]
    for at in found:
        asked = questions[at].after + questions[at].more * more
        found += [one for one in dict.fromkeys(asked) if one not in found]
    return found


def in_circle(questions, at):
    return any(at in reached(questions, one, True) for one in questions[at].after + questions[at].more)


def faults_of(number, questions, answers):
    if answers is None:
        yield '%s: the graph %d has %d questions: %s' % (ENDED, number, len(questions), questions)
        return
    for first, found in enumerate(answers):
        met, one = reached(questions, first, True), questions[first]
        sure = {('late', end) for at in reached(questions, first, False) for end in questions[at].ends}
        free = {('late', end) for at in met for end in questions[at].ends} | {
            ('lost', at) for at in met if questions[at].bare}
        ends = {tuple(end) for end in found}
        where = '%d of the graph %d: %s: %s' % (first, number, sorted(ends), questions)
        if sure - ends:
            yield '%s: %s: %s' % (REACHED, sorted(sure - ends), where)
        if ends - sure - free:
            yield '%s: %s: %s' % (ONLY, sorted(ends - sure - free), where)
        if one.bare and not ends:
            yield '%s: %s' % (SAID, where)
        if ('lost', first) in ends and len(ends) > 1 and not any(in_circle(questions, at) for at in met):
            yield '%s: %s' % (LAST, where)
        asked = [*one.after, *one.more] if not one.ends and not any(answers[at] for at in one.after) else one.after
        lost = {tuple(end) for at in asked for end in answers[at]} - ends
        if lost:
            yield '%s: %s: %s' % (WHOLE, sorted(lost), where)


def holds(draw, world):
    place, graphs = world.place / 'questions', [graph(draw.inner('graph %d' % number)) for number in range(GRAPHS)]
    place.mkdir(parents=True)
    with open(place / 'graphs.json', 'w', encoding='utf-8') as out:
        json.dump([[[one.after, one.ends, one.bare, one.more] for one in questions] for questions in graphs], out)
    done = subprocess.run([sys.executable, '-c', SCRIPT, str(world.tools.home / 'src' / 'code'), str(MOST)], cwd=place,
                          capture_output=True, encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL)
    claim(done.returncode == 0, '%s: %d: %s' % (SAID, done.returncode, done.stderr[-900:]))
    answers = json.loads(done.stdout.splitlines()[-1])
    pairs = enumerate(zip(graphs, answers, strict=True))
    wrong = [fault for number, pair in pairs for fault in faults_of(number, *pair)]
    claim(not wrong, *wrong[:9])
    return repr(graphs)

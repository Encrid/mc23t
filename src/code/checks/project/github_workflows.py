# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""github_workflows checks the workflows of my_toolchain, which each project
calls. given_files checks that a project calls them.

target_faults The own tests run on each target that a project can name. A row
              of the matrix repeats what the settings of the tools state, so
              each value must be the same. The keys can stand in each order.
hashed_faults A key with a path of no file never changes, so CI keeps an old
              cache.
moving_faults
              GitHub moves a label that ends with -latest to a new system, and
              then a run can fail with no change of the project.

share_faults  The runs of 1 target divide its cases, and each target has a
              number of shares of its own. Its rows can lack a share, or a run
              of the tests can name a different one. Then some cases never run,
              and all jobs are still green. Only the rows make jobs, since
              another key of the matrix can take a row away.
start_faults  Another event has no base, so a run of it skips each test and is
              still green. Its result then counts for the pull request too.
step_faults   A step that its `if` skips is good for GitHub, and so is one with
              a command that hides an error. The check runs in the last share
              alone. The good form of the tests and the planted faults run
              in each one. A push to main has no base, so it only fills the
              caches. A pull request reads those of its base, and never those
              of another pull request.
last_faults   A ruleset asks for the last job alone, so the matrix can change
              with no change of the ruleset. That job waits for each other
              one, and only `success` is good. GitHub takes a skipped job as
              good.
hidden_faults A job or a step with continue-on-error is always a success.

unread_faults Also for the files of a project. GitHub starts no job of a file
              that it cannot read, and a check that waits for the job sees
              nothing. This finds 3 causes alone: a value with a colon and no
              quotes, a tab in front of a key, an expression with no end.
lines_outside The lines that are no text of a block. A tab and a colon are good
              in such a text.

refused_faults
              A key of the file, of a job or of a step with a wrong name. Or
              a job in `needs` that is not there.
skipping_faults
              An edit of a pull request starts a workflow again. For GitHub, a
              job that an `if` then skips is the last answer.

ending_faults GitHub reads .yaml too. The checks here read .yml alone, so the
              tools have no other ending.
version_faults
              project.py states the version of Python that the tools promise,
              and CI proves that one.

triggers_of   The events that start a workflow. YAML has more than 1 form for
              them. None: the form is a different one, and this is a fault.
PULLED        A required check can come from each of these events.
"""
import collections
import itertools
import re

from checks.project.given_files import CALLERS, FOLDER
from core.arguments import arguments
from core.file_classes import classes
from core.files import files
from core.folders import holds_tools
from core.report import report
from core.settings import tools_table

WORKFLOW = re.compile(r'\.github/workflows/[^/]+\.yml')
READ = re.compile(r'\.github/(?:[^/]+/)*[^/]+\.ya?ml')
TOOLCHAIN = '.github/workflows/toolchain.yml'
LAST = {TOOLCHAIN: 'toolchain', '.github/workflows/ci.yml': 'check'}
RESULT, TESTS = re.compile(r'\$\{\{ needs\.([\w-]+)\.result \}\}'), 'python project.py test --toolchain'
SHARE = '--share ${{ matrix.share }}/${{ matrix.of }}'
STEPS = {'python project.py check --commits "$BASE..$HEAD"': 'github.base_ref && matrix.share == matrix.of',
         '%s %s' % (TESTS, SHARE): 'github.base_ref', '%s --break --masks all %s' % (TESTS, SHARE): 'github.base_ref'}
EVENTS = [['pull_request', ''], ['push', ''], ['push', 'branches', '[main]']]
STEP = re.compile(r'(?m)^ +- (?=\w+: )|^  (?=[\w-]+:)')
ROW = re.compile(r'^( *)- target: (\S+)[ \t]*\n((?:\1 .*\n|[ \t]*\n)*)', re.M)
VALUE = re.compile(r'^ +(\w+): *(.*?) *$', re.M)
STATED = {'runner': 'runner', 'architecture': 'architecture', 'llvm': 'digest of LLVM'}
KEY = re.compile(r'^(?P<before> *(?:- +)*)(?P<quote>["\']?)(?P<key>[\w.-]+)(?P=quote) *:(?: +(?P<value>.*))?$')
KEYS = {
    'file': 'name run-name on permissions env defaults concurrency jobs'.split(),
    'job': ('name permissions needs if runs-on snapshot environment concurrency outputs env defaults steps '
            'timeout-minutes strategy continue-on-error container services uses with secrets').split(),
    'step': 'id if name uses run working-directory shell with env continue-on-error timeout-minutes'.split()}
BEGINS, OPEN = re.compile(r'- |#|["\']?[\w.-]+["\']? *:(?: |$)'), re.compile(r'(?s)\$\{\{(?:(?!\}\}).)*?(?=\$\{\{|\Z)')
PROMISED = re.compile(r'(?m)^PYTHON = (\d+), (\d+)$')
BLOCK, QUOTED = re.compile(r'[|>][-+0-9]*'), ('"', "'", '[', '{', '|', '>', '&', '*', '!')
MOVING = re.compile(r'\b\w+-latest\b')
PULLED = {'pull_request', 'pull_request_target'}
STARTS, EVENT = re.compile(r'''(["']?)on\1 *:(?: +(.*))?'''), r'''(?:"\w+"|'\w+'|\w+)'''
LISTED = re.compile(r'%s|\[ *%s(?: *, *%s)* *\]' % (EVENT, EVENT, EVENT))
ITEM, NAMED = re.compile(r'- +%s' % EVENT), re.compile(r'(%s) *:(?: .*)?' % EVENT)
HASHED = re.compile(r'hashFiles\(([^)]*)\)')


def target_faults(path, text):
    every, rows = tools_table()['targets'], rows_of(text)
    stated = {target for target, _ in rows}
    return ['%s: the matrix does not test %s' % (path, target) for target in every if target not in stated] + [
        '%s: %s is not a target of the tools' % (path, target) for target in sorted(stated - set(every))] + [
        '%s: %s has the %s %s, and the tools state %s' % (path, target, STATED[key], values.get(key, ''), wanted)
        for target, values in rows if target in every
        for key, wanted in machine_of(target).items() if values.get(key, '') != wanted]


def rows_of(text):
    return [(row[1], dict(VALUE.findall(row[2]))) for row in ROW.findall(text)]


def share_faults(path, text):
    shares = collections.defaultdict(list)
    for target, values in rows_of(text):
        shares[target].append('%s/%s' % (values.get('share', ''), values.get('of', '')))
    wanted = {target: ['%d/%d' % (at + 1, len(mine)) for at in range(len(mine))] for target, mine in shares.items()}
    values = list(yaml_values(text))
    return ['%s: %s has the shares "%s", and not each one of 1/n to n/n 1 time' % (path, target, ' '.join(mine))
            for target, mine in shares.items() if sorted(mine) != sorted(wanted[target])] + [
        '%s:%d: only the rows of include make jobs, so the matrix needs no key %s' % (path, number, keys[4])
        for number, keys, _ in values if keys[2:4] == ['strategy', 'matrix'] and keys[4:] and keys[4] != 'include'] + [
        '%s:%d: these tests do not take the share of their job: %s' % (path, number, SHARE)
        for number, _, value in values if value.startswith(TESTS) and not value.endswith(' ' + SHARE)]


def start_faults(path, text):
    found = sorted([*keys[1:], value] for _, keys, value in yaml_values(text) if keys[0] == 'on' and keys[1:])
    return ['%s: only a pull request and a push to main can start the tests, and not "%s"' % (
        path, ', '.join(' '.join(one).strip() for one in found))] * (found != EVENTS)


def step_faults(path, text):
    steps = [{keys[-1]: value for _, keys, value in yaml_values(one)} for one in STEP.split(text)[1:]]
    seen = {start: [step.get('if', '') for step in steps if step.get('run', '') == start] for start in STEPS}
    return ['%s: the runs of "%s" have the `if` %s, and 1 run with "%s" is right' % (path, start, seen[start], wanted)
            for start, wanted in STEPS.items() if seen[start] != [wanted]]


def last_faults(path, text, last):
    rows = [(keys[1:], value) for _, keys, value in yaml_values(text) if keys[0] == 'jobs' and keys[2:]]
    needs = {keys[0]: re.findall(r'[\w-]+', value) for keys, value in rows if keys[1:] == ['needs']}
    mine, seen = [(keys[1:], value) for keys, value in rows if keys[0] == last], {last}
    for _ in needs:
        seen |= {name for one in seen for name in needs.get(one, [])}
    asked = {RESULT.fullmatch(value)[1]: keys[-1] for keys, value in mine
             if keys[:2] == ['steps', 'env'] and RESULT.fullmatch(value)}
    tested = {name for name, word in asked.items() if (['steps', 'run'], 'test "$%s" = success' % word) in mine}
    said = ['the job %s does not wait for %s' % (last, name) for name in {keys[0]: 1 for keys, _ in rows}
            if name not in seen]
    said += ['the job %s does not end with an error if %s has no success' % (last, name)
             for name in needs.get(last, ['another job']) if name not in tested]
    said += ['the job %s needs `if: always()`, and no other `if`' % last] * (
        [(keys, value) for keys, value in mine if keys[-1] == 'if'] != [(['if'], 'always()')])
    return ['%s: %s' % (path, one) for one in said]


def hidden_faults(path, text):
    return ['%s:%d: with continue-on-error, this always counts as a success' % (path, number)
            for number, keys, _ in yaml_values(text) if keys[-1] == 'continue-on-error']


def machine_of(target):
    row = tools_table()['targets'][target]
    pack = tools_table()['pins']['llvm']['archives'][target]
    return {'runner': row['runner'], 'architecture': row['architecture'],
            'llvm': pack['digest'] if row.get('sanitize') else ''}


def hashed_faults(root, path, text):
    names = dict.fromkeys(name for given in HASHED.findall(text) for name in re.findall(r"'([^']*)'", given))
    return ['%s: hashFiles names %s, which is no file, so the key never changes' % (path, name) for name in names
            if not files(root, [name])]


def moving_faults(path, text):
    return ['%s: the runner %s changes on its own: name its version' % (path, label)
            for label in dict.fromkeys(MOVING.findall(text))]


def lines_outside(text):
    block = None
    for number, line in enumerate(text.splitlines(), 1):
        if block is not None and (not line.strip() or line.startswith(' ' * (block + 1))):
            continue
        stated = KEY.match(line)
        value = (stated['value'] or '').split(' #')[0].rstrip() if stated else ''
        block = len(stated['before']) if BLOCK.fullmatch(value) else None
        yield number, line, stated, value


def yaml_values(text):
    above = []
    for number, _, stated, value in lines_outside(text):
        if stated:
            depth = len(stated['before'])
            above = [one for one in above if one[0] < depth] + [(depth, stated['key'])]
            yield number, [key for _, key in above], value


def tabs_of(text):
    depth = 0
    for number, line, stated, _ in lines_outside(text):
        spaces, lead = len(line) - len(line.lstrip(' ')), line[:len(line) - len(line.lstrip())]
        if '\t' in lead and not line.lstrip().startswith('#') and line.strip() and (
                spaces <= depth or BEGINS.match(line.lstrip())):
            yield number
        depth = len(stated['before']) if stated else depth


def open_expressions(text):
    begins = {1, *(number for number, line, _, _ in lines_outside(text) if BEGINS.match(line.lstrip()))}
    lines = text.splitlines()
    for first, after in itertools.pairwise((*sorted(begins), len(lines) + 1)):
        part = '\n'.join(lines[first - 1:after - 1])
        if not part.lstrip().startswith('#'):
            yield from (first + part[:found.start()].count('\n') for found in OPEN.finditer(part))


def unread_faults(path, text):
    said = [(number, 'the value has a colon, so it needs quotes') for number, _, value in yaml_values(text)
            if not value.startswith(QUOTED) and (': ' in value or value.endswith(':'))]
    said += [(number, 'a tab stands before the text') for number in tabs_of(text)]
    said += [(number, 'an expression has no end') for number in open_expressions(text)]
    return ['%s:%d: GitHub cannot read this file: %s' % (path, *one) for one in said]


def ending_faults(path):
    return ['%s: the tools have 1 ending for such a file, .yml' % path] * path.endswith('.yaml')


def version_faults(path, text, promised):
    return ['%s:%d: this runs with Python %s, and project.py promises %s' % (path, number, value, promised)
            for number, keys, value in yaml_values(text)
            if keys[-1] == 'python-version' and value.strip('"\'') != promised]


def known_keys(keys):
    if len(keys) == 1:
        return KEYS['file']
    if keys[0] != 'jobs' or len(keys) not in (3, 4) or len(keys) == 4 and keys[2] != 'steps':
        return keys
    return KEYS['job' if len(keys) == 3 else 'step']


def refused_faults(path, text):
    rows = list(yaml_values(text))
    jobs = {keys[1] for _, keys, _ in rows if keys[0] == 'jobs' and len(keys) == 2}
    said = [(number, 'no job has the name %s' % name) for number, keys, value in rows
            if keys[0] == 'jobs' and keys[2:] == ['needs'] for name in re.findall(r'[\w-]+', value) if name not in jobs]
    said += [(number, 'it knows no key %s here' % keys[-1]) for number, keys, _ in rows
             if keys[-1] not in known_keys(keys)]
    return ['%s:%d: GitHub refuses this file: %s' % (path, *one) for one in said]


def triggers_of(text):
    lines = [re.sub(r'(?:^|\s)#.*', '', line).rstrip() for line in text.splitlines()]
    begins = [at for at, line in enumerate(lines) if STARTS.fullmatch(line)]
    if len(begins) != 1:
        return None
    value, rest = STARTS.fullmatch(lines[begins[0]])[2], [line for line in lines[begins[0] + 1:] if line]
    body = list(itertools.takewhile(lambda line: line[0] in ' -', rest))
    if value:
        return set(re.findall(r'\w+', value)) if LISTED.fullmatch(value) and not body else None
    return events_of(body)


def events_of(body):
    depths = [len(line) - len(line.lstrip()) for line in body]
    rows = [line.strip() for line, depth in zip(body, depths) if depth == depths[0]]
    if not body or min(depths) < depths[0]:
        return None
    if len(rows) == len(body) and all(ITEM.fullmatch(row) for row in rows):
        return {row.strip('- "\'') for row in rows}
    return {NAMED.fullmatch(row)[1].strip('"\'') for row in rows} if all(map(NAMED.fullmatch, rows)) else None


def skipping_faults(path, text):
    caller = CALLERS.get(path.removeprefix(FOLDER).removesuffix('.yml'))
    events = [triggers_of(one) for one in (text, *(['on:\n' + caller[0]] if caller else []))]
    if None in events:
        return ['%s: this check cannot read which events start it: write each event as a key below on' % path]
    if not PULLED & set().union(*events):
        return []
    rows = [(number, keys, value) for number, keys, value in yaml_values(text) if keys[0] == 'jobs']
    read = {keys[1] for _, keys, _ in rows if keys[2:]}
    return ['%s:%d: this check cannot read this job: write each key of it in a line' % (path, number)
            for number, keys, value in rows if not keys[2:] and (value or keys[1:] and keys[1] not in read)] + [
        '%s:%d: this `if` can skip the job, and GitHub then takes the skipped check as its answer' % (path, number)
        for number, keys, value in rows if keys[2:] == ['if'] and value != 'always()']


def main():
    root = arguments().root
    texts = {path: (root / path).read_text(encoding='utf-8') for path in sorted(classes(root)) if READ.fullmatch(path)}
    unread = [fault for path, text in texts.items()
              for fault in unread_faults(path, text) + (refused_faults(path, text) if WORKFLOW.fullmatch(path) else [])]
    if not holds_tools(root):
        return report(unread, len(texts), 'files of GitHub', absent='the project has no file of GitHub')
    unread += [fault for path in texts for fault in ending_faults(path)]
    texts = {path: text for path, text in texts.items() if WORKFLOW.fullmatch(path)}
    own = texts.get(TOOLCHAIN, '')
    found = unread + target_faults(TOOLCHAIN, own) + share_faults(TOOLCHAIN, own)
    found += start_faults(TOOLCHAIN, own) + step_faults(TOOLCHAIN, own)
    for path, last in LAST.items():
        found += last_faults(path, texts.get(path, ''), last)
    stated = PROMISED.search((root / 'project.py').read_text(encoding='utf-8'))
    promised = '.'.join(stated.groups()) if stated else 'no version: it needs the line PYTHON = <number>, <number>'
    for path, text in texts.items():
        found += version_faults(path, text, promised) + hashed_faults(root, path, text) + moving_faults(path, text)
        found += skipping_faults(path, text) + hidden_faults(path, text)
    for target, row in tools_table()['targets'].items():
        found += moving_faults('src/code/toolchain.toml: %s' % target, row['runner'])
    return report(found, len(texts), 'workflows')

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_workflow: a workflow that somebody changed by hand is found.

given_faults  A project gets its workflows from the tools. The rule changes 1
              place of each of them: a lost line, 1 other character, a line more.
              Then `check` must name the file, and `pin` must give the bytes
              back. A lost file and a file more are faults too.
stopped_pin   A stop comes at the write of 1 drawn file, as at a loss of power.
              That file is then the old one or the new one. Its part stays, and
              a pin more than a day later removes it.
own_faults    The workflows of the tools themselves have no such copy. So the
              rule changes them in each way that made a job start late, run on
              another machine, or not run. The check must name the line.
event_faults  YAML has many forms for the events of a workflow. The rule writes 1
              workflow for each form with each event of PULLED, and for each
              form with a different event. Each has a job that an `if` can skip.
              The check must name those of PULLED alone. With no `if`, it names
              none. It must refuse each form of UNREAD.
RIGHT         Texts that GitHub reads, and that look wrong in 1 line alone.
other_faults  A file with the ending .yaml, and a project.py that promises no
              version of Python.
KINDS         The text to find, the text in its place, and the words of the
              check. The rule draws the place among all that have the text.
"""
import os
import re
import time

from projects.claims import claim
from projects.drawn_repository import repository
from projects.put_files import put_text
from projects.small_projects import HERE, draw_project, files_of, write

GIVEN, OWN = 'checks/project/given_files.py', 'checks/project/github_workflows.py'
FOUND = 'the check finds %s'
CHANGE, LOST, MORE = (FOUND % one for one in ('a changed file', 'a lost file', 'a file that the tools do not give'))
BACK, KEEPS = 'pin gives the bytes back', 'a commit that no repository gives leaves the settings'
ENTIRE, RIGHTS = 'a pin that stops leaves each file whole', 'pin keeps the rights of a file'
OLDER = 'the part of a pin that stopped goes away after a day'
ALONE = 'pin removes no part with a name of a person'
KINDS = (
    ('another version of Python', r"(?m)^( +python-version: ')[\d.]+'$", r"\g<1>3.12'", 'and project.py promises 3.'),
    ('a tab before the text', r'(?m)^( +)(runs-on: )', '\t\\1\\2', 'a tab stands before the text'),
    ('an expression with no end', r'(\$\{\{ matrix\.runner) \}\}', r'\1', 'an expression has no end'),
    ('a value with a colon', r'(?m)^( +- name: )(\w[^:\n]*)$', r'\1Step: \2', 'so it needs quotes'),
    ('a key with a wrong name', r'(?m)^( +)timeout-minutes:', r'\1timeout_minutes:', 'it knows no key timeout_minutes'),
    ('a job that is not there', r'(?m)^( +needs: )\w+$', r'\1gone', 'no job has the name gone'),
    ('a machine that changes on its own', r'(runs-on: ubuntu)-[\d.]+', r'\1-latest', 'changes on its own'),
    ('a lost target', r'(?m)^ +- target: (\S+)\n(?: {12}\w.*\n)+(?: +- target: \1\n(?: {12}\w.*\n)+)*', '',
     'the matrix does not test'),
    ('a target of nobody', r'(?m)^( +- target: )\S+$', r'\1other-target', 'is not a target of the tools'),
    ('another runner', r'(?m)^( +runner: windows-)\d+', r'\g<1>2019', 'and the tools state'),
    ('another runner after its processor', r'(?m)^( +)(runner: windows-)\d+\n +(architecture: \S+)$',
     r'\1\3\n\1\g<2>2019', 'has the runner windows-2019'),
    ('another runner after a key more', r'(?m)^( +)(runner: windows-)\d+$', r'\1shell: bash\n\1\g<2>2019',
     'has the runner windows-2019'),
    ('another processor', r'(?m)^( +architecture: )(?:x64|arm64)$', r'\1x86', 'and the tools state'),
    ('another LLVM', r'(?m)^( +llvm: \w{60})\w+', r'\g<1>0000', 'has the digest of LLVM'),
    ('a machine with no LLVM', r'(?m)^ +llvm: \w+\n', '', 'has the digest of LLVM'),
    ('a key of a cache with no file', r"(hashFiles\(')", r'\1gone/', 'which is no file'),
    ('a job of a pull request that an edit skips', r'(?m)^(name: ci\n[\s\S]*?\n)( +runs-on: )',
     r"\1    if: github.event.action != 'edited'\n\2", 'can skip the job'),
    ('a lost share', r'(?m)^ +- target: \S+\n(?: {12}\w.*\n)+', '', 'and not each one of 1/n to n/n'),
    ('a share that comes 2 times', r'(?m)^( +share: )[2-9]$', r'\g<1>1', 'and not each one of 1/n to n/n'),
    ('a share of another number', r'(?m)^( +of: )\d+$', r'\g<1>9', 'and not each one of 1/n to n/n'),
    ('a key that takes a row away', r'(?m)^( +)include:$', r'\1exclude:\n\1  - share: 1\n\1include:',
     'the matrix needs no key exclude'),
    ('a test that takes no share', r'(?m)^( +run: .* test .*) --share .*$', r'\1',
     'do not take the share of their job'),
    ('a start on a push to each branch', r'(?m)^(name: toolchain\n[\s\S]*?\n  push:\n) +branches: \[main\]\n', r'\1',
     'only a pull request and a push to main can start the tests'),
    ('a start by hand', r'(?m)^(name: toolchain\n\non:\n)', r'\1  workflow_dispatch:\n',
     'only a pull request and a push to main can start the tests'),
    ('no start for a pull request', r'(?m)^(name: toolchain\n\non:\n)  pull_request:\n', r'\1',
     'only a pull request and a push to main can start the tests'),
    ('a check with a hidden error', r'(?m)^( +run: python project\.py check --commits .*)$', r'\1 || true',
     'and 1 run with if: github.base_ref && matrix.share =='),
    ('a check in each share', r'(?m)^ +if: github\.base_ref && matrix\.share == matrix\.of\n', '',
     'and 1 run with if: github.base_ref && matrix.share =='),
    ('a check in the first share', r'(?m)^( +if: github\.base_ref && matrix\.share == )matrix\.of$', r'\g<1>1',
     'and 1 run with if: github.base_ref && matrix.share =='),
    ('a test that never runs', r'(?m)^( +if: )github\.base_ref(\n +run: python project\.py test --toolchain --share)',
     r'\1matrix.share == 0\2', 'and 1 run with if: github.base_ref is right'),
    ('a planted fault for 1 branch alone', r'(?m)^( +if: github\.base_ref)(\n +run: python .* --break)',
     r"\1 == 'dev'\2", 'and 1 run with if: github.base_ref is right'),
    ('a test on a push', r'(?m)^ +if: github\.base_ref\n( +run: python project\.py test )', r'\1',
     'and 1 run with if: github.base_ref is right'),
    ('a push that skips the whole job', r'(?m)^(name: toolchain\n[\s\S]*?\n)( +)(runs-on: )',
     r'\1\2if: github.base_ref\n\2\3', 'can skip the job'),
    ('a last job that takes a skipped one as good', r'test "\$RESULT" = success', 'test "$RESULT" != failure',
     'does not end with an error if'),
    ('a last job that waits for nobody', r'(?m)^ +needs: (?:share|gate)\n', '', 'does not wait for'),
    ('a last job that can be skipped', r'(?m)^ +if: always\(\)\n', '', 'needs `if: always()`'),
    ('a job that is good after an error', r'(?m)^( +)(runs-on: \$\{\{ matrix\.runner \}\})$',
     r'\1\2\n\1continue-on-error: true', 'has the key continue-on-error here'),
    ('a step with a shell of its own', r'(?m)^( +)(run: python project\.py .*)$', r'\1\2\n\1shell: true {0}',
     'has the key shell here'),
    ('a step in another folder', r'(?m)^( +)(run: python project\.py .*)$', r'\1\2\n\1working-directory: other',
     'has the key working-directory here'),
    ('a shell of a job that runs nothing', r'(?m)^( +shell: )bash$', r'\1true {0}', 'the shell of a job is bash'),
    ('a checkout of another commit', r'(?m)^( +)(persist-credentials: false)$', r'\1ref: main\n\1\2',
     'the checkout takes no ref'),
    ('a checkout of a strange commit in the job that can write',
     r'(?m)^( +)(persist-credentials: false)$(?=\n +- name: Decide)',
     r'\1ref: ${{ github.event.workflow_run.head_sha }}\n\1\2', 'the checkout takes no ref'),
    ('a checkout with its keys in 1 line', r'(?m)^( +- uses: actions/checkout@\w+\n +with:)\n +(persist\S+ false)\n'
     r'(?! +fetch-depth)', r'\1 {\2, ref: main}\n', 'below jobs, each line has 1 key'),
    ('a test that is only a text', r'(?m)^( +)- name: (\w+)\n( +if: github\.base_ref\n)( +run: .*)$',
     r'\1- run: |\n\1    : <<END\n\1    - name: \2\n  \3  \4', 'and 1 run with if: github.base_ref is right'),
    ('a gate that never runs', r'(?m)^( +)- name: Gate$', r'\1- name: Gate\n\1  if: false',
     'and 1 run with env BASE: '),
    ('a gate for another branch', r'(?m)^( +INTO: )\$\{\{ github\.base_ref \}\}$', r'\1dev', 'and 1 run with env '),
    ('a range with no commit', r'(?m)^( +HEAD: .*\.)head(\.sha \}\})$', r'\1base\2',
     'HEAD: ${{ github.event.pull_request.head.sha }}'),
    ('the jobs of 1 gate alone', r'(gate --jobs --into "\$INTO")\)', r'\1 --gate debug)',
     'and 1 run with env INTO: ${{ github.base_ref }} is right'),
    ('a run with a line too many', r'(?m)^( +)(rows=\$\(.* gate --jobs --into "\$INTO"\))$', r'\1set -e\n\1\2',
     'the runs with exactly the text "rows=$('),
    ('a run whose lines are joined', r'(?m)^( +run: )\|(\n +rows=\$\(.* gate --jobs --into "\$INTO"\))$', r'\1>\2',
     'the runs with exactly the text "rows=$('),
    ('a release with no test', r'(?m)^ +- name: (?:Check|Test)\n +run: python project\.py (?:check|test)\n', '',
     'have no place, and 1 run with no other key is right'),
    ('a release that hides a red test', r'(?m)^( +run: python project\.py (?:check|test))$', r'\1 || true',
     'have no place, and 1 run with no other key is right'),
    ('a job for Windows with no shell', r'(?m)^( +runs-on: \$\{\{ matrix\.runner \}\}\n(?: {4,6}\w.*\n)*?)'
     r' {4}defaults:\n {6}run:\n {8}shell: bash\n', r'\1', 'can run on Windows, so it needs the shell bash'),
    ('a second job with the name of the last one', r'(?m)^  description:$', '  toolchain:',
     '2 jobs can have the name toolchain'),
    ('a job with a name that can be each text', r'(?m)^( +)name: gate \(.*\)$', r'\1name: ${{ matrix.gate }}',
     '2 jobs can have the name toolchain'),
    ('a job of a pull request in 1 line', r'(?ms)^(name: pull_request\n.*?\n  description:).*\Z',
     r"\1 {runs-on: ubuntu-26.04, if: github.event.action != 'edited'}\n", 'cannot read this job'))
YAML, PROMISED = 'the tools have 1 ending for a workflow', 'project.py states the version of Python'
READS = 'the check reads %s'
RIGHT = (
    ('a tab in the text of a block', r'(?m)^( +)run: (\w.*)$', '\\1run: |\n\\1  \t\\2\n\\1  \tname: 1'),
    ('a comment after a tab', r'(?m)^( +)(runs-on: )', '\t# ${{ a\n\\1\\2'),
    ('an expression of 2 lines', r'(?m)^( +)if: (always\(\))$', r'\1if: >-\n\1  ${{ github.actor &&\n\1  \2 }}'),
    ('an expression of 2 lines in a block', r'(?m)^( +)run: (\w.*)$',
     r'\1run: |\n\1  \2\n\1  echo "${{ 1 &&\n\1  2 }}"'))
PULLED, OTHERS = ('pull_request', 'pull_request_target'), ('push', 'workflow_call', 'issue_comment')
FORMS = {
    'as 1 word': 'on: %s\n', 'as 1 word in quotes': "on: '%s'\n",
    'in a list of 1 line': 'on: [workflow_dispatch, %s]\n',
    'in a list of 1 line with quotes': 'on: [ "%s", workflow_dispatch ]\n',
    'in a list': 'on:\n  - workflow_dispatch\n  - %s\n', 'in a list with no indent': 'on:\n- %s\n- workflow_dispatch\n',
    'as a key': 'on:\n  workflow_dispatch:\n  %s:\n',
    'as a key with types': 'on:\n  %s:\n    types: [created, edited]\n',
    'as a key with a table in its line': 'on:\n  %s: {types: [created, edited]}\n',
    'as a key in quotes': "on:\n  '%s':\n", 'below a key in quotes': '"on":\n  %s:\n',
    'below a comment': 'on:  # the events\n\n  # 1 of them\n  %s:\n'}
UNREAD = {'in a table of 1 line': 'on: {%s: {types: [edited]}}\n', 'in a list of 2 lines': 'on: [push,\n  %s]\n',
          'below its key': 'on:\n  ? %s\n'}
SKIPS, REFUSES = 'the check finds a skipped job with its event %s', 'the check refuses an event %s'
GOOD = 'the check reads each form, and a good workflow is no fault'
FLOW = '''name: %s

%s
permissions: {}

jobs:
  %s:
%s    runs-on: ubuntu-26.04
    timeout-minutes: 5
    steps:
      - run: true
'''
CLAIMS = (*(SKIPS % one for one in FORMS), *(REFUSES % one for one in UNREAD), GOOD, CHANGE, LOST, MORE, BACK, KEEPS,
          ENTIRE, RIGHTS, OLDER, ALONE,
          *(FOUND % what for what, *_ in KINDS), 'pin writes the workflows of a project',
          'the files that pin writes are no fault', 'the workflows of the tools are no fault',
          'each kind of change has a place', YAML, PROMISED, *(READS % what for what, *_ in RIGHT))
FAULTS = {
    'a changed file is no fault': (
        GIVEN, "errors='replace') != text:", "errors='replace') == '':", CHANGE),
    'a lost file is no fault': (
        GIVEN, '    for path, text in compared(root, config).items():\n',
        '    for path, text in compared(root, config).items():\n        if not (root / path).is_file():\n'
        '            continue\n', LOST),
    'a file more is no fault': (GIVEN, 'for path in mine if path not in texts]', 'for path in ()]',
                                MORE),
    'pin writes a commit before it has it': (
        'setup/pin.py', '    if not (HERE.parent / commit).is_dir():\n', '    if False:\n', KEEPS),
    'pin leaves a changed file': (
        'setup/pin.py',
        "        text_given(path, text, "
        "path.read_text(encoding='utf-8', errors='replace') if path.is_file() else None)\n",
        "        if not path.is_file():\n            text_given(path, text)\n",
        BACK),
    'pin writes into the file itself': (
        'core/own_writes.py', '            _put_named(part, place)\n',
        '            place.write_bytes(part.read_bytes())\n', ENTIRE),
    'the part of a stopped pin stays': (
        'core/own_writes.py', '    for left in old_parts(place.parent, place.name):\n', '    for left in ():\n', OLDER),
    'pin removes each old part': (
        'core/own_writes.py', 'old_parts(place.parent, place.name)', 'old_parts(place.parent)', ALONE),
    'a tab before a text is no fault': (
        OWN, 'for number in tabs_of(text)]', 'for number in ()]', FOUND % 'a tab before the text'),
    'an open expression is no fault': (
        OWN, 'for number in open_expressions(text)]', 'for number in ()]', FOUND % 'an expression with no end'),
    'a tab in a block text is a fault': (
        OWN, 'for number, line, stated, _ in lines_outside(text):\n        spaces',
        "for number, line, stated, _ in ((*one, None, '') for one in enumerate(text.splitlines(), 1)):\n        spaces",
        READS % 'a tab in the text of a block'),
    'a tab before a comment is a fault': (
        OWN, "and not line.lstrip().startswith('#')", 'and True', READS % 'a comment after a tab'),
    'an expression ends in its line': (
        OWN, r"re.compile(r'(?s)\$\{\{", r"re.compile(r'(?m)\$\{\{(?!.*\}\}).*$|\$\{\{",
        READS % 'an expression of 2 lines in a block'),
    'a workflow can have a different ending': (OWN, "* path.endswith('.yaml')", '* 0', YAML),
    'a workflow can run a different version of Python': (
        OWN, '''and value.strip('"\\'') != promised]''', 'and False]', FOUND % 'another version of Python'),
    'project.py can state no version of Python': (
        OWN, "'no version: it needs the line PYTHON = <number>, <number>'", "'3.13'", PROMISED),
    'a value with a colon is no fault': (
        OWN, "and (': ' in value or value.endswith(':'))]", 'and False]', FOUND % 'a value with a colon'),
    'a row can state another machine': (
        OWN, "if values.get(key, '') != wanted]", 'if False]', FOUND % 'another runner'),
    'a row in another order is not compared': (
        OWN, r'(\S+)[ \t]*\n((?:\1 .*\n|[ \t]*\n)*)',
        r'(\S+)[ \t]*\n((?: +share: .*\n +of: .*\n +runner: .*\n +architecture: .*\n(?: +llvm: .*\n)?)?)',
        FOUND % 'another runner after its processor'),
    'a key with a wrong name is no fault': (
        OWN, 'if keys[-1] not in known_keys(keys, KEYS)]', 'if False]', FOUND % 'a key with a wrong name'),
    'a job that needs a lost job is no fault': (
        OWN, 'if name not in jobs]', 'if False]', FOUND % 'a job that is not there'),
    'a machine that changes on its own is no fault': (
        OWN, "for label in dict.fromkeys(MOVING.findall(text))]", 'for label in ()]',
        FOUND % 'a machine that changes on its own'),
    'a target with no test is no fault': (
        OWN, 'for target in every if target not in stated]', 'for target in ()]', FOUND % 'a lost target'),
    'a key of a cache that names no file is no fault': (
        OWN, 'if not files(root, [name])]', 'if False]', FOUND % 'a key of a cache with no file'),
    'a job that an edit skips is no fault': (
        OWN, "and value != 'always()']", 'and False]', FOUND % 'a job of a pull request that an edit skips'),
    'the events that a caller gives do not count': (
        OWN, 'if caller else []', 'if False else []', FOUND % 'a job of a pull request that an edit skips'),
    'an event in a list is not read': (
        OWN, "return {row.strip('- \"\\'') for row in rows}", 'return {None} - {None}', SKIPS % 'in a list'),
    'an event in the line of its key is not read': (
        OWN, "return set(re.findall(r'\\w+', value)) if", 'return set() if', SKIPS % 'as 1 word'),
    'only 1 event of a pull request counts': (
        OWN, "{'pull_request', 'pull_request_target'}", "{'pull_request'}", SKIPS % 'as a key'),
    'a key in quotes is no key': (
        OWN, '''(["']?)on''', '()on', SKIPS % 'below a key in quotes'),
    'a form that the check cannot read is no fault': (
        OWN, '    if None in events:\n', '    if None in events:\n        return []\n    if None in events:\n',
        REFUSES % 'in a table of 1 line'),
    'each event counts as one of a pull request': (
        OWN, 'if not PULLED & set().union(*events):', 'if not events:',
        'the workflows of the tools are no fault'),
    'a share can be lost': (
        OWN, 'if sorted(mine) != sorted(wanted[target])]', 'if len({*mine}) != len(mine)]', FOUND % 'a lost share'),
    'a share can come 2 times': (
        OWN, 'if sorted(mine) != sorted(wanted[target])]', 'if not {*mine} <= {*wanted[target]}]',
        FOUND % 'a share that comes 2 times'),
    'a share can have another number': (
        OWN, 'if sorted(mine) != sorted(wanted[target])]',
        "if sorted(one.split('/')[0] for one in mine) != sorted(one.split('/')[0] for one in wanted[target])]",
        FOUND % 'a share of another number'),
    'the matrix can take a row away': (
        OWN, "and keys[4] != 'include']", 'and False]', FOUND % 'a key that takes a row away'),
    'the tests of a share can be the whole test': (
        OWN, "and not value.endswith(' ' + SHARE)]", 'and False]',
        FOUND % 'a test that takes no share'),
    'the check can run in each share, and a test in none': (
        OWN, 'if seen[start] != [wanted]]', 'if not seen[start]]', FOUND % 'a check in each share'),
    'the check can run in any share': (
        OWN, 'if seen[start] != [wanted]]',
        "if seen[start] not in ([wanted], [{**wanted, 'if': 'github.base_ref && matrix.share == 1'}])]",
        FOUND % 'a check in the first share'),
    'the tests can start on a push to each branch': (
        OWN, '* (found != EVENTS)', '* (found not in (EVENTS, EVENTS[:2]))',
        FOUND % 'a start on a push to each branch'),
    'the tests can start by hand': (
        OWN, '* (found != EVENTS)', '* any(one not in found for one in EVENTS)', FOUND % 'a start by hand'),
    'the tests need no start for a pull request': (
        OWN, '* (found != EVENTS)', '* any(one not in EVENTS for one in found)', FOUND % 'no start for a pull request'),
    'a command can hide an error': (
        OWN, '    for _, step in steps_of(text):\n        if step', '    for _, step in steps_of(text):\n'
        "        step['run'] = next((one for one in must if step.get('run', '').startswith(one)), '')\n        if step",
        FOUND % 'a check with a hidden error'),
    'an `if` can skip the tests of a share': (
        OWN, 'if seen[start] != [wanted]]', "if seen[start] not in ([wanted], [{'if': 'matrix.share == 0'}])]",
        FOUND % 'a test that never runs'),
    'the planted faults can run for 1 branch alone': (
        OWN, 'if seen[start] != [wanted]]', "if seen[start] not in ([wanted], [{'if': \"github.base_ref == 'dev'\"}])]",
        FOUND % 'a planted fault for 1 branch alone'),
    'a test can run on a push': (
        OWN, 'if seen[start] != [wanted]]', "if seen[start] not in ([wanted], [{}])]", FOUND % 'a test on a push'),
    'a job can be skipped on a push, and the last one is then red': (
        OWN, "and value != 'always()']", "and value not in ('always()', 'github.base_ref')]",
        FOUND % 'a push that skips the whole job'),
    'the last job can take any result': (
        OWN, "if (['steps', 'run'], 'test \"$%s\" = success' % word) in mine}", 'if word}',
        FOUND % 'a last job that takes a skipped one as good'),
    'the last job can wait for nobody': (
        OWN, "            if name not in seen]", '            if False]', FOUND % 'a last job that waits for nobody'),
    'the last job can have no if': (
        OWN, "!= [(['if'], 'always()')])", "not in ([], [(['if'], 'always()')]))",
        FOUND % 'a last job that can be skipped'),
    'a job can be good after an error': (
        OWN, "steps timeout-minutes strategy'.split(),", "steps timeout-minutes strategy continue-on-error'.split(),",
        FOUND % 'a job that is good after an error'),
    'a step can have each shell': (
        OWN, "'step': 'id if name uses run with env'.split()}", "'step': 'id if name uses run with env shell'.split()}",
        FOUND % 'a step with a shell of its own'),
    'a step can run in each folder': (
        OWN, "'step': 'id if name uses run with env'.split()}",
        "'step': 'id if name uses run with env working-directory'.split()}", FOUND % 'a step in another folder'),
    'a job can have each shell': (OWN, 'and value != SHELL]', 'and not value]',
                                  FOUND % 'a shell of a job that runs nothing'),
    'a checkout can take each commit': (
        OWN, "('persist-credentials', 'fetch-depth')", "('persist-credentials', 'fetch-depth', 'ref')",
        FOUND % 'a checkout of another commit'),
    'the job that can write can take each commit': (
        OWN, "key.removeprefix('with ') not in TAKES]", "key.removeprefix('with ') not in TAKES "
        "and 'head_sha' not in step[key]]", FOUND % 'a checkout of a strange commit in the job that can write'),
    'a table in 1 line is no fault': (
        OWN, "(rest == '{}' or '{' not in rest and", "(rest == '{}' or", FOUND % 'a checkout with its keys in 1 line'),
    'a step in a text counts': (
        OWN, '    for _, step in steps_of(text):\n        if step',
        "    found = [step for _, step in steps_of(text)]\n    for step in [*found, *(\n"
        "            dict(re.findall(r'(?m)^(?:- )?(\\w+): (.*)$', one.get('run', ''))) for one in found)]:\n"
        "        if step",
        FOUND % 'a test that is only a text'),
    'the gate of a project can be skipped': (
        OWN, 'GATE: {**RANGE, **INTO}}', '}', FOUND % 'a gate that never runs'),
    'the gate can look into another branch': (
        OWN, 'if seen[start] != [wanted]]',
        "if [{**one, 'env INTO': 0} for one in seen[start]] != [{**wanted, 'env INTO': 0}]]",
        FOUND % 'a gate for another branch'),
    'the commits of a range can be others': (
        OWN, 'if seen[start] != [wanted]]',
        "if [{**one, 'env HEAD': 0} for one in seen[start]] != [{**wanted, 'env HEAD': 0}]]",
        FOUND % 'a range with no commit'),
    'the jobs can be those of 1 gate': (OWN, "{JOBS % '': INTO, ", '{', FOUND % 'the jobs of 1 gate alone'),
    'a text of 2 lines is not read': (
        OWN, "text_below(lines, number) if value.startswith('|') else value", 'value',
        'the workflows of the tools are no fault'),
    'a release needs no test': (
        OWN, "{'python project.py check': {}, 'python project.py test': {},", '{',
        FOUND % 'a release with no test'),
    'a release can hide an error': (
        OWN, '    for _, step in steps_of(text):\n        if step', '    for _, step in steps_of(text):\n'
        "        step['run'] = step.get('run', '').removesuffix(' || true')\n        if step",
        FOUND % 'a release that hides a red test'),
    'a run can have more lines': (
        OWN, '    for _, step in steps_of(text):\n        if step', '    for _, step in steps_of(text):\n'
        "        step['run'] = step.get('run', '').removeprefix('set -e\\n')\n        if step",
        FOUND % 'a run with a line too many'),
    'GitHub can join the lines of a run': (
        OWN, "if value.startswith('|') else value", 'if BLOCK.fullmatch(value) else value',
        FOUND % 'a run whose lines are joined'),
    'a job can run in the shell of Windows': (
        OWN, 'and keys[1] not in shells]', 'and False]', FOUND % 'a job for Windows with no shell'),
    '2 jobs can have the name of the last one': (
        OWN, 'if len(places) != 1]', 'if not places]', FOUND % 'a second job with the name of the last one'),
    'an expression in a name is a text': (
        OWN, "'.*'.join(map(re.escape, EXPRESSION.split(name)))", 're.escape(name)',
        'the workflows of the tools are no fault'),
    'a name that is only an expression does not count': (
        OWN, 'if re.fullmatch(form, name)]', "if form != '.*' and re.fullmatch(form, name)]",
        FOUND % 'a job with a name that can be each text'),
    'a job in 1 line is no fault': (
        OWN, '(value or keys[1:] and keys[1] not in read)', 'False', FOUND % 'a job of a pull request in 1 line')}
FAULTS_OF = {'Linux': {
    'a file gets the rights of a new one': (
        'core/own_writes.py', 'part.chmod(stat.S_IMODE(os.stat(place).st_mode))', 'pass', RIGHTS)}}
STOPPED, DAY = 86, 86400
OWN_SETTINGS = '''[project]
name = "my_tools"
license = "AGPL-3.0-only"
notice = ["SPDX-FileCopyrightText: <year> <holder>", "", "SPDX-License-Identifier: AGPL-3.0-only"]
targets = ["x86_64-windows-gnu", "x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-windows-gnu"]
'''
FLOWS = '.github/workflows/'
PIN = 'repository = "https://github.com/someone/tools"\ncommit = "%s"'


def one_changed(draw, text):
    lines = text.splitlines(keepends=True)
    at = draw.pick([at for at, line in enumerate(lines) if line.strip()])
    how = draw.pick(('a lost line', 'another character', 'a line more'))
    changed = {'a lost line': [], 'another character': [lines[at][:-2] + ('x' if lines[at][-2] != 'x' else 'y') + '\n'],
               'a line more': [lines[at], '# %s\n' % draw.word()]}[how]
    return how, ''.join(lines[:at] + changed + lines[at + 1:])


def given_faults(draw, world, kit):
    root = world.place / 'project'
    texts = files_of(draw_project(draw, languages=('python',)))
    settings, commit = texts['.toolchain/project.toml'], kit.home.name
    texts['.toolchain/project.toml'] = re.sub(r'repository = .*\ncommit = .*', PIN % commit, settings)
    root.mkdir()
    write(root, {**texts, 'cla.md': '# The agreement\n'})
    repository(root)
    said = kit.run(root, 'pin')
    paths = [line.removeprefix('wrote ') for line in said.lines() if line.startswith('wrote ')]
    claim(said.status == 0 and len(paths) > 5, 'pin writes the workflows of a project: %s' % said.text)
    right = {path: (root / path).read_text(encoding='utf-8') for path in paths}
    said = kit.run(root, 'given_files')
    claim(said.status == 0, 'the files that pin writes are no fault: %s' % said.text)
    ways = {path: one_changed(draw, text) for path, text in right.items()}
    write_all(root, {path: text for path, (_, text) in ways.items()})
    named = kit.run(root, 'given_files').text
    for path, (how, _) in ways.items():
        if path + ' is not the file of the commit' not in named:
            yield '%s: %s, %s: %s' % (CHANGE, path, how, named)
    lost, more = draw.pick([path for path in right if path.startswith(FLOWS)]), FLOWS + draw.word() + '.yml'
    (root / lost).unlink()
    put_text(root / more, 'name: more\n')
    named = kit.run(root, 'given_files').text
    if lost + ' is not there' not in named:
        yield '%s: %s: %s' % (LOST, lost, named)
    if more + ': the tools give no workflow' not in named:
        yield '%s: %s: %s' % (MORE, more, named)
    (root / more).unlink()
    said = kit.run(root, 'pin')
    if said.status or {path: (root / path).read_text(encoding='utf-8') for path in right} != right:
        yield '%s: they differ: %s' % (BACK, said.text[-900:])
    yield from stopped_pin(draw.inner('stop'), world, kit, root, right)
    path = root / '.toolchain' / 'project.toml'
    stated = path.read_text(encoding='utf-8').replace('https://github.com/someone/tools', (root / 'none').as_posix())
    put_text(path, stated)
    said = kit.run(root, 'pin', '%040x' % draw.number())
    if said.status != 1 or path.read_text(encoding='utf-8') != stated:
        yield '%s: %d: %s' % (KEEPS, said.status, said.text)


def stopped_pin(draw, world, kit, root, right):
    name, listed = draw.pick(sorted(right)), world.place / 'writes.txt'
    path, old = root / name, '%s\n' % draw.word()

    def pinned(kind):
        put_text(path, old)
        path.chmod(0o640)
        return kit.run(root, 'pin', hook=(str(HERE / 'tests' / 'projects' / 'stopper.py'), str(listed), kind))
    said = pinned('none')
    kinds = [kind for kind in listed.read_text(encoding='utf-8').split('\n') if '/' + path.name in kind]
    for kind in kinds:
        end, there = pinned(kind), path.read_text(encoding='utf-8')
        if end.status != STOPPED or there not in (old, right[name]):
            yield '%s: %s at %s: %d: %r: %s' % (ENTIRE, name, kind, end.status, there[:200], end.text[-900:])
    put_text(path, old)
    path.chmod(0o640)
    wanted = path.stat().st_mode & 0o777
    parts = list(path.parent.glob(path.name + '.*.part'))
    other = path.with_name('%s.%016x.part' % (draw.word(), draw.number()))
    put_text(other, old)
    for left in (*parts, other):
        os.utime(left, (time.time() - 2 * DAY,) * 2)
    said, left = kit.run(root, 'pin'), list(path.parent.glob(path.name + '.*.part'))
    if not other.is_file():
        yield '%s: %s: %s' % (ALONE, other.name, said.text[-900:])
    if path.stat().st_mode & 0o777 != wanted:
        yield '%s: %s has %o, and not %o' % (RIGHTS, name, path.stat().st_mode & 0o777, wanted)
    if len(parts) != 1 or left or said.status or path.read_text(encoding='utf-8') != right[name]:
        yield '%s: %d of %s, and then %d: %s' % (OLDER, len(parts), name, len(left), said.text[-900:])


def write_all(root, texts):
    for path, text in texts.items():
        put_text(root / path, text)


def own_faults(draw, kit, aimed):
    flows = {path.name: path.read_text(encoding='utf-8') for path in (kit.home / FLOWS).iterdir()}
    said = kit.run(kit.home, 'github_workflows')
    claim(said.status == 0, 'the workflows of the tools are no fault: %s' % said.text)
    for what, old, new, words in draw.order([one for one in KINDS if aimed in ('', FOUND % one[0])]):
        places = [(name, found) for name, text in sorted(flows.items()) for found in re.finditer(old, text)]
        claim(places, 'each kind of change has a place: not %s' % what)
        name, found = draw.pick(places)
        text = flows[name]
        write_all(kit.home / FLOWS, {name: text[:found.start()] + found.expand(new) + text[found.end():]})
        said = kit.run(kit.home, 'github_workflows')
        if not said.status or FLOWS + name not in said.text or words not in said.text:
            yield '%s: in %s: %s' % (FOUND % what, name, said.text)
        write_all(kit.home / FLOWS, {name: text})
    for what, old, new in [one for one in RIGHT if aimed in ('', READS % one[0])]:
        name, found = draw.pick([(name, one) for name, text in sorted(flows.items()) for one in re.finditer(old, text)])
        text = flows[name]
        put_text(kit.home / FLOWS / name, text[:found.start()] + found.expand(new) + text[found.end():])
        said = kit.run(kit.home, 'github_workflows').text
        if 'GitHub cannot read' in said:
            yield '%s: in %s: %s' % (READS % what, name, said)
        put_text(kit.home / FLOWS / name, text)


def other_faults(draw, kit):
    more, project = kit.home / FLOWS / (draw.word() + '.yaml'), kit.home / 'project.py'
    text = project.read_text(encoding='utf-8')
    put_text(more, FLOW % ('more', 'on: push', 'more', ''))
    put_text(project, re.sub(r'(?m)^PYTHON = .*\n', '', text))
    said = kit.run(kit.home, 'github_workflows').text
    if more.name + ': the tools have 1 ending' not in said:
        yield '%s: %s' % (YAML, said)
    if 'project.py promises no version' not in said:
        yield '%s: %s' % (PROMISED, said)
    more.unlink()
    put_text(project, text)


def event_faults(draw, kit):
    rows = [(kind, form, event) for kind, forms, events in (
        (SKIPS, FORMS, PULLED), (REFUSES, UNREAD, PULLED), (GOOD, FORMS, (draw.pick(OTHERS),)))
        for form in forms for event in events]
    texts, flows = {**FORMS, **UNREAD}, kit.home / FLOWS
    for skips in (True, False):
        mine = rows if skips else [row for row in rows if row[0] != REFUSES]
        names = {'%s_%d.yml' % (draw.word(), at): row for at, row in enumerate(mine)}
        write_all(flows, {name: FLOW % (name[:-4], texts[form] % event, draw.word(),
            "    if: github.event.action != 'edited'\n" * skips)
                          for name, (_, form, event) in names.items()})
        lines = kit.run(kit.home, 'github_workflows').lines()
        for name, (kind, form, event) in names.items():
            said = [line for line in lines if line.startswith(FLOWS + name + ':')]
            words = {SKIPS: 'can skip the job', REFUSES: 'cannot read which events'}.get(kind if skips else GOOD)
            if (not said) == bool(words) or words and words not in said[0]:
                yield '%s: %s %s, %s an if: %s' % (kind % form if skips and kind != GOOD else GOOD, event, form,
                                                   'with' if skips else 'without', said)
            (flows / name).unlink()


def holds(draw, world):
    kit = world.tools.copied(world.place / ('%040x' % draw.number()))
    for path in ('.toolchain/project.toml', '.toolchain/config/c.toml', '.toolchain/config/csharp.toml'):
        (kit.home / path).parent.mkdir(parents=True, exist_ok=True)
        put_text(kit.home / path, '' if 'config' in path else OWN_SETTINGS)
    repository(kit.home)
    given, wrong = (CHANGE, LOST, MORE, BACK, KEEPS, ENTIRE, RIGHTS, OLDER, ALONE), []
    if world.aimed in ('', *given):
        wrong += given_faults(draw.inner('given'), world, kit)
    if world.aimed not in given:
        wrong += [*own_faults(draw.inner('own'), kit, world.aimed), *(other_faults(
            draw.inner('other'), kit) if world.aimed in ('', YAML, PROMISED) else ())]
    if world.aimed not in (*given, YAML, PROMISED, *(FOUND % what for what, *_ in KINDS), *(
            READS % what for what, *_ in RIGHT)):
        wrong += event_faults(draw.inner('events'), kit)
    claim(not wrong, *wrong)
    return repr(kit.home.name)

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""workflow_files reads a workflow of GitHub and runs its steps on this machine.
Nothing leaves the machine.

workflow_read  Reads the forms of YAML that the workflows use. A line that it
               cannot read stops the rule.
answered       The value of an expression, from the names that the rule gives. A
               name that the rule does not give stops the rule too.
Job            1 job on 1 machine. Its steps share a folder, the outputs of the
               steps and the variables, as on GitHub.
by_shell       On Linux, bash runs the text of the step, with the options that
               GitHub gives it.
by_hand        The guard of Windows lets no shell start. So the rule itself
               starts the commands of Python that the step names, and keeps what
               they write. It then says that no shell ran. A line with another
               command is not proven there, and `unread` holds it.
"""
import dataclasses
import platform
import re
import shlex
import subprocess
import sys

from projects.claims import claim
from projects.tools import fresh_variables

LINUX = platform.system() != 'Windows'
KEY = re.compile(r'([\w.-]+|\'[^\']*\'):(?: +(.*))?')
PYTHON = re.compile(r'(?:(\w+)=\$\()?python3? (project\.py [^|;&()]*?)(\))?(?: > (\S+))?')
SHOWN = re.compile(r'echo "(\w+)=\$(\w+)" >> "\$GITHUB_OUTPUT"')
TESTED = re.compile(r'test "\$(\w+)" (!?=) (\w+)')
READ, VALUE = 'the rule can read each line of a workflow', 'the rule has a value for each expression'
STEP = 'a job has the step that the rule runs'
READABLE = READ, VALUE, STEP
SAID = 'the shell did not run on this system: the rule started the commands of Python that each step names'


def bare(value):
    return value[1:-1] if value[:1] in ('"', "'") and value[-1] == value[0] else value


def plain(value):
    value = re.sub(r'\s+#.*$', '', value) if value[:1] not in '\'"' else value
    if value.startswith('[') and value.endswith(']'):
        return [bare(one.strip()) for one in value[1:-1].split(',')]
    return {} if value == '{}' else bare(value)


def block_of(lines, at, depth):
    held = []
    while at < len(lines) and (not lines[at].strip() or lines[at].startswith(' ' * (depth + 1))):
        held.append(lines[at])
        at += 1
    inner = min((len(line) - len(line.lstrip()) for line in held if line.strip()), default=0)
    return '\n'.join(line[inner:] for line in held).rstrip('\n') + '\n', at


@dataclasses.dataclass(frozen=True)
class Node:
    depth: int
    place: object
    key: object
    table: dict = dataclasses.field(default_factory=dict)
    rows: list = dataclasses.field(default_factory=list)

    def ends_at(self, text, mine):
        return mine < self.depth or self.rows and mine == self.depth and not text.startswith('- ')

    def closed(self):
        self.place[self.key] = self.rows or self.table


def node_of(lines):
    whole, at = {}, 0
    nodes = [Node(0, whole, 'whole')]
    while at < len(lines):
        line = lines[at]
        text, mine, at = line.strip(), len(line) - len(line.lstrip()), at + 1
        if not text or text.startswith('#'):
            continue
        while nodes[-1].ends_at(text, mine):
            nodes.pop().closed()
        node = nodes[-1]
        if text.startswith('- '):
            node.rows.append(plain(text[2:]))
            if not KEY.fullmatch(text[2:]):
                continue
            node = Node(mine + 2, node.rows, len(node.rows) - 1)
            nodes.append(node)
            text, mine = text[2:].strip(), mine + 2
        stated = KEY.fullmatch(text)
        claim(stated and mine == node.depth, '%s: not %s' % (READ, line))
        key, value = plain(stated[1]), stated[2] or ''
        if value.startswith('|'):
            node.table[key], at = block_of(lines, at, mine)
        elif value:
            node.table[key] = plain(value)
        else:
            nodes.append(Node(next_depth(lines, at, mine), node.table, key))
    for node in reversed(nodes):
        node.closed()
    return whole['whole']


def next_depth(lines, at, depth):
    following = next((line for line in lines[at:] if line.strip() and not line.strip().startswith('#')), '')
    mine = len(following) - len(following.lstrip())
    return mine if mine > depth or mine == depth and following.strip().startswith('- ') else depth + 1


def workflow_read(path):
    return node_of(path.read_text(encoding='utf-8').splitlines())


def value_of(text, names):
    text = text.strip()
    if text.startswith("'") and text.endswith("'"):
        return text[1:-1]
    claim(text in names, '%s: not for %s' % (VALUE, text))
    return names[text]


def compared(text, names):
    for sign in ('==', '!='):
        if sign in text:
            one, other = (value_of(part, names) for part in text.split(sign))
            return (one == other) == (sign == '==')
    return value_of(text, names)


def answered(text, names):
    either = []
    for part in text.split('||'):
        every = [compared(one, names) for one in part.split('&&')]
        either.append(next((one for one in every if not one), every[-1]))
    return next((one for one in either if one), either[-1])


def filled(text, names):
    return re.sub(r'\$\{\{(.*?)\}\}', lambda one: str(answered(one[1], names)), text)


class Job:
    def __init__(self, workflow, name, root, names, env=None):
        self.workflow, self.job, self.root = workflow, workflow['jobs'][name], root
        self.names, self.unread = dict(names), []
        self.env = {**fresh_variables(), **(env or {})}
        self.env.update({key: filled(value, self.names) for key, value in self.job.get('env', {}).items()})

    def step(self, name):
        step = next((one for one in self.job['steps'] if one.get('name') == name), None)
        claim(step, '%s: not %s' % (STEP, name))
        env = {**self.env, **{key: filled(value, self.names) for key, value in step.get('env', {}).items()}}
        script = filled(step['run'], self.names)
        done, said, given = (self.by_shell if LINUX else self.by_hand)(script, env)
        self.names.update({'steps.%s.outputs.%s' % (step.get('id'), key): value for key, value in given.items()})
        return done, said

    def outputs(self):
        return {key: filled(value, self.names) for key, value in self.job.get('outputs', {}).items()}

    def by_shell(self, script, env):
        work = self.root.parent / 'runner'
        work.mkdir(exist_ok=True)
        python, given = work / 'python', work / 'given.txt'
        python.write_text('#!/bin/sh\nexec %s "$@"\n' % shlex.quote(sys.executable), encoding='utf-8')
        python.chmod(0o755)
        given.write_text('', encoding='utf-8')
        (work / 'step.sh').write_text(script, encoding='utf-8')
        env = {**env, 'GITHUB_OUTPUT': str(given), 'RUNNER_TEMP': str(work), 'PATH': '%s:%s' % (work, env['PATH'])}
        done = subprocess.run(['bash', '--noprofile', '--norc', '-e', '-o', 'pipefail', str(work / 'step.sh')],
                              cwd=self.root, env=env, stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8',
                              errors='replace')
        lines = given.read_text(encoding='utf-8').splitlines()
        return done.returncode == 0, done.stdout + done.stderr, dict(line.split('=', 1) for line in lines)

    def by_hand(self, script, env):
        held, said, given = dict(env), '', {}
        for line in script.replace('\\\n', ' ').splitlines():
            line = line.strip()
            python, shown, tested = (one.fullmatch(line) for one in (PYTHON, SHOWN, TESTED))
            if python:
                words = [re.sub(r'\$(\w+)', lambda one: held[one[1]], word) for word in shlex.split(python[2])]
                done = subprocess.run([sys.executable, *words], cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                                      capture_output=True, encoding='utf-8', errors='replace')
                said += done.stdout + done.stderr
                held.update({python[1]: done.stdout.strip()} if python[1] else {})
                if done.returncode:
                    return False, said, given
            elif shown:
                given[shown[1]] = held[shown[2]]
            elif tested:
                if (held[tested[1]] == tested[3]) != (tested[2] == '='):
                    return False, said, given
            elif line:
                self.unread.append(line)
        return True, said, given

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tools runs the commands of my_toolchain as a person does, each in a process
of its own.

A fault is 1 change of the text of a tool. It goes into a copy of all tools, so
the whole tool runs with it. The guard keeps such a copy in the folder of its
case.

Tools    The tools of this repository, or a copy of them. A copy also has this
         folder, so that a fault can change it.
changed  Changes 1 text of a copy. The tools of the repository never change.
         Python takes a compiled file for the source with the same size and the
         same second. 2 faults can have both, so the time comes from the text.
         A file that nobody can read stops each run, and then each claim is red
         for that reason. So such a change stops the rule. READERS reads the
         files that no compiler reads.
shared_copy
         A copy with no change, for all rules whose tools are the same. The good
         form runs on it, as a fault runs on a copy. Else a claim could be red
         in a copy for a reason of its own, and each fault of it would look
         noticed. 1 copy serves all rules, since Python compiles each file 1
         time for each place of it. A rule can write there, and then the next
         one would run on changed tools. So each rule compares it with the tools
         before and after its run.
by_itself
         A check that stops with an error can have told some faults before, and
         its status is 1 too. So the status 1 needs the count of the faults,
         which a check prints last. An error of Python is never an end.
stand    Runs a stand: a text in which a rule calls the functions of a tool. A stand
         that stops proves nothing, as a rule that stops. If the error is one of
         a tool, rule.py judges it. `ends` has the numbers with which the stand
         may end, and a rule gives it only if the stand is made to end so.
need_stand
         The same judgement for a stand that the rule reads while it runs.
need_program
         Runs a program that is no tool, for example git. If it fails, the rule
         stops with its error.
stopped  Ends the rule with 2, since a rule with no tools proves nothing.
with_store
         One of the STORES of the rule, in place of the usual store.
told     The whole text of each command that ended, with its status and its
         time. A claim shows only a part of a text.
end      Reads a command to its end, so each answer has a status. After `most`
         seconds it stops the command, and the claim `late` is broken. A stop on
         Linux is a signal that the tools take, so they also end what they
         started. A fault can make a loop with no end. LIMIT shows it long
         before the time of the case is over.
begun    The programs that a seed started. A claim can break while one of them still
         runs, so all_over ends each of them after the seed.
FOR_ALL  A seed gets a part of the processors, since each compiler that links takes
         much memory. A check links nothing. The seeds wait for the same slots to
         read code, so with a part they would leave processors free. So a check
         gets all processors of the rule.
start    Starts a command and gives the process. The rule can stop it, start it
         in another place, or give it more variables of the environment.
fresh_variables
         The variables of a person at a prompt. Those of this run would tell the
         tools where the project and the store of the rule are.
SHARED   The folders of the store that no command here changes. A link leads to
         them. The cache of zig is not one: a fault must not reach the real one.
"""
import ast
import dataclasses
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from core.files import only_newest, own_name
from core.own_writes import cleared, put_whole
from fetching.unpack import one_run
from projects.claims import ENDED, Broken
from projects.own_errors import own_errors
from projects.put_files import put_copy, put_folder, put_text

HERE = Path(__file__).resolve().parents[2]
CODE = Path('src') / 'code'
FOR_ALL, CHECKS = {}, {path.stem for path in (HERE / CODE / 'checks').rglob('*.py')}
REMOVED = ('GIT_EDITOR', 'MTC_')
SINCE, SPAN = 10 ** 9, 6 * 10 ** 8
LIMIT, PATIENCE = 300, 10
FILES = 'project.py', 'license', '.gitattributes', '.gitignore'
FOLDERS = CODE, '.github', '.toolchain', 'tools', 'tests/projects'
COPY, COPIES = 'copy_', 4
READERS = {'.py': ast.parse, '.toml': tomllib.loads, '.json': json.loads}
SHARED = ('archives', 'csharp_guidelines', 'dotnet', 'lavapipe', 'llvm', 'slangc', 'wasmtime', 'zig')
COUNTED = re.compile(r'^faults: [1-9][0-9]*$', re.M)


@dataclasses.dataclass(frozen=True)
class Said:
    status: int
    text: str

    def lines(self):
        return self.text.splitlines()

    def by_itself(self):
        return self.status in (0, 1) and 'Traceback (most recent call last)' not in self.text and (
            self.status == len(COUNTED.findall(self.text)))


def clock(at):
    return time.strftime('%H:%M:%S', time.localtime(at)) if at else 'no known time'


def stopped(why):
    print(why, flush=True)
    sys.exit(2)


def need_readable(file, text):
    try:
        return text if READERS.get(file.suffix, str)(text) is not None else ''
    except (SyntaxError, ValueError) as error:
        stopped('nobody can read %s after the change: %s' % (file, error))


def need_program(*words):
    done = subprocess.run([*map(str, words)], capture_output=True, encoding='utf-8', errors='replace')
    if done.returncode:
        raise OSError('%s ended with %d: %s' % (words[0], done.returncode, done.stderr[-900:] or done.stdout[-900:]))


def need_ended(running, most=None):
    if running.wait(most) is None:
        raise OSError('%s has not ended' % running.args)


def store_named(store, name):
    return store.with_name('%s_%s' % (store.name, name))


def fresh_variables():
    return {name: value for name, value in {**os.environ}.items() if not name.startswith(REMOVED)}


class Tools:
    def __init__(self, store, home=HERE, told=None, begun=None):
        self.home, self.store, self.told = Path(home), Path(store), [] if told is None else told
        self.begun = [] if begun is None else begun

    def copied(self, place):
        shutil.rmtree(place, ignore_errors=True)
        for name in FOLDERS:
            put_folder(self.home / name, place / name, ignore=shutil.ignore_patterns('__pycache__'))
        for name in FILES:
            put_copy(self.home / name, place / name)
        return Tools(self.store, place, self.told, self.begun)

    def states(self, paths):
        return {path.relative_to(self.home).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in paths if path.is_file() and '__pycache__' not in path.parts}

    def own_states(self):
        return self.states([self.home / name for name in FILES] + [
            path for name in FOLDERS for path in (self.home / name).rglob('*')])

    def changed_in(self, place):
        mine, there = self.own_states(), Tools(self.store, place).states(place.rglob('*'))
        return sorted(name for name in {*mine, *there} if mine.get(name) != there.get(name))

    def shared_copy(self):
        states = repr(sorted(self.own_states().items()))
        place = self.store / (COPY + hashlib.sha256(states.encode()).hexdigest()[:16])
        with one_run(place):
            if place.is_dir() and self.changed_in(place):
                cleared(place)
            if not place.is_dir():
                put_whole(self.copied(own_name(place)).home, place)
                only_newest([path for path in self.store.glob(COPY + '*') if path.is_dir()], COPIES)
        return Tools(self.store, place, self.told, self.begun)

    def with_store(self, name):
        return Tools(store_named(self.store, name), self.home, self.told, self.begun)

    def of_seed(self):
        return Tools(self.store, self.home, [])

    def put_change(self, path, old, new):
        file = self.home / CODE / path
        text = file.read_text(encoding='utf-8')
        if self.home == HERE or self.home.name.startswith(COPY) or text.count(old) != 1:
            stopped('the change finds its text %d times in %s: %s' % (text.count(old), file, old))
        put_text(file, need_readable(file, text.replace(old, new)))
        seconds = SINCE + int(hashlib.sha256(file.read_bytes()).hexdigest(), 16) % SPAN
        os.utime(file, (seconds, seconds))

    def changed(self, path, old, new):
        self.put_change(path, old, new)
        return self

    def env(self, root):
        return {**os.environ, 'MTC_ROOT': str(root), 'MTC_STORE': str(self.store),
                'PYTHONPYCACHEPREFIX': str(self.store / 'python'), 'PYTHONUTF8': '1', 'PYTHONUNBUFFERED': '',
                'MC23T_LOCKS': str(self.store), 'MC23T_MACHINE': str(self.store)}

    def need_stand(self, status, text, ends=(0,)):
        self.told.append('== a stand ended with %s\n%s' % (status, text))
        if status not in ends and not own_errors(text):
            raise RuntimeError('the stand itself stopped with %s: %s' % (status, text[-3000:]))

    def stand(self, script, *words, ends=(0,), **how):
        done = subprocess.run([sys.executable, '-c', script, *map(str, words)], **{
            'capture_output': True, 'encoding': 'utf-8', 'errors': 'replace', 'stdin': subprocess.DEVNULL, **how})
        self.need_stand(done.returncode, done.stdout + done.stderr, ends)
        return done

    def begin(self, root, *words, hook=(), errors=subprocess.STDOUT, place=None, more=None, given=subprocess.DEVNULL,
              kind=subprocess.Popen):
        argv = [sys.executable, *hook, str(self.home / CODE / 'commands.py'), *words]
        whole = FOR_ALL if words[:1] and words[0] in CHECKS else {}
        running = kind(argv, cwd=place or root, env={**self.env(root), **whole, **(more or {})}, stdin=given,
                       stdout=subprocess.PIPE, stderr=errors)
        running.since = time.time(), root
        self.begun.append(running)
        return running

    def end(self, running, most=LIMIT, late=ENDED):
        try:
            said = running.communicate(timeout=most)[0]
        except subprocess.TimeoutExpired:
            self.over(running)
            raise Broken('%s: %s did not end in %d s, so the rule stopped it' % (late, running.args, most)) from None
        said = said.decode('utf-8', 'replace').replace('\r\n', '\n')
        self.note_run(running, said)
        return Said(running.returncode, said)

    def over(self, running):
        running.terminate()
        try:
            left = running.wait(PATIENCE) is None
        except subprocess.TimeoutExpired:
            left = True
        if left:
            running.kill()
        self.note_run(running, 'it did not end, so the rule stopped it')

    def all_over(self):
        while self.begun:
            running = self.begun.pop()
            if running.poll() is None:
                self.over(running)

    def note_run(self, running, said):
        start, root = getattr(running, 'since', (None, 'no known folder'))
        self.told.append('== %s\nin %s, from %s to %s, ended with %s\n%s' % (
            running.args, root, clock(start), clock(time.time()), running.returncode, said))

    def run(self, root, *words, **how):
        return self.end(self.begin(root, *words, **how))

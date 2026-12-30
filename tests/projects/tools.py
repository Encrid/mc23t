# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tools runs the commands of my_toolchain as a person does, each in a process
of its own.

A fault is 1 change of the text of a tool. It goes into a copy of all tools, so
the whole tool runs with it. The guard keeps such a copy in the folder of its
case.

Tools    The tools of this repository, or a copy of them.
changed  Changes 1 text of a copy. The tools of the repository never change.
stopped  Ends the rule with 2, since a rule with no tools proves nothing.
with_store
         One of the STORES of the rule, in place of the usual store.
start    Starts a command and gives the process. The rule can stop it, start it
         in another place, or give it more variables of the environment.
SHARED   The folders of the store that no command here changes. A link leads to
         them. The cache of zig is not one: a fault must not reach the real one.
"""
import dataclasses
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
CODE = Path('src') / 'code'
SHARED = ('archives', 'csharp_guidelines', 'dotnet', 'lavapipe', 'llvm', 'slangc', 'zig')


@dataclasses.dataclass(frozen=True)
class Said:
    status: int
    text: str

    def lines(self):
        return self.text.splitlines()


def stopped(why):
    print(why, flush=True)
    sys.exit(2)


def store_named(store, name):
    return store.with_name('%s_%s' % (store.name, name))


class Tools:
    def __init__(self, store, home=HERE):
        self.home, self.store = Path(home), Path(store)

    def copied(self, place):
        shutil.rmtree(place, ignore_errors=True)
        shutil.copytree(self.home / CODE, place / CODE, ignore=shutil.ignore_patterns('__pycache__'))
        for name in ('project.py', 'license', '.gitattributes', '.gitignore'):
            shutil.copy2(self.home / name, place / name)
        for name in ('.github', '.toolchain'):
            shutil.copytree(self.home / name, place / name)
        return Tools(self.store, place)

    def with_store(self, name):
        return Tools(store_named(self.store, name), self.home)

    def changed(self, path, old, new):
        file = self.home / CODE / path
        text = file.read_text(encoding='utf-8')
        if self.home == HERE or text.count(old) != 1:
            stopped('the change finds its text %d times in %s: %s' % (text.count(old), file, old))
        file.write_text(text.replace(old, new), encoding='utf-8', newline='\n')
        return self

    def start(self, root, *words, hook=(), errors=subprocess.STDOUT, place=None, more=None):
        env = {**os.environ, 'C23_ROOT': str(root), 'C23_STORE': str(self.store),
               'PYTHONPYCACHEPREFIX': str(self.store / 'python'), 'PYTHONUTF8': '1', 'PYTHONUNBUFFERED': '',
               'MC23T_LOCKS': str(self.store), 'MC23T_MACHINE': str(self.store), **(more or {})}
        argv = [sys.executable, *hook, str(self.home / CODE / 'commands.py'), *words]
        return subprocess.Popen(argv, cwd=place or root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=errors)

    def end(self, running):
        said = running.communicate()[0].decode('utf-8', 'replace').replace('\r\n', '\n')
        return Said(running.returncode, said)

    def run(self, root, *words, **how):
        return self.end(self.start(root, *words, **how))

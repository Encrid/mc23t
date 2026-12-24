# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import os
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import guard

WAITS = 8
OLD = ("'watch': watch.limited(timeout, stop)", "'watch': timer_of(timeout, stop)")
CUTS = {'timer': ('test', *OLD),
        'watcher-start': ('watch', 'begun.wait(START)', 'begun.wait()'),
        'watcher-quiet': ('watch', "            self.over('the thread of the time limits stopped:", "            print('quiet:"),
        'taken-all': ('watch', 'limit = self.late()\n', 'limit = self.late()\n                self.limits = []\n'),
        'console': ('signals', "with watch.starting('the screen of a console'):", 'if True:'),
        'console-end': ('signals', "with watch.starting('the end of a console'):", 'if True:'),
        'progress': ('rewrite', "with watch.starting('the progress of the trees'):", 'if True:'),
        'tree': ('rewrite', "with watch.starting('a tree'):", 'if True:'),
        'setting': ('test', 'watch.START = start_of(config)', 'pass'),
        'program-left': ('watch', 'for limit in [one for one in self.limits if one.program]:', 'for limit in []:'),
        'input': ('test', "with watch.starting('the input of a command'):", 'if True:'),
        'copy': ('test', "with watch.starting('a copy of a case'):", 'if True:'),
        'world': ('test', "with watch.starting('a world of a table'):", 'if True:'),
        'worker': ('test', "with watch.starting('a worker'):", 'if True:')}


def loaded(tools, cut):
    sys.path.insert(0, str(tools))
    texts = {name: (tools / (name + '.py')).read_text(encoding='utf-8') for name in ('watch', 'signals', 'rewrite', 'test')}
    if cut:
        name, old, new = CUTS[cut]
        if texts[name].count(old) != 1:
            print('the cut %s finds no text of %s.py to change' % (cut, name))
        texts[name] = texts[name].replace(old, new)
    made = {}
    for name, text in texts.items():
        module = types.ModuleType(name)
        module.__file__ = str(tools / (name + '.py'))
        sys.modules[name] = made[name] = module
        exec(compile(text, module.__file__, 'exec'), module.__dict__)
    made['watch'].START = 1
    made['test'].timer_of = timer_of
    return made


def timer_of(timeout, stop):
    timer = threading.Timer(timeout, stop)
    timer.start()
    return timer


def no_memory(*_):
    raise MemoryError


def lost(function, words, *_):
    return 1


class Program:
    def __init__(self, error=None):
        self.error = error

    def kill(self):
        if self.error:
            raise self.error
        os.write(1, b'the other command is ended\n')


def sleeper(test):
    return test.timed_start([sys.executable, '-c', 'print(1)'], '.', 60)


def early(made, scene):
    if scene == 'console-end':
        return made['signals'].Console([sys.executable, '-c', 'print(1)'], '.', None, False)
    return sleeper(made['test']) if scene == 'input' else None


def started_thread(made, scene):
    watch, test, rewrite = made['watch'], made['test'], made['rewrite']
    if scene == 'watcher':
        watch._thread = types.SimpleNamespace(start_new_thread=lost)
        return sleeper(test)
    if scene == 'error':
        programs = [Program(), Program(MemoryError('no memory'))]
        test.signals = types.SimpleNamespace(started=lambda *_: programs.pop(0))
        test.timed_start([], '.', 60)
        test.timed_start([], '.', 0.1)
        return time.sleep(60)
    if scene == 'two':
        programs = [Program(MemoryError('no memory')), Program()]
        test.signals = types.SimpleNamespace(started=lambda *_: programs.pop(0))
        test.timed_start([], '.', 0.2)
        test.timed_start([], '.', 0.3)
        return time.sleep(60)
    running = early(made, scene)
    if scene != 'timer':
        watch.limited(60, lambda: None)
    threading.Thread._bootstrap_inner = no_memory
    if scene == 'timer':
        return sleeper(test)
    if scene == 'console':
        return test.timed_start([sys.executable, '-c', 'print(1)'], '.', 60, None, {'ignore': ['interrupt']})
    if scene == 'console-end':
        return running.close()
    if scene == 'progress':
        return rewrite.dumping(1, rewrite.Told(1), 0, 1).__enter__()
    if scene == 'tree':
        rewrite.tree_key = lambda root, command, memo: 'key'
        rewrite.dumping = lambda *_: contextlib.nullcontext()
        return rewrite.dumps(Path('.'), [('source', 'command')], 1, Path('nowhere'), None)
    if scene == 'input':
        return test.ended(running, '')
    if scene == 'world':
        return test.spread(lambda at: at, 2)
    if scene == 'copy':
        return test.run_copies({}, {}, {}, 'g', 'w', {}, False, 2, False, None)
    limit = {'setting': {'thread_start': 2}, 'bad-setting': {'thread_start': 0}}.get(scene, {})
    return test.test({'test': limit}, {'root': '.'}, {}, [('g', [{'name': 'one'}])], False, False, 1)


def ends_late():
    time.sleep(WAITS)
    os.write(1, b'the start waits for ever\n')
    os._exit(3)


def scene_run(tools, scene, cut):
    sys.unraisablehook = lambda _: None
    made = loaded(tools, cut)
    threading.Thread(target=ends_late, daemon=True).start()
    sys.argv = ['test.py']
    try:
        started_thread(made, scene)
    except SystemExit as error:
        os.write(1, ('stopped: %s\n' % error).encode('utf-8'))
        os._exit(1)
    os.write(1, b'the thread started\n')
    os._exit(0)


def main():
    if sys.argv[1] == 'run':
        return scene_run(Path(sys.argv[2]), sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    tools = Path(sys.argv[1]) / '.toolchain' / 'tools'
    asked = [line.split() for line in sys.stdin]
    ran = [subprocess.Popen([sys.executable, __file__, 'run', str(tools)] + words, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True) for words in asked]
    for number, one in enumerate(ran, 1):
        said = one.communicate()[0].strip()
        print('row %d:\nended with %d\n%s\nrow %d done' % (number, one.returncode, said, number), flush=True)


if __name__ == '__main__':
    guard.guarded()
    main()

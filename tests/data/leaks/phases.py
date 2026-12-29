# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import subprocess
import sys
from pathlib import Path

# Runs the leaks pass of test.py with each phase made empty, and prints what the pass says.
# The input cut names the last phase in C23_PHASES_CUT, so the pass does not say it.
# The input outside does the same with no C23_TEST, as a run outside test.py, so the pass refuses it.
# With the word stops, the stand-in of the report stops the run, as a report with a fault does.
SHARED = str(Path(__file__).resolve().parent.parent / 'shared')
PASS = '''
import argparse
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[4])
import toolset
finder = toolset.Tools(sys.argv[1])
build, fail, leaks, rewrite, shared, test = map(finder.view, ('build', 'fail', 'leaks', 'rewrite', 'shared', 'test'))
case = Path(sys.argv[2])
values = {'root': str(case), 'build': str(case / 'build'), 'target': 'here', 'system': 'here'}
config = {'test': {}}
build.ready = lambda args, here=False: (config, values)
build.made = lambda config, values, tree=None, tests=True: []
leaks.counted_effects = lambda config, values: ({}, [])
fail.failing_calls = lambda config, values: {}
rewrite.each = lambda config, values, use, tests=False, mark=None: []
rewrite.new_tree = lambda values, run: case / 'tree'
rewrite.copy_area = lambda root, where, more=(): None
rewrite.settled = lambda values, run: None
test.groups_of = lambda config, values, folder: []
test.test = lambda *given, **named: []
test.workers_of = lambda args, config: 1
leaks.report_leaks = lambda *given, **named: shared.die('the report stops the run') if sys.argv[3] else None
test.tallied(argparse.Namespace(broken=False, toolchain=False, copies=None, rounds=None, branches=False, part=None,
                                group=None, k=None))
'''


def answer(root, home, words):
    home.mkdir(parents=True, exist_ok=True)
    env = {name: value for name, value in os.environ.items() if name != 'C23_PHASES_CUT'}
    if 'cut' in words or 'outside' in words:
        env['C23_PHASES_CUT'] = 'the report'
    if 'outside' in words:
        env.pop('C23_TEST', None)
    stops = 'stops' if 'stops' in words else ''
    done = subprocess.run([sys.executable, '-I', '-c', PASS, root, str(home), stops, SHARED], capture_output=True,
                          text=True, errors='replace', env=env)
    return (done.stdout + done.stderr).rstrip('\n')


def main():
    root, case = sys.argv[1], Path(sys.argv[2])
    for at, line in enumerate(sys.stdin, 1):
        print('row %d:' % at, flush=True)
        print(answer(root, case / str(at), line.split()), flush=True)
        print('row %d done' % at, flush=True)


if __name__ == '__main__':
    main()

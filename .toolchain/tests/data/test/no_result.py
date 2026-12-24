# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import guard

ENDS = {'shell': '143', 'signal': '-9', 'claimed': '143', 'false': '143', 'unclaimed': '143', 'case': '143', 'case-signal': '-9',
        'case-claimed': '143'}
# A crash: an access violation of Windows, or the signal SIGSEGV.
CRASH = '-1073741819' if os.name == 'nt' else '-11'
ENDS.update({'case-status': '139', 'case-calm': '1', 'case-three': '3',
             'case-panic': "(print('thread 7 panic: division by zero', flush=True), 3)[1]"})
ENDS.update(dict.fromkeys(('case-crash', 'case-stated', 'case-true', 'case-not', 'helper', 'helper-table', 'helper-stated'), CRASH))
PROGRAM = """import os, sys
for at, line in enumerate(sys.stdin, 1):
    print('row %%d:' %% at, flush=True)
    if line.strip() == 'end':
        code = %s
        os._exit(code) if code > 0 or os.name == 'nt' else os.kill(os.getpid(), -code)
    print('got ' + line.strip()[:1])
    print('row %%d done' %% at, flush=True)
    if line.strip() == 'c, then end':
        os._exit(%s)
"""
TABLE = """[[case]]
name = "the table"
run = ["{python}", "{root}/program.py"]
claims = { %s }
apart = true
rows = [
    { name = "the row a", in = "a", claims = { line = ["got a"] }, false = "%s" },
    { name = "the row b", in = "%s", claims = { line = ["got b"] }, false = "%s" },
    { name = "the row c", in = "%s", claims = { line = ["got c"] }, false = "x" },
]
"""
CASE = """[[case]]
name = "the case"
run = ["{python}", "{root}/program.py"]
stdin = "%s\\n"
claims = { status = %s }
false = { stdin = "end\\n" }
"""
TABLES = {'claimed': ('status = 143', 'x', 'end', 'x', 'c'), 'false': ('status = 0', 'a', 'b', 'end', 'c'),
          'unclaimed': ('lacks = ["nothing"]', 'x', 'b', 'x', 'c, then end')}
HELPED = '''[[case]]
name = "the case"
run = ["{python}", "-c", "print('row 1:', 'got', 'row 1 done', sep=chr(10))"]
helper = { run = ["{python}", "-c", "import os; print('ready', flush=True); input(); %s"], wait = "ready", stdin = "end\\n" }
claims = { status = 0 }
%s
'''
FALSE = 'false = { run = ["{python}", "-c", "print(1)"] }'
ROWS = 'rows = [{ name = "the row a", in = "a", claims = { line = ["got"] }, false = "x" }]'
BROKEN = ('false', 'case', 'case-signal', 'case-crash', 'case-stated', 'case-status', 'case-calm', 'case-three',
          'case-panic', 'helper-stated')
# On Windows, the status -9 is a number that a program can give, and no signal.
MINUS = (('code in KILLED or 128 - code in KILLED', 'code in KILLED'),
         ('128 - code in KILLED', '(128 - code) & 0xFFFFFFFF in KILLED'))
ENDED = ('has no result: the command ended with -9 (0xFFFFFFF7)', 'fails, as it must')
CUTS = {'no-result': ('why = why or no_result(claims[0], code, len(numbers), rows, order)', 'why = why or None'),
        'no-shell': ('(abnormal(code) or code in KILLED)', '(abnormal(code))'),
        'no-signal': ('(abnormal(code) or code in KILLED)', '(code in KILLED)'),
        'no-claim': ('in KILLED) or end_claimed(claims, code):', 'in KILLED) or False:'),
        'no-asked': ('return bool(asked) and holds(', 'return holds('),
        'case-kill': ('    if killed_by(code) and', '    if False and'),
        'case-shell': ('code in KILLED or 128 - code', '128 - code'),
        'case-minus': MINUS[os.name == 'nt'],
        'no-crash': ('    crash = crash_of(run)\n', '    crash = None\n'),
        'no-stated': ('if at == 0 and mine[CRASHES]:', 'if False:'),
        'each-stated': ('if at == 0 and mine[CRASHES]:', 'if mine[CRASHES]:'),
        'no-calm': ('            if not crashed(code, said):', '            if False:'),
        'main-only': ('zip(mine[RAN], claims, ends)', 'zip(mine[RAN][:1], claims, ends)'),
        'not-stated': (" and claim.get('status') != code\n", ' and not end_claimed(claim, code)\n'),
        'no-shells': ('code < 0 or code in SHELL_CRASHES or', 'code < 0 or'),
        'no-panic': ('or code == PANIC_EXIT and bool(PANIC.search(said))', 'or False'),
        'each-three': ('PANIC_EXIT and bool(PANIC.search(said))', 'PANIC_EXIT'),
        'no-table': ('why = why or (None if early else crash)', 'why = why or None'),
        'case-claim': (' and not end_claimed(claims[0], code):', ':'),
        'rows-told': ('            if killed else named', '            if False else named'),
        'no-world': ('    if not killed:', '    if True:'),
        'no-other': ('[one for one in named if not one[2].startswith(NONE)]', '[]')}


def cut_run(tools, cut, argv):
    path = tools / 'test.py'
    text = path.read_text(encoding='utf-8')
    if cut in CUTS:
        old, new = CUTS[cut]
        if text.count(old) != 1:
            print('the cut %s finds no text of test.py to change' % cut)
        text = text.replace(old, new)
    sys.path.insert(0, str(tools))
    sys.argv = [str(path)] + argv
    space = {'__name__': '__main__', '__file__': str(path)}
    exec(compile(text, str(path), 'exec'), space)


def project(folder, root, mode):
    (folder / '.toolchain').mkdir(parents=True)
    (folder / 'tests' / 'cases').mkdir(parents=True)
    own = root / '.toolchain' / 'tests' / 'data' / 'test' / 'project.toml'
    (folder / '.toolchain' / 'project.toml').write_bytes(own.read_bytes())
    (folder / 'program.py').write_text(PROGRAM % (ENDS[mode], ENDS[mode]), encoding='utf-8', newline='\n')
    table = TABLE % TABLES.get(mode, ('status = 0', 'x', 'end', 'x', 'c'))
    if mode.startswith('case'):
        table = CASE % (('end', '143') if mode == 'case-claimed' else ('a', '0'))
    if mode in ('case-stated', 'case-calm'):
        table = table.replace('stdin = "end\\n" }', 'stdin = "end\\n", crash = true }')
    if mode == 'case-not':
        table = CASE.replace('status = %s', 'status_not = 0, has = ["row 1:"]') % 'end'
    if mode == 'case-true':
        table = CASE.replace('status = %s', 'has = ["row 1:"]') % 'end'
    if mode.startswith('helper'):
        crash = 'os._exit(%s)' % CRASH if os.name == 'nt' else 'os.kill(os.getpid(), 11)'
        stated = 'false = { run = ["{python}", "-c", "import os; %s"], crash = true }' % crash
        table = HELPED % (crash, {'helper-table': ROWS, 'helper-stated': stated}.get(mode, FALSE))
    (folder / 'tests' / 'cases' / 'table.toml').write_text(table, encoding='utf-8', newline='\n')


def main():
    if sys.argv[1] == 'run':
        return cut_run(Path(sys.argv[2]), sys.argv[3], sys.argv[4:])
    guard.guarded(sys.argv[2])
    root, case, ran = Path(sys.argv[1]), Path(sys.argv[2]), []
    mode_of = []
    for number, line in enumerate(sys.stdin, 1):
        mode, cut = line.split()
        mode_of.append(mode)
        folder = case / ('project_%d' % number)
        project(folder, root, mode)
        ran.append(subprocess.Popen([sys.executable, __file__, 'run', str(root / '.toolchain' / 'tools'), cut, '--root',
                                     str(folder), '--out', str(folder / 'out')] + ['--break'] * (mode in BROKEN),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    for number, one in enumerate(ran, 1):
        lines = [text for text in one.communicate()[0].splitlines()
                 if text.startswith(('the table', 'the case', 'the row', 'table: ', 'the cut')) and ' took ' not in text]
        if mode_of[number - 1] == 'case-signal':
            good = 'the case, made false: ' + ENDED[os.name == 'nt'] in lines
            lines.append('the signal 9 is no result, and the status -9 of Windows is one: %s' % ('yes' if good else 'no'))
        crashes = [text.split(' ended with ')[0].replace('.exe', '') for text in lines if re.search(': (crashed|states a crash)', text)]
        lines += [re.sub(r'the program python[0-9.]*', 'the program python', text) for text in crashes]
        print('row %d:\nended with %d\n%s\nrow %d done' % (number, one.returncode, '\n'.join(lines), number), flush=True)


if __name__ == '__main__':
    main()

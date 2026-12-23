# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path

ENDS = {'shell': '143', 'signal': '-9', 'claimed': '143', 'false': '143', 'unclaimed': '143'}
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
TABLES = {'claimed': ('status = 143', 'x', 'end', 'x', 'c'), 'false': ('status = 0', 'a', 'b', 'end', 'c'),
          'unclaimed': ('lacks = ["nothing"]', 'x', 'b', 'x', 'c, then end')}
CUTS = {'no-result': ('why = why or no_result(claims[0], code, len(numbers), rows, order)', 'why = why or None'),
        'no-shell': ('abnormal(code) or code in KILLED', 'abnormal(code)'),
        'no-signal': ('abnormal(code) or code in KILLED', 'code in KILLED'),
        'no-claim': ("or asked and holds(asked, [], code, '', {}):", 'or False:'),
        'no-asked': ("or asked and holds(", 'or holds('),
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
    (folder / 'tests' / 'cases' / 'table.toml').write_text(table, encoding='utf-8', newline='\n')


def main():
    if sys.argv[1] == 'run':
        return cut_run(Path(sys.argv[2]), sys.argv[3], sys.argv[4:])
    root, case, ran = Path(sys.argv[1]), Path(sys.argv[2]), []
    for number, line in enumerate(sys.stdin, 1):
        mode, cut = line.split()
        folder = case / ('project_%d' % number)
        project(folder, root, mode)
        ran.append(subprocess.Popen([sys.executable, __file__, 'run', str(root / '.toolchain' / 'tools'), cut, '--root',
                                     str(folder), '--out', str(folder / 'out')] + ['--break'] * (mode == 'false'),
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    for number, one in enumerate(ran, 1):
        lines = [text for text in one.communicate()[0].splitlines()
                 if text.startswith(('the table', 'the row', 'table: ', 'the cut')) and ' took ' not in text]
        print('row %d:\nended with %d\n%s\nrow %d done' % (number, one.returncode, '\n'.join(lines), number), flush=True)


if __name__ == '__main__':
    main()

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import guard

MESSAGE = 'fix(sum): correct the sum’s part\n\nThe body.'
CUTS = {'no-body': ("'--format=%h%n%B'", "'--format=%h%n%s'"),
        'no-utf8': ("text=True, encoding='utf-8')", "text=True, encoding='latin-1')")}
RUN = '''import sys
sys.path.insert(0, sys.argv[1])
code = open(sys.argv[2], encoding='utf-8').read()
sys.argv = ['commits.py'] + sys.argv[3:]
exec(compile(code, 'commits.py', 'exec'), {'__name__': '__main__'})
'''


def main():
    root, case = Path(sys.argv[1]), Path(sys.argv[2])
    tools, repo = root / '.toolchain' / 'tools', case / 'repo'
    subprocess.run([sys.executable, str(root / '.toolchain' / 'tests' / 'data' / 'commits' / 'commit.py'), str(repo),
                    MESSAGE, '--', sys.executable, '-c', ''], check=True)
    source = (tools / 'commits.py').read_text(encoding='utf-8')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS:
            old, new = CUTS[mode]
            if old not in text:
                print('the cut %s finds no text of commits.py to change' % mode)
            text = text.replace(old, new)
        cut = case / ('%s.py' % mode)
        cut.write_text(text, encoding='utf-8')
        done = subprocess.run([sys.executable, '-c', RUN, str(tools), str(cut), '--root', str(repo)],
                              capture_output=True, text=True, encoding='utf-8', errors='backslashreplace')
        print((done.stdout + done.stderr).strip())
        print('status %d' % done.returncode)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[2])
    main()

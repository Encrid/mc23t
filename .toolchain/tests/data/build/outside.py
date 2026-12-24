# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
from pathlib import Path

# Each line of the input is a mode. The project has 1 artifact, whose step writes the level of the optimizer into
# shared.txt, which is in no {out}, and into its output. A release build with {out} one comes first, then a debug
# build with {out} two, then the first build again. The answer is the content of shared.txt after each build.
# always gives the kind the key always. wrong gives always a text.
# In the modes read and still, a second artifact reads the output of the first through {inputs}. The answer is what it
# read in a build with the word a, and then in a build with the word b. In still, the word stays a.
PROJECT = """[project]
name = "outside"
targets = [%s]

[kinds.shared]
output = "{name}.txt"
steps = [{ run = ["{python}", "share.py", "{output}", "{optimize}"] }]
%s
[[artifact]]
name = "made"
kind = "shared"
sources = ["word.txt"]
"""
READER = """
[kinds.reader]
output = "{name}.txt"
steps = [{ run = ["{python}", "read.py", "{output}", "{inputs}"] }]

[kinds.shared]
output = "{name}.txt"
always = true
steps = [{ copy = ["{sources}", "{output}"] }]

[[artifact]]
name = "made"
kind = "shared"
sources = ["word.txt"]

[[artifact]]
name = "seen"
kind = "reader"
sources = ["read.py"]
inputs = ["{out}/made.txt"]
"""
READ = """import sys
from pathlib import Path

Path(sys.argv[1]).write_bytes((Path(sys.argv[2].removeprefix('-I')) / 'made.txt').read_bytes())
"""
SHARE = """import sys
from pathlib import Path

for path in (sys.argv[1], 'shared.txt'):
    Path(path).write_text('-O2' if '-O2' in sys.argv else '-O0', encoding='utf-8')
"""


def built(root, project, out, more=()):
    done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'build.py'), '--root', str(project), '--out',
                           str(project / out), *more], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if done.returncode:
        print(done.stdout.decode('utf-8', 'replace'))


def read_twice(root, project, mode):
    (project / 'read.py').write_text(READ, encoding='utf-8')
    for word in ('a', 'b' if mode == 'read' else 'a'):
        (project / 'word.txt').write_text(word, encoding='utf-8')
        built(root, project, 'one')
        print('the reader got %s' % next((project / 'one').rglob('scratch/seen.txt')).read_text(encoding='utf-8'))


def share(root, project):
    (project / 'share.py').write_text(SHARE, encoding='utf-8')
    (project / 'word.txt').write_text('a', encoding='utf-8')
    for out, more in (('one', []), ('two', ['--debug']), ('one', [])):
        built(root, project, out, more)
        if (project / 'shared.txt').is_file():
            print('build %s: %s' % (out, (project / 'shared.txt').read_text(encoding='utf-8')))


def main():
    root, case = Path(sys.argv[1]), Path(sys.argv[2])
    targets = ', '.join('"%s"' % name for name in sys.argv[3:])
    for number, line in enumerate(sys.stdin, 1):
        project = case / ('p%d' % number)
        (project / '.toolchain').mkdir(parents=True)
        mode = line.strip()
        always = {'always': 'always = true\n', 'wrong': 'always = "false"\n'}.get(mode, '')
        text = PROJECT.split('[kinds')[0] % targets + READER if mode in ('read', 'still') else PROJECT % (targets, always)
        (project / '.toolchain' / 'project.toml').write_text(text, encoding='utf-8')
        print('row %d:' % number, flush=True)
        if mode in ('read', 'still'):
            read_twice(root, project, mode)
        else:
            share(root, project)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()

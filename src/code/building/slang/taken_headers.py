# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""taken_headers tells what Slang takes of the headers that it shares with a
different language.

lines_taken     Each file that a command reads, with the lines that stand in
                the branches it takes.
import_refusal  slangc joins the files of 1 command to 1 module, so 2 of
                them would see each other. It keeps an import apart. So 1
                process reads all headers, each as a module.
not_alone       slangc stops at the first import that it refuses. Then each
                header gets its own process, so each fault has a name. Each
                command counts, since it can set a macro.
"""
import re
import subprocess
import tempfile
from pathlib import Path

from building.slang.taken_branches import shader_reads
from core.report import die
from core.settings import tools_table

REFUSED = re.compile(r'error\[\w+\]: ([^\n]*)\n --> (.+?):(\d+):\d+')


def lines_taken(args, config):
    reads = shader_reads(args, config)
    found = {path: set() for path in reads.files}
    for number in reads.taken:
        found[reads.branches[number].path].update(reads.branches[number].lines)
    return found


def import_refusal(root, folder, words, headers):
    for number, path in enumerate(headers):
        (folder / ('c23_header_%d.slang' % number)).write_text('#include "%s"\n' % (root / path).as_posix(),
                                                           encoding='utf-8')
    first = folder / 'c23_headers.slang'
    first.write_text(''.join('import c23_header_%d;\n' % number for number in range(len(headers))), encoding='utf-8')
    done = subprocess.run([*words, '-no-codegen', first.as_posix()], cwd=root, capture_output=True)
    return done.stderr.decode('utf-8', 'replace') if done.returncode else ''


def not_alone(root, reads):
    build, faults = root / tools_table()['build']['folder'], {}
    for words, headers in reads.headers.items():
        with tempfile.TemporaryDirectory(dir=build) as name:
            folder, own = Path(name).resolve(), [word for word in words if not word.startswith(reads.copied)]
            every = import_refusal(root, folder, own, sorted(headers))
            found = {path: import_refusal(root, folder, own, [path]) for path in sorted(headers)} if every else {}
        if every and not any(found.values()):
            die('slangc refuses the headers %s, but none of them alone:\n%s' % (' '.join(sorted(headers)), every))
        faults = {path: lone_fault(root, path, said) for path, said in found.items() if said} | faults
    return list(faults.values())


def lone_fault(root, path, said):
    first = REFUSED.search(said)
    what = '%s:%s: %s' % (first[2].replace(root.as_posix() + '/', ''), first[3], first[1]) if first else said.strip()
    return '%s:1: H1 this header does not compile alone in Slang: %s' % (path, what)

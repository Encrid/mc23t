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
refusals        slangc stops at the first import that it refuses. Then each
                half of the headers gets its own process, until each fault has
                the name of 1 header.
not_alone       Each command counts, since it can set a macro.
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


def refusals(root, folder, words, headers):
    said = import_refusal(root, folder, words, headers)
    if not said or len(headers) == 1:
        return {headers[0]: said} if said else {}
    half = len(headers) // 2
    found = {**refusals(root, folder, words, headers[:half]), **refusals(root, folder, words, headers[half:])}
    return found or die('slangc refuses the headers %s, but no part of them alone:\n%s' % (' '.join(headers), said))


def not_alone(root, reads):
    build, faults = root / tools_table()['build']['folder'], {}
    for words, headers in reads.headers.items():
        own = reads.own_words(words)

        def ask(left, own=own):
            with tempfile.TemporaryDirectory(dir=build) as name:
                found = refusals(root, Path(name).resolve(), own, left)
            return {path: lone_fault(root, path, found[path]) if path in found else '' for path in left}
        faults = reads.kept.answers('alone', own, headers, ask) | {path: said for path, said in faults.items() if said}
    reads.kept.said()
    return [said for said in faults.values() if said]


def lone_fault(root, path, said):
    first = REFUSED.search(said)
    what = '%s:%s: %s' % (first[2].replace(root.as_posix() + '/', ''), first[3], first[1]) if first else said.strip()
    return '%s:1: H1 this header does not compile alone in Slang: %s' % (path, what)

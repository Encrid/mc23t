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
from core.own_writes import text_written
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
        text_written(folder / ('mtc_header_%d.slang' % number), '#include "%s"\n' % (root / path).as_posix())
    first = folder / 'mtc_headers.slang'
    text_written(first, ''.join('import mtc_header_%d;\n' % number for number in range(len(headers))))
    done = subprocess.run([*words, '-no-codegen', first.as_posix()], cwd=root, capture_output=True)
    return done.stderr.decode('utf-8', 'replace') if done.returncode else ''


def refusals(root, folder, words, headers):
    left, found, refused = [headers], {}, []
    while left:
        part = left.pop()
        said, half = import_refusal(root, folder, words, part), len(part) // 2
        if said and half:
            refused.append((part, said))
            left += [part[half:], part[:half]]
        elif said:
            found[part[0]] = said
    for part, said in reversed(refused):
        if found.keys().isdisjoint(part):
            die('slangc refuses the headers %s, but no part of them alone:\n%s' % (' '.join(part), said))
    return found


def not_alone(root, reads):
    build, faults = root / tools_table()['build']['folder'], {}
    for words, headers in reads.headers.items():
        own = reads.own_words(words)

        def ask(left, own=own):
            with tempfile.TemporaryDirectory(dir=build) as name:
                found = refusals(root, Path(name).resolve(), own, left)
            return {path: lone_fault(root, path, found[path]) if path in found else '' for path in left}
        faults = reads.kept.answers('alone', own, headers, ask) | {path: said for path, said in faults.items() if said}
    reads.kept.count_told()
    return [said for said in faults.values() if said]


def lone_fault(root, path, said):
    first = REFUSED.search(said)
    what = '%s:%s: %s' % (first[2].replace(root.as_posix() + '/', ''), first[3], first[1]) if first else said.strip()
    return '%s:1: H1 this header does not compile alone in Slang: %s' % (path, what)

# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import rules

TOOL, CHECK, LICENSE = '.toolchain/tools/license.py', '.toolchain/tools/check.py', 'LICENSES/AGPL-3.0-only.txt'
CUTS = {'no-license': (TOOL, "found.append('%s is not there' % LICENSE)", 'pass'),
        'any-text': (TOOL, '!= PUBLISHED', 'is None'),
        'no-reserved': (TOOL, '        if reserved:', '        if False:'),
        'one-case': (TOOL, ', re.I)', ')'),
        'one-line': (TOOL, r'rights\s+reserved', 'rights +reserved'),
        'one-space': (TOOL, r'All\s+rights', 'All rights'),
        'last-line': (TOOL, 'reserved.start()', 'reserved.end()'),
        'reads-licences': (TOOL, "path.startswith(('LICENSES/', 'third_party/'))", "path.startswith('third_party/')"),
        'reads-sources': (TOOL, "path.startswith(('LICENSES/', 'third_party/'))", "path.startswith('LICENSES/')"),
        'reads-bytes': (TOOL, " or b'\\0' in raw[:4096]", ''),
        'any-byte': (TOOL, 'raw[:4096]', 'raw'),
        'no-notice': (TOOL, 'if notice not in files]', 'if False]'),
        'file-is-source': (TOOL, " and path.count('/') > 1", ''),
        'no-agreement': (TOOL, "if 'cla.md' not in files:", 'if False:'),
        'agreement-unnamed': (TOOL, "['cla.md'] + notices", 'notices'),
        'notice-unnamed': (TOOL, "['cla.md'] + notices", "['cla.md']"),
        'bare-name': (TOOL, "if '`%s`' % name not in readme", 'if name not in readme'),
        'turned': (TOOL, 'for path in sorted(files)', 'for path in sorted(files, reverse=True)'),
        'tests-too': (TOOL, 'set(ours(root))', 'set(ours(root, ()))'),
        'not-in-check': (CHECK, "'public_names', 'license',", "'public_names',")}
SOURCES = ('zlib', 'sqlite', 'wamr')
PLACES = ('src/a.c', 'docs/a.md', 'include/a.h', '.toolchain/b.txt', 'LICENSES/other.txt', 'tests/a.c')
SAID = ('All rights %s', 'all rights %s', 'ALL  RIGHTS %s', 'All\nrights %s', 'All rights\n%s', 'All rights \t\n\n%s')
UNSAID = ('All right %s', 'Allrights %s', 'All rights are %s', 'the rights %s')
TEXT = (Path(sys.argv[1]) / LICENSE).read_bytes()


def file_of(draw, path, reached):
    # The text of a file, and the line of its first claim of all rights, or 0.
    lines, first = ['line %d\n' % one for one in range(next(draw) % 4)], 0
    word = rules.pick(draw, ('reserved', 'Reserved', 'reserved.'))
    if next(draw) % 2:
        said = rules.pick(draw, SAID)
        first = len(lines) + 1
        reached += ['a claim on %d lines' % (said.count('\n') + 1)] 
        reached += ['a claim with more space between its words'] * (said[3:4] != ' ' or said[3:5] == '  ')
        lines += [said % word + '\n'] + ['All rights %s\n' % word] * (next(draw) % 2)
    else:
        lines.append(rules.pick(draw, UNSAID) % word + '\n')
        reached.append('a text that is no claim')
    data = ''.join(lines).encode('utf-8')
    kind = next(draw) % 5
    if kind == 0:
        data = data + b'\0'
        reached += ['a claim in a file of bytes'] * bool(first)
        return data, 0
    if kind == 1:
        reached += ['a claim in a text with a late byte 0'] * bool(first)
        return data + b'x' * 4096 + b'\0', first
    return data, first


def project(draw, number):
    files, faults, reached, notices = {}, [], [], []
    state = rules.pick(draw, ('there', 'there', 'there', 'gone', 'changed', 'short'))
    reached.append('a licence that is %s' % state)
    if state == 'gone':
        faults.append('%s is not there' % LICENSE)
    else:
        files[LICENSE] = {'there': TEXT, 'changed': TEXT.replace(b'GNU', b'GMU', 1), 'short': TEXT[:-1]}[state]
        faults += ['%s is not the published text of the licence' % LICENSE] * (state != 'there')
    claimed = {}
    for path in PLACES:
        if next(draw) % 2:
            files[path], claimed[path] = file_of(draw, path, reached)
    for source in SOURCES:
        if next(draw) % 2:
            files['third_party/%s/a.c' % source], claimed['third_party/%s/a.c' % source] = file_of(draw, source, reached)
            notices.append('third_party/%s/license' % source)
            if next(draw) % 2:
                files[notices[-1]] = 'The licence.\n'
    if next(draw) % 2:
        files['third_party/readme.md'] = 'The sources.\n'
        reached.append('a file of third_party in no source')
    for path in sorted(path for path in claimed if claimed[path]):
        outside = path.startswith(('LICENSES/', 'third_party/', 'tests/'))
        reached.append('a claim of %s' % path.split('/')[0] if outside else 'a claim of the project')
        faults += [] if outside else ['%s:%d: says that all rights are reserved' % (path, claimed[path])]
    lost = [one for one in sorted(notices) if one not in files]
    faults += ['%s is not there' % one for one in lost]
    reached += ['a source with no notice'] * bool(lost)
    if next(draw) % 4:
        files['cla.md'] = 'The agreement.\n'
    else:
        faults.append('cla.md is not there')
        reached.append('no agreement')
    readme = next(draw) % 6
    named = {one: rules.pick(draw, ('`%s`', '`%s`', '`%s`', '%s', '')) for one in ['cla.md'] + sorted(notices)}
    files.update({'readme.md': ''.join('See ' + (how % one if how else 'it') + '.\n' for one, how in named.items())}
                 if readme else {})
    for one, how in named.items():
        if how != '`%s`' or not readme:
            faults.append('readme.md does not name %s' % one)
            kind = 'the agreement' if one == 'cla.md' else 'a notice'
            reached.append('%s in %s' % (kind, 'no readme' if not readme else 'a readme with no code span' if how else
                                         'a readme that does not name it'))
    count = sum(not path.startswith('tests/') for path in files)
    reached.append('a project with %s' % ('faults' if faults else 'no fault'))
    return files, checks.reported(faults, count), reached


if __name__ == '__main__':
    checks.main('license', project, CUTS)

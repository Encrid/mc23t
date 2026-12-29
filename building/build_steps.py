# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import json
import shutil
import sys
from pathlib import Path

from building.sanitizers import sanitized
from building.step_inputs import leb, rooted, searched, wrote
from core.report import die, known
from core.tool_commands import run
from core.variables import UNSET, expand, expanded, located


def run_in(step, values):
    folder = located(step['cwd'], values)
    if not folder.is_dir():
        die('%s is not there, and a step of %s runs in it' % (folder.as_posix(), values['name']))
    run(sanitized(expanded(step['run'], rooted(values)), values), folder)


def do(step, values, unstamped):
    root = Path(values['root'])
    if 'run' in step and 'cwd' in step:
        run_in(step, values)
    elif 'run' in step:
        run(sanitized(expanded(step['run'], values), values), values['root'])
    if 'section' in step and not unstamped:
        name = step['section'].encode('utf-8')
        content = leb(len(name)) + name + expand(step['text'], values).encode('utf-8')
        with open(values['output'], 'ab') as f:
            f.write(b'\0' + leb(len(content)) + content)
    if 'contains' in step and expand(step['contains'],
                                     values).encode('utf-8') not in Path(values['output']).read_bytes():
        die('%s does not hold %r' % (values['output'], expand(step['contains'], values)))
    if 'copy' in step:
        shutil.copyfile(*[root / path for path in expanded(step['copy'], values)])
    if 'rename' in step:
        shutil.move(*[root / path for path in expanded(step['rename'], values)])


def build_one(spec, paths_of_spec):
    held = json.loads(Path(spec).read_text(encoding='utf-8'))
    kind, mine = held['kind'], held['values']
    UNSET.update(held['unset'])
    sys.stdout = open(mine['work'] + '.said', 'w', encoding='utf-8')
    count = len(mine['sources']) if 'each' in kind else 0
    linked = 0 if paths_of_spec[-2] == 'unlinked' else len(mine['link']) + len(mine['archives'])
    folders = paths_of_spec[count + linked:count + linked + held['inputs']]
    joined = paths_of_spec[count:count + linked]
    mine.update(objects=paths_of_spec[:count], link=joined[:len(mine['link'])], archives=joined[len(mine['link']):],
                output=paths_of_spec[-1],
                inputs=searched(folders))
    for step in kind[paths_of_spec[-2]]:
        do(known(step, 'step', held['kind_name']), mine, held['unstamped'])
    if paths_of_spec[-2] == 'steps':
        wrote(mine['name'], mine['output'])

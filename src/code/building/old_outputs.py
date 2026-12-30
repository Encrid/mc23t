# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""old_outputs removes a file that a build made before and that no artifact makes
now. Else a person who copies the folder of the deliverable gets the old file,
and a case can pass with it.

output_names  Each file that an artifact of the project can make in {out}.
forget_old    Knows the files by a list of the last run, so it removes no file
              that a different program put there. Each part has a list of its
              own, and a build of 1 part leaves the files of the others.
"""
import json
from itertools import chain
from pathlib import Path

from building.project_parts import artifacts
from building.step_inputs import output_of
from core.variables import expanded


def output_names(config, values):
    found, out = [], Path(values['out'])
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        found += [output] + [output.parent / Path(file).name for file in expanded(artifact.get('beside', []), mine)]
    return [path.relative_to(out).as_posix() for path in found]


def forget_old(values, place, now, every):
    record = Path(values['out']) / 'obj' / ('%s_files.json' % place)
    old = json.loads(record.read_text(encoding='utf-8')) if record.is_file() else {}
    lists = {**{name: files for name, files in old.items() if name in every}, **now}
    for name in set(chain(*old.values())) - set(chain(*lists.values())):
        (Path(values[place]) / name).unlink(missing_ok=True)
        print('removed %s: no artifact makes it now' % name)
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps(lists, sort_keys=True), encoding='utf-8', newline='\n')

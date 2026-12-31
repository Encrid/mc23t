# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""made_headers gives a drawn project a header that its build makes.

with_made     It changes the text of the header, so its program is old then.
started_made  It gives the project the 2 artifacts: the header, and a program
              that includes it.
"""
from projects.toml_text import toml_text

DATA = 'data/made.h'


def with_made(draw, project):
    kept = tuple(row for row in project.more if row[0] != DATA)
    return project.changed(more=(*kept, (DATA, '#pragma once\n\n#define MADE %d\n' % (1 + draw.below(9999)))))


def started_made(draw, project):
    name = draw.word()
    return with_made(draw, project.changed(more=(
        ('src/%s/%s.c' % (name, name), '#include "%s_made.h"\n\nint main(void)\n{\n    return (MADE);\n}\n' % name),
        ('.toolchain/config/made.toml', toml_text({'artifact': [
            {'name': name + '_made.h', 'kind': 'file', 'sources': [DATA]},
            {'name': name, 'kind': 'program', 'sources': ['src/%s/%s.c' % (name, name)], 'include': ['{out}'],
             'inputs': ['{out}/%s_made.h' % name]}]})))))

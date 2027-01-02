# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""data_model gives the checks of the data 1 model of the code of C and C++.

The code of both languages is in 1 model, since a function of one can take the
memory that the other one frees.

data_checked  Runs a check on the model: faults gives a type or a function, the
              place in its file and the text.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from syntax.c import code_model as of_c

READS = ((CODE,), ('c', 'cxx'))


def data_checked(faults):
    args = arguments(*OF_BUILD)
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root = Path(values['root'])
    code = code_of(args, config, values, 'data')
    models = of_c.join_models(part for trees in code.found.values() for part in trees)
    placed = [(one['path'] if isinstance(one, dict) else one.path, at, text) for model in models
              for one, at, text in faults(root, *model)]
    found = {'%s:%d: %s' % (path, of_c.line_in(root, path, at), of_c.OWNER.sub('', text)) for path, at, text in placed}
    return report(sorted(found) + code.said(), len(code.seen))

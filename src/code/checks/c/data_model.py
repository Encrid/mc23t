# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""data_model gives the checks of the data 1 model of the code of C and C++.

The code of both languages is in 1 model, since a function of one can take the
memory that the other one frees.

MARK          A model stays on the disk. The code that made it is in its name.
data_checked  Runs a check on the model: faults gives a type or a function, the
              place in its file and the text.
"""
import hashlib
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from syntax.c import allocators, code_model as of_c, expressions
from syntax.cxx import code_model as of_cxx

LANGUAGES = {'c': of_c, 'cxx': of_cxx}
READS = ((CODE,), tuple(LANGUAGES))
MARK = hashlib.sha256(b''.join(Path(one.__file__).read_bytes() for one in (
    of_c, of_cxx, allocators, expressions))).hexdigest()[:16]


def data_checked(faults):
    args = arguments()
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root = Path(values['root'])
    code = code_of(args, config, values, {language: reader.model_of for language, reader in LANGUAGES.items()}, MARK)
    model = of_c.join_models(part for trees in code.found.values() for part in trees)
    placed = [(one['path'] if isinstance(one, dict) else one.path, at, text) for one, at, text in faults(root, *model)]
    found = {'%s:%d: %s' % (path, of_c.line_in(root, path, at), text) for path, at, text in placed}
    return report(sorted(found) + code.said(), len(code.seen))

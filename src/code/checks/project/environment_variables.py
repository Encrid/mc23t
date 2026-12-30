# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""environment_variables checks that no test reads a variable of the environment.

Such an input is in no case, so the result depends on the machine.

C_READS   Each function that reads one, whatever its argument is, since a
          program can compute the name.
PY_READS  A copy of all variables for a child is no read.
"""
import re

from core.arguments import arguments
from core.files import ours
from core.report import report

C_READS = re.compile(r'\b(?:secure_getenv|_?w?getenv(?:_s)?|_?w?dupenv_s|GetEnvironment(?:Variable|Strings)[AW]?'
                     r'|ExpandEnvironmentStrings[AW]?|_{0,2}w?environ)\b')
PY_READS = re.compile(r'\b(?:getenvb?\b|environb?\s*(?:\.\s*(?:get|setdefault|pop)\b|\[[^\]]*\](?!\s*=(?!=))))'
                      r'|\bin\s+(?:os\.)?environb?\b')
CSHARP_READS = re.compile(r'\b(?:GetEnvironmentVariables?|ExpandEnvironmentVariables)\b')
KINDS = {'.c': C_READS, '.h': C_READS, '.py': PY_READS, '.cs': CSHARP_READS}


def reads_of(path, text):
    kind = KINDS.get(path[path.rfind('.'):])
    return [(text.count('\n', 0, m.start()) + 1, ' '.join(m.group().split())) for m in kind.finditer(text)] if kind \
        else []


def main():
    root = arguments().root
    texts = [(path, (root / path).read_text(encoding='utf-8')) for path in ours(root, ())
             if path.startswith('tests/') and path.endswith(tuple(KINDS))]
    report(['%s:%d: a test reads the environment: %s' % (path, line, what) for path, text in texts
            for line, what in reads_of(path, text)], len(texts))

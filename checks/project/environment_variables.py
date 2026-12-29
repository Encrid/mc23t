# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import tomllib

from core import check_exceptions
from core.arguments import arguments
from core.files import ours
from core.report import die, report
from core.settings import config_of

C_READS = re.compile(r'\b(?:secure_getenv|_?w?getenv(?:_s)?|_?w?dupenv_s|GetEnvironment(?:Variable|Strings)[AW]?'
                     r'|ExpandEnvironmentStrings[AW]?|_{0,2}w?environ)\b')
PY_READS = re.compile(r'\b(?:getenvb?\b|environb?\s*(?:\.\s*(?:get|setdefault|pop)\b|\[[^\]]*\](?!\s*=(?!=))))'
                      r'|\bin\s+(?:os\.)?environb?\b')
KINDS = {'.c': C_READS, '.h': C_READS, '.py': PY_READS}


def reads_of(path, text):
    kind = KINDS.get(path[path.rfind('.'):])
    return [(text.count('\n', 0, m.start()) + 1, ' '.join(m.group().split())) for m in kind.finditer(text)] if kind \
        else []


def row_marks(text):
    names = []
    for line in str(text).splitlines():
        words, at = line.split(), 0
        while at + 1 < len(words) and words[at].startswith('+'):
            if words[at] == '+env':
                names.append(words[at + 1].split('=', 1)[0])
            at += 2
    return names


def case_sets(path, text):
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        die('%s: %s' % (path, error))
    found = [('[test] env', name) for name in data.get('test', {}).get('env', {})]
    for number, case in enumerate(data.get('case', []), 1):
        where = 'the case %s' % case.get('name', number)
        false = case.get('false') if isinstance(case.get('false'), dict) else {}
        said = [one.get('stdin', '') for one in (case, false, case.get('helper', {}), false.get('helper', {}))]
        said += [step.get('type', '') for step in case.get('script', []) + false.get('script', [])]
        said += [row.get(key, '') for row in case.get('rows', []) for key in ('in', 'false')]
        named = [*case.get('env', {}), *false.get('env', {}), *(name for one in said for name in row_marks(one))]
        found += [(where, name) for name in dict.fromkeys(named)]
    return found


def excused(listed, path, name=None):
    found = False
    for entry in listed:
        if check_exceptions.is_path(entry, path) and (name in entry.get('sets', []) if name else 'sets' not in entry):
            found = check_exceptions.used(entry)
            entry.setdefault('met', set()).add(name)
    return found


def unset(listed):
    return ["%s: no case of '%s' sets %s" % (entry['place'], entry['path'], name)
            for entry in listed for name in entry.get('sets', []) if entry['hits'] and name not in entry['met']]


def main():
    root = arguments().root
    settings = config_of(root)
    listed, wrong = check_exceptions.listed(check_exceptions.entries_of(settings, 'environment_variables', root),
                                            'environment_variables')
    cases = settings.get('test', {}).get('cases', 'tests/cases').rstrip('/') + '/'
    paths = ours(root, ())
    texts = [(path, (root / path).read_text(encoding='utf-8')) for path in paths
             if path.startswith('tests/') and path.endswith(tuple(KINDS))]
    stated = [(path, (root / path).read_text(encoding='utf-8')) for path in paths if path.endswith('.toml')
              and path.startswith((cases, '.toolchain/project.toml', '.toolchain/config/'))]
    found = ['%s:%d: a test reads the environment: %s' % (path, line, what) for path, text in texts
             for line, what in reads_of(path, text) if not excused(listed, path)]
    found += ['%s: %s sets %s of the environment' % (path, where, name) for path, text in stated
              for where, name in case_sets(path, text) if not excused(listed, path, name)]
    report(found + wrong + unset(listed) + check_exceptions.stale(listed), len(texts) + len(stated))

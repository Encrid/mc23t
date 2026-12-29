# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import subprocess
import tomllib

from core.arguments import arguments
from core.files import files, ignored
from core.git import repository
from core.report import die, report
from core.settings import config_of

EXEMPT = 'tests/shared/env_exempt.toml'
C_NAMES = r'secure_getenv|_?w?getenv_s|_?w?getenv|_w?dupenv_s|GetEnvironment(?:Variable|Strings)[AW]?'
C_READS = re.compile(r'\b(?:(?:%s)\b(?:\s*\(\s*L?"([^"]*)"(?=\s*[,)]))?'
                     r'|(?:_{0,2}w?environ|ExpandEnvironmentStrings[AW]?)\b)' % C_NAMES)
C_IN_PY = re.compile(r'\b(?:%s)\s*\(\s*L?"([^"]*)"(?=\s*[,)])' % C_NAMES)
C_MAIN_ENV = re.compile(r'\bw?main\s*\([^)]*,[^)]*,[^)]*\)')
QUOTED = r'b?[\'"]([^\'"]*)[\'"]'
ENV = r'(?:\bos\.|(?<![\w.]))environb?'
PY_READS = [re.compile(r'(?:%s\.(?:get|setdefault|pop)|\bos\.getenvb?|(?<![\w.])getenvb?)\s*\(\s*'
                       r'(?:%s(?=\s*[,)]))?' % (ENV, QUOTED)),
            re.compile(r'%s\s*\[\s*(?:%s(?=\s*\])|[^\]]*)\s*\](?!\s*=(?!=))' % (ENV, QUOTED)),
            re.compile(r'%s\s+(?:not\s+)?in\s+%s\b' % (QUOTED, ENV))]
SOURCES = ['tests/**/*.c', 'tests/**/*.h']
READERS = ['tests/**/*.py']
CASES = ['.toolchain/project.toml', '.toolchain/config/**/*.toml']


def tracked_names(root):
    if not repository(root):
        return None
    done = subprocess.run(['git', 'ls-files', '-z'], cwd=root, capture_output=True)
    if done.returncode:
        die('git ls-files: %s' % done.stderr.decode('utf-8', 'replace').strip())
    return set(done.stdout.decode('utf-8').split('\0'))


def tracked_texts(root, patterns, listed):
    skipped = ignored(root)
    return [(name, (root / name).read_text(encoding='utf-8')) for name in files(root, patterns)
            if (listed is None or name in listed) and not name.endswith('.local.toml')
            and not name.startswith(skipped)]


def numbered_lines(texts):
    return [('%s:%d' % (name, number), line) for name, text in texts
            for number, line in enumerate(text.splitlines(), 1)]


def c_reads(texts):
    lines = numbered_lines(texts)
    found = [(at, hit.group(1)) for at, line in lines for hit in C_READS.finditer(line)]
    return list(dict.fromkeys(found + [(at, None) for at, line in lines if C_MAIN_ENV.search(line)]))


def py_reads(texts):
    lines = numbered_lines(texts)
    found = [(at, hit.group(1)) for at, line in lines for hit in C_IN_PY.finditer(line)]
    found += [(at, hit.group(1)) for at, line in lines for one in PY_READS for hit in one.finditer(line)]
    return list(dict.fromkeys(found))


def row_marks(text):
    names = []
    for line in str(text).splitlines():
        words, at = line.split(), 0
        while at + 1 < len(words) and words[at].startswith('+'):
            if words[at] == '+env':
                names.append(words[at + 1].split('=', 1)[0])
            at += 2
    return names


def case_sets(texts):
    found = []
    for name, text in texts:
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            die('%s: %s' % (name, error))
        found += [('%s: [test] env' % name, key) for key in data.get('test', {}).get('env', {})]
        for number, case in enumerate(data.get('case', []), 1):
            where = '%s: the case %s' % (name, case.get('name', number))
            false = case.get('false') if isinstance(case.get('false'), dict) else {}
            found += [('%s, env' % where, key) for key in case.get('env', {})]
            found += [('%s, the env of false' % where, key) for key in false.get('env', {})]
            said = [one.get('stdin', '') for one in (case, false, case.get('helper', {}), false.get('helper', {}))]
            said += [step.get('type', '') for step in case.get('script', []) + false.get('script', [])]
            said += [row.get(key, '') for row in case.get('rows', []) for key in ('in', 'false')]
            found += [('%s, a word +env' % where, key) for one in said for key in row_marks(one)]
    return found


def list_entries(exempt, where):
    found, kept = [], {'name': {}, 'file': {}, 'set': {}}
    for kind in ('read', 'set'):
        for entry in exempt.get(kind, []):
            label = entry.get('name') or (entry.get('file') if kind == 'read' else None)
            slot = 'set' if kind == 'set' else 'name' if entry.get('name') else 'file'
            if not label or (kind == 'read' and 'name' in entry and 'file' in entry):
                found.append('%s: an entry of [[%s]] must name 1 %s' % (where, kind,
                                                                      'variable or file' if kind == 'read'
                                                                      else 'variable'))
                continue
            if not str(entry.get('why', '')).strip():
                found.append('%s: the exempt %s gives no why' % (where, label))
            if label in kept[slot]:
                found.append('%s: the exempt %s is there 2 times' % (where, label))
            kept[slot][label] = True
    return found, kept


def read_faults(reads, where, kept):
    found = ['%s: a read of %s, and %s does not exempt it' % (at, name or 'a computed name', where)
             for at, name in reads if name not in kept['name'] and (name or at.rsplit(':', 1)[0] not in kept['file'])]
    used = {name for _, name in reads if name} | {at.rsplit(':', 1)[0] for at, name in reads if not name}
    return found + ['%s: nothing uses the exempt %s' % (where, name)
                    for name in list(kept['name']) + list(kept['file']) if name not in used]


def faults(groups, where, exempt):
    found = ['%s: a test source reads the environment: %s' % (at, name or 'a computed name')
             for at, name in c_reads(groups['sources'])]
    more, kept = list_entries(exempt, where)
    code = [one for one in groups['readers'] if not one[0].endswith('.py')]
    reads = c_reads(code) + py_reads([one for one in groups['readers'] if one not in code])
    sets = case_sets(groups['cases'])
    found += more + read_faults(reads, where, kept)
    found += ['%s: a case sets %s, and %s does not exempt it' % (at, name, where)
              for at, name in sets if name not in kept['set']]
    return found + ['%s: nothing sets the exempt %s' % (where, name) for name in kept['set']
                    if name not in {one for _, one in sets}]


def list_of(root, where):
    path = root / where
    try:
        return tomllib.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    except tomllib.TOMLDecodeError as error:
        die('%s: %s' % (where, error))


def main():
    root = arguments().root
    settings = config_of(root)
    check = settings.get('check', {})
    where = check.get('env_exempt', EXEMPT)
    cases = settings.get('test', {}).get('cases', 'tests/cases').rstrip('/')
    listed = tracked_names(root)
    groups = {'sources': tracked_texts(root, SOURCES, listed),
              'readers': tracked_texts(root, check.get('env_readers', READERS), listed),
              'cases': tracked_texts(root, [cases + '/**/*.toml'] + CASES, listed)}
    lost = ['[check] env_readers names no file: %s' % one for one in check.get('env_readers', [])
            if not tracked_texts(root, [one], listed)]
    report(lost + faults(groups, where, list_of(root, where)), sum(len(texts) for texts in groups.values()))

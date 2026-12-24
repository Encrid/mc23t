# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import collections
import contextlib
import io
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
OWN = '.toolchain/env_exempt.toml'
WHERE = 'tests/shared/env_exempt.toml'
STDIN = "for one in (case, false, case.get('helper', {}), false.get('helper', {}))]"
SCRIPT = "for step in case.get('script', []) + false.get('script', [])]"
MARKS = "while at + 1 < len(words) and words[at].startswith('+'):"
NAMED = 'L?"([^"]*)"(?=\\s*[,)]))?'
CUTS = {'no-secure': ("r'secure_getenv|", "r'"),
        'no-getenv': ('|_?w?getenv|', '|_?wgetenv|'),
        'no-wide': ('|_?w?getenv|', '|_?getenv|'),
        'no-getenv-s': ('|_?w?getenv_s|', '|'),
        'no-dupenv': ('|_w?dupenv_s|', '|_wdupenv_s|'),
        'no-wdupenv': ('|_w?dupenv_s|', '|_dupenv_s|'),
        'no-winapi': ('|GetEnvironment(?:Variable|Strings)', '|GetEnvironment(?:Strings)'),
        'no-strings': ('|GetEnvironment(?:Variable|Strings)', '|GetEnvironment(?:Variable)'),
        'no-aw': ("Strings)[AW]?'", "Strings)'"),
        'no-c-lead': ("C_READS = re.compile(r'\\b(?:", "C_READS = re.compile(r'(?:"),
        'no-c-bound': ('(?:%s)\\b(?:\\s*\\(', '(?:%s)(?:\\s*\\('),
        'no-space': ('(?:%s)\\b(?:\\s*\\(\\s*', '(?:%s)\\b(?:\\('),
        'no-wide-name': (NAMED, NAMED[2:]),
        'no-name-end': (NAMED, 'L?"([^"]*)")?'),
        'no-environ': ('|(?:_{0,2}w?environ|', '|(?:_{0,2}w?environX|'),
        'no-under-environ': ('_{0,2}w?environ|', 'w?environ|'),
        'no-wenviron': ('_{0,2}w?environ|', '_{0,2}environ|'),
        'no-expand': ('|ExpandEnvironmentStrings[AW]?)', ')'),
        'no-envp': ("C_MAIN_ENV = re.compile(r'\\bw?main", "C_MAIN_ENV = re.compile(r'\\bw?mainX"),
        'no-wmain': ("C_MAIN_ENV = re.compile(r'\\bw?main", "C_MAIN_ENV = re.compile(r'\\bmain"),
        'no-main-bound': ("C_MAIN_ENV = re.compile(r'\\bw?main", "C_MAIN_ENV = re.compile(r'w?main"),
        'no-c-dedupe': ('return list(dict.fromkeys(found + [(at, None)', 'return list((found + [(at, None)'),
        'no-c-in-py': ('found = [(at, hit.group(1)) for at, line in lines for hit in C_IN_PY.finditer(line)]',
                       'found = []'),
        'no-c-in-py-wide': ('C_IN_PY = re.compile(r\'\\b(?:%s)\\s*\\(\\s*L?"',
                            'C_IN_PY = re.compile(r\'\\b(?:%s)\\s*\\(\\s*"'),
        'no-py-dedupe': ('    return list(dict.fromkeys(found))', '    return found'),
        'no-py-get': ('%s\\.(?:get|setdefault|pop)', '%s\\.(?:setdefault|pop)'),
        'no-py-setdefault': ('%s\\.(?:get|setdefault|pop)', '%s\\.(?:get|pop)'),
        'no-py-pop': ('%s\\.(?:get|setdefault|pop)', '%s\\.(?:get|setdefault)'),
        'no-py-getenv': ('|\\bos\\.getenvb?|', '|'),
        'no-bare-getenv': ('|(?<![\\w.])getenvb?)', ')'),
        'no-py-index': ("            re.compile(r'%s\\s*\\[", "            re.compile(r'%sX\\s*\\["),
        'no-py-in': ("re.compile(r'%s\\s+(?:not\\s+)?in", "re.compile(r'%s\\s+(?:not\\s+)?inX"),
        'no-py-not-in': ('\\s+(?:not\\s+)?in\\s+', '\\s+in\\s+'),
        'no-bare-environ': ("ENV = r'(?:\\bos\\.|(?<![\\w.]))environb?'", "ENV = r'(?:\\bos\\.)environb?'"),
        'no-environb': ("ENV = r'(?:\\bos\\.|(?<![\\w.]))environb?'", "ENV = r'(?:\\bos\\.|(?<![\\w.]))environ'"),
        'no-py-bound': ("ENV = r'(?:\\bos\\.|", "ENV = r'(?:os\\.|"),
        'no-bytes-name': ("QUOTED = r'b?[", "QUOTED = r'["),
        'py-name-end': ("r'(?:%s(?=\\s*[,)]))?'", "r'(?:%s)?'"),
        'set-is-read': ("\\](?!\\s*=(?!=))'", "\\]'"),
        'compare-is-set': ("\\](?!\\s*=(?!=))'", "\\](?!\\s*=)'"),
        'no-sources': ("for at, name in c_reads(groups['sources'])]", 'for at, name in []]'),
        'no-drivers': ("scope_faults(py_reads(groups['drivers'])", 'scope_faults(([])'),
        'no-runtime': ("scope_faults(c_reads(groups['runtime']) + ", 'scope_faults('),
        'no-tools': (" + py_reads(groups['tools'])", ''),
        'no-own-cases': ("case_sets(groups['own_cases'])", '[]'),
        'no-cases': ("case_sets(groups['cases'])", '[]'),
        'no-name-exempt': ("for at, name in reads if name not in kept['name'] and",
                           'for at, name in reads if True and'),
        'no-stray': ("for at, name in reads if name not in kept['name'] and", 'for at, name in reads if False and'),
        'no-file-exempt': ("(name or at.rsplit(':', 1)[0] not in kept['file'])", 'True'),
        'no-set-exempt': ("for at, name in sets if name not in kept['set']]", 'for at, name in sets]'),
        'no-unused-read': ('              if name not in used]', '              if False]'),
        'no-unused-set': ('              if whole and name not in {one for _, one in sets}]', '              if False]'),
        'own-tests': ('if whole and name not in {one', 'if name not in {one'),
        'no-own-tests': ("any(name.startswith(OWN_TESTS) for name, _ in groups['own_cases'])", 'False'),
        'no-why': ("            if not str(entry.get('why', '')).strip():", '            if False:'),
        'no-strip': ("            if not str(entry.get('why', '')).strip():",
                     "            if not str(entry.get('why', '')):"),
        'no-twice': ('            if label in kept[slot]:', '            if False:'),
        'no-nothing': ("            if not label or (kind == 'read'", "            if False or (kind == 'read'"),
        'no-both': ("(kind == 'read' and 'name' in entry and 'file' in entry)", 'False'),
        'no-also': ('for name in kept[slot] if name in own_kept[slot]]', 'for name in kept[slot] if False]'),
        'no-case-env': ("found += [('%s, env' % where, key) for key in case.get('env', {})]", 'found += []'),
        'no-false-env': ("found += [('%s, the env of false' % where, key) for key in false.get('env', {})]",
                         'found += []'),
        'no-test-env': ("found += [('%s: [test] env' % name, key) for key in data.get('test', {}).get('env', {})]",
                        'found += []'),
        'no-rows': ("said += [row.get(key, '') for row in case.get('rows', []) for key in ('in', 'false')]",
                    'said += []'),
        'no-stdin': (STDIN, STDIN.replace('(case, ', '(')),
        'no-false-stdin': (STDIN, STDIN.replace('case, false, ', 'case, ')),
        'no-helper-stdin': (STDIN, STDIN.replace("case.get('helper', {}), ", '')),
        'no-false-helper': (STDIN, STDIN.replace(", false.get('helper', {})", '')),
        'no-script': (SCRIPT, SCRIPT.replace("case.get('script', []) + ", '')),
        'no-false-script': (SCRIPT, SCRIPT.replace(" + false.get('script', [])", '')),
        'first-mark': ('            at += 2\n', '            at += len(words)\n'),
        'mark-needs-more': (MARKS, MARKS.replace('at + 1', 'at + 2')),
        'marks-anywhere': (MARKS, 'while at + 1 < len(words):'),
        'untracked': ('(listed is None or name in listed)', 'True'),
        'with-local': (" and not name.endswith('.local.toml')", ''),
        'with-ignored': ('\n            and not name.startswith(skipped)', ''),
        'git-only': ('    if not repository(root):\n', '    if False:\n'),
        'no-list-stop': ("    except tomllib.TOMLDecodeError as error:\n        die('%s: %s' % (where, error))",
                         '    except tomllib.TOMLDecodeError as error:\n        return {}'),
        'main-no-where': ("get('env_exempt', EXEMPT)", 'get(EXEMPT, EXEMPT)'),
        'main-no-cases': ("get('cases', 'tests/cases')", "get('tests/cases', 'tests/cases')"),
        'main-no-own-list': ('(OWN, list_of(root, OWN))', '(OWN, {})'),
        'main-no-h': ("SOURCES = ['tests/**/*.c', 'tests/**/*.h']", "SOURCES = ['tests/**/*.c']"),
        'main-no-drivers': ("DRIVERS = ['tests/**/*.py']", 'DRIVERS = []'),
        'main-no-runtime': ("RUNTIME = ['.toolchain/runtime/**/*']", 'RUNTIME = []'),
        'main-no-tools': ("TOOLS = ['.toolchain/tools/**/*.py']", 'TOOLS = []'),
        'main-no-toolchain': ("OWN_CASES = ['.toolchain/toolchain.toml', ", 'OWN_CASES = ['),
        'main-no-config': ("'.toolchain/config/**/*.toml', ", ''),
        'main-no-own-cases': (", '.toolchain/tests/cases/**/*.toml']", ']'),
        'main-no-project': ("CASES = ['.toolchain/project.toml']", 'CASES = []'),
        'main-count': ('sum(len(texts) for texts in groups.values())', 'len(groups)')}
C_FORMS = {'src-get': ('v = getenv("%s");', 'named'), 'src-secure': ('v = secure_getenv("%s");', 'named'),
           'src-wide': ('v = _wgetenv(L"%s");', 'named'), 'src-getenv-s': ('getenv_s(&n, b, 9, "%s");', 'computed'),
           'src-dupenv': ('_dupenv_s(&v, &n, "%s");', 'computed'),
           'src-wdupenv': ('_wdupenv_s(&w, &n, L"%s");', 'computed'),
           'src-win': ('GetEnvironmentVariableA("%s", b, 9);', 'named'),
           'src-win-wide': ('GetEnvironmentVariableW(L"%s", b, 9);', 'named'),
           'src-strings': ('e = GetEnvironmentStringsW(); /* %s */', 'computed'),
           'src-expand': ('ExpandEnvironmentStringsA("<%s>", b, 9);', 'computed'),
           'src-environ': ('char **e = environ; /* %s */', 'computed'),
           'src-uenviron': ('char **e = _environ; /* %s */', 'computed'),
           'src-uuenviron': ('char **e = __environ; /* %s */', 'computed'),
           'src-wenviron': ('wchar_t **e = _wenviron; /* %s */', 'computed'),
           'src-envp': ('int main(int c, char **v, char **e) /* %s */', 'computed'),
           'src-wmain': ('int wmain(int c, wchar_t **v, wchar_t **e) /* %s */', 'computed'),
           'src-spaced': ('v = getenv ( "%s" );', 'named'), 'src-concat': ('v = getenv("%s" "_2");', 'computed'),
           'src-twice': ('v = getenv("%s"); w = getenv("%s");', 'named'),
           'src-environ-envp': ('int main(int c, char **v, char **e) { return environ == 0; } /* %s */', 'computed'),
           'src-decoy': ('v = mygetenv("%s"); w = getenvelope("%s"); int main(int c, char **v); amain(a, b, c); '
                         'x = myenviron;', 'decoy')}
PY_FORMS = {'py-get': ("v = os.environ.get('%s')", 'named'), 'py-getenv': ("v = os.getenv('%s', 'd')", 'named'),
            'py-double': ('v = os.getenv("%s")', 'named'), 'py-index': ("v = os.environ['%s']", 'named'),
            'py-bytes': ("v = os.environb[b'%s']", 'named'),
            'py-setdefault': ("v = os.environ.setdefault('%s', 'd')", 'named'),
            'py-pop': ("os.environ.pop('%s', None)", 'named'), 'py-in': ("ok = '%s' in os.environ", 'named'),
            'py-not-in': ("ok = '%s' not in os.environ", 'named'), 'py-bare': ("v = environ.get('%s')", 'named'),
            'py-bare-index': ("v = environ['%s']", 'named'), 'py-bare-getenv': ("v = getenv('%s')", 'named'),
            'py-computed': ('v = os.environ[name] or os.environ.get(name)  # %s', 'computed'),
            'py-name-end': ("v = os.environ.get('%s' + 'X')", 'computed'),
            'py-set': ("os.environ['%s'] = 'v'", 'none'), 'py-set-tight': ("os.environ['%s']='v'", 'none'),
            'py-compare': ("ok = os.environ['%s'] == 'v'", 'named'),
            'py-c': ("TEXT = 'char *v = getenv(\"%s\");'", 'named'),
            'py-c-wide': ("TEXT = 'wchar_t *v = _wgetenv(L\"%s\");'", 'named'),
            'py-decoy': ("v = xos.environ['%s']; w = os.environment; mygetenv('%s'); d = dict(os.environ)", 'decoy')}
SLOTS = ('case-env', 'false-env', 'test-env', 'row-in', 'row-false', 'stdin', 'false-stdin', 'helper-stdin',
         'false-helper-stdin', 'script', 'false-script', 'mark-later', 'mark-end', 'mark-decoy')
ENTRIES = ('unused-read', 'unused-file', 'unused-set', 'no-why', 'blank-why', 'twice', 'nothing', 'both', 'also')
SCOPED = tuple('%s %s-%s' % (scope, kind, how) for scope in ('own', 'test') for kind in ('read', 'file', 'set')
               for how in ('exempt', 'stray'))
LISTING = ('tracked', 'untracked', 'local', 'ignored', 'folder', 'main', 'main-clean', 'bad-list')
KINDS = tuple(C_FORMS) + tuple(PY_FORMS) + SLOTS + ENTRIES + SCOPED + ('bare', 'bare-idle') + LISTING
NAMES = ('HOME', 'PATH', 'C23_A', 'C23_B', 'TMP', 'LANG', 'X_Y', 'Q')
PROJECT = '[project]\nname = "p"\ntargets = ["x86_64-linux-gnu"]\n\n'
LISTED = {}
CLEAN = ('tests/a.c', 'tests/b.h', 'tests/d.py', '.toolchain/runtime/r.h', '.toolchain/tools/t.py',
         '.toolchain/toolchain.toml', '.toolchain/config/x.toml', '.toolchain/tests/cases/c.toml', 'checks/c.toml')
WHYS = ('', '  ', 'a reason', 'a reason', 'a reason', 'a reason', 'a reason', 'a reason')


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


class Project:
    def __init__(self, draw, forced=None, where=WHERE, cases='tests/cases'):
        self.draw, self.forced, self.where, self.cases = draw, forced, where, cases
        self.reach, self.want = collections.Counter(), []
        self.groups = {name: [] for name in ('sources', 'drivers', 'runtime', 'tools', 'own_cases', 'cases')}
        self.reads = {'own': set(), 'test': set()}
        self.sets = {'own': [], 'test': []}
        self.lists = {'own': {'read': [], 'set': []}, 'test': {'read': [], 'set': []}}
        self.kept = {'own': {'name': {}, 'file': {}, 'set': {}}, 'test': {'name': {}, 'file': {}, 'set': {}}}

    def pick(self, items):
        if self.forced in items:
            return self.forced
        return items[next(self.draw) % len(items)]

    def chance(self, kind, one_in):
        return self.forced == kind or next(self.draw) % one_in == 0

    def list_of(self, scope):
        return OWN if scope == 'own' else self.where

    def lines(self, path, forms, scope):
        lines = []
        for number in range(1, 2 + next(self.draw) % 4):
            form, name = self.pick(list(forms)), NAMES[next(self.draw) % len(NAMES)]
            template, said = forms[form]
            lines.append(template.replace('%s', name))
            self.reach[form] += 1
            at, read = '%s:%d' % (path, number), None if said == 'computed' else name
            if said in ('decoy', 'none'):
                continue
            if scope:
                self.reads[scope].add((at, read))
            else:
                self.want.append('%s: a test source reads the environment: %s' % (at, read or 'a computed name'))
        return path, '\n'.join(lines) + '\n'

    def slot(self, case, slot, name, where):
        mark = {'mark-later': '+refuse a=1 +env %s=1 w', 'mark-end': '+env %s=1',
                'mark-decoy': 'w x +env %s=1'}.get(slot, '+env %s=1 w') % name
        if slot == 'case-env':
            return case + 'env = { %s = "1" }\n' % name, where + ', env'
        if slot == 'false-env':
            return case + 'false = { env = { %s = false } }\n' % name, where + ', the env of false'
        if slot in ('row-in', 'mark-later', 'mark-end', 'mark-decoy'):
            case += 'rows = [ { name = "r", in = "%s", claims = {}, false = "w" } ]\n' % mark
            return case, None if slot == 'mark-decoy' else where + ', a word +env'
        steps = {'row-false': 'rows = [ { name = "r", in = "w", claims = {}, false = "%s" } ]\n',
                 'stdin': 'stdin = "w\\n%s\\n"\n', 'false-stdin': 'false = { stdin = "%s" }\n',
                 'helper-stdin': 'helper = { run = ["y"], stdin = "%s" }\n',
                 'false-helper-stdin': 'false = { helper = { run = ["y"], stdin = "%s" } }\n',
                 'script': '[[case.script]]\ntype = "%s"\n',
                 'false-script': 'false = { script = [ { type = "%s" } ] }\n'}
        return case + steps[slot] % mark, where + ', a word +env'

    def case_file(self, path, scope):
        cases, tested = [], {}
        for number in range(1 + next(self.draw) % 3):
            slot, name, label = self.pick(SLOTS), NAMES[next(self.draw) % len(NAMES)], 'k%d' % number
            case, place = '[[case]]\nname = "%s"\nrun = ["x"]\n' % label, None
            if slot == 'test-env':
                place = None if name in tested else path + ': [test] env'
                tested[name] = True
            else:
                case, place = self.slot(case, slot, name, '%s: the case %s' % (path, label))
            self.reach[slot] += 1
            if place:
                self.sets[scope].append((place, name))
            cases.append(case)
        head = '[test]\nenv = { %s }\n' % ', '.join('%s = "1"' % one for one in tested) if tested else ''
        return path, head + ''.join(cases)

    def entry(self, scope, kind, key, label):
        why = {'no-why': '', 'blank-why': '  '}.get(self.forced, WHYS[next(self.draw) % len(WHYS)])
        if not why.strip():
            self.reach['blank-why' if why else 'no-why'] += 1
            self.want.append('%s: the exempt %s gives no why' % (self.list_of(scope), label))
        slot = 'set' if kind == 'set' else key
        if label in self.kept[scope][slot]:
            self.reach['twice'] += 1
            self.want.append('%s: the exempt %s is there 2 times' % (self.list_of(scope), label))
        self.kept[scope][slot][label] = True
        self.lists[scope][kind].append({key: label, 'why': why})

    def exempt(self, scope):
        reads, where = self.reads[scope], self.list_of(scope)
        for name in sorted({name for _, name in reads if name}):
            if next(self.draw) % 2:
                self.entry(scope, 'read', 'name', name)
        for path in sorted({at.rsplit(':', 1)[0] for at, name in reads if not name}):
            if next(self.draw) % 2:
                self.entry(scope, 'read', 'file', path)
        for name in sorted({name for _, name in self.sets[scope]}):
            if next(self.draw) % 2:
                self.entry(scope, 'set', 'name', name)
        for kind, key, label, reach in (('read', 'name', 'UNUSED_R', 'unused-read'),
                                        ('read', 'file', 'nowhere.py', 'unused-file'),
                                        ('set', 'name', 'UNUSED_S', 'unused-set')):
            if self.chance(reach, 3):
                self.reach[reach] += 1
                self.entry(scope, kind, key, label)
        if self.chance('twice', 5):
            kind, key, label = (('read', 'name', 'TWICE_R'), ('set', 'name', 'TWICE_S'))[next(self.draw) % 2]
            self.entry(scope, kind, key, label)
            self.entry(scope, kind, key, label)
        own = [(('set', 'name') if slot == 'set' else ('read', slot)) + (label,)
               for slot, labels in self.kept['own'].items() for label in labels]
        if scope == 'test' and own and self.chance('also', 4):
            self.entry(scope, *own[next(self.draw) % len(own)])
        if self.chance('nothing', 4):
            kind = ('read', 'set')[next(self.draw) % 2]
            self.lists[scope][kind].append({'why': 'w'} if kind == 'read' else {'file': 'a.py', 'why': 'w'})
            self.reach['nothing'] += 1
            self.want.append('%s: an entry of [[%s]] must name 1 %s' % (where, kind, 'variable or file'
                                                                      if kind == 'read' else 'variable'))
        if self.chance('both', 6):
            self.lists[scope]['read'].append({'name': 'B', 'file': 'b.py', 'why': 'w'})
            self.reach['both'] += 1
            self.want.append('%s: an entry of [[read]] must name 1 variable or file' % where)

    def judged(self, scope):
        where, kept, reads = self.list_of(scope), self.kept[scope], self.reads[scope]
        who = 'the toolchain' if scope == 'own' else 'a test'
        for at, name in sorted(reads, key=str):
            exempt = name in kept['name'] if name else at.rsplit(':', 1)[0] in kept['file']
            self.reach['%s %s-%s' % (scope, 'read' if name else 'file', 'exempt' if exempt else 'stray')] += 1
            if not exempt:
                self.want.append('%s: %s reads %s, and %s does not exempt it' % (at, who, name or 'a computed name',
                                                                               where))
        names = {name for _, name in reads if name}
        paths = {at.rsplit(':', 1)[0] for at, name in reads if not name}
        self.want += ['%s: nothing uses the exempt %s' % (where, one) for one in kept['name'] if one not in names]
        self.want += ['%s: nothing uses the exempt %s' % (where, one) for one in kept['file'] if one not in paths]
        for place, name in self.sets[scope]:
            exempt = name in kept['set']
            self.reach['%s set-%s' % (scope, 'exempt' if exempt else 'stray')] += 1
            if not exempt:
                self.want.append('%s: a case sets %s, and %s does not exempt it' % (place, name, where))
        sets = {name for _, name in self.sets[scope]}
        idle = [one for one in kept['set'] if one not in sets]
        self.reach['bare-idle'] += scope == 'own' and not self.whole and bool(idle)
        if scope == 'test' or self.whole:
            self.want += ['%s: nothing sets the exempt %s' % (where, one) for one in idle]

    def made(self):
        bare = self.chance('bare', 4)
        self.whole = not bare
        self.reach['bare'] += bare
        for index in range(1 + next(self.draw) % 2):
            self.groups['sources'].append(self.lines('tests/s%d.c' % index, C_FORMS, None))
            self.groups['drivers'].append(self.lines('tests/d%d.py' % index, PY_FORMS, 'test'))
            self.groups['runtime'].append(self.lines('.toolchain/runtime/r%d.h' % index, C_FORMS, 'own'))
            self.groups['tools'].append(self.lines('.toolchain/tools/t%d.py' % index, PY_FORMS, 'own'))
            place = 'config' if bare else 'tests/cases'
            self.groups['own_cases'].append(self.case_file('.toolchain/%s/c%d.toml' % (place, index), 'own'))
            self.groups['cases'].append(self.case_file('%s/c%d.toml' % (self.cases, index), 'test'))
        for scope in ('own', 'test'):
            self.exempt(scope)
        for scope in ('own', 'test'):
            self.judged(scope)
        for slot, labels in self.kept['test'].items():
            for label in labels:
                if label in self.kept['own'][slot]:
                    self.reach['also'] += 1
                    self.want.append('%s: the exempt %s is also in %s' % (self.where, label, OWN))
        return self


def differ(want, got, label):
    lost = collections.Counter(want) - collections.Counter(got)
    more = collections.Counter(got) - collections.Counter(want)
    return ['%s: no fault %s' % (label, one) for one in sorted(lost)] + \
        ['%s: a fault that must not be there: %s' % (label, one) for one in sorted(more)]


def compared(module, project, label):
    try:
        got = digests.gave(module.faults(project.groups, ((OWN, project.lists['own']),
                                                          (project.where, project.lists['test']))))
    except (Exception, SystemExit) as error:
        return ['%s: the scan stops: %s: %s' % (label, type(error).__name__, error)]
    return differ(project.want, got, label)


def git(folder, *args):
    subprocess.run(['git', '-C', str(folder)] + list(args), check=True, capture_output=True)


def written(folder, name, text):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def toml_of(entries):
    return ''.join('[[%s]]\n%s\n' % (kind, ''.join('%s = "%s"\n' % pair for pair in entry.items()))
                   for kind in ('read', 'set') for entry in entries[kind])


def listing_made(work):
    tree, plain, reach = work / 'tree', work / 'plain', collections.Counter()
    for folder in (tree, plain):
        shutil.rmtree(folder, ignore_errors=True)
        written(folder, 'tests/kept.c', 'v = getenv("KEPT");\n')
        written(folder, 'tests/cases/set.local.toml', '[test]\nenv = { LOCAL = "1" }\n')
        written(folder, 'tests/skip/i.c', 'v = getenv("SKIP");\n')
        written(folder, '.toolchain/project.toml', PROJECT + '[check]\nignore = ["tests/skip"]\n')
        reach.update(['local', 'ignored'])
    git(tree, 'init', '-q', '--template=')
    written(tree, 'tests/gone.c', 'v = getenv("GONE");\n')
    git(tree, 'add', 'tests/kept.c', 'tests/gone.c', 'tests/cases/set.local.toml', 'tests/skip/i.c')
    (tree / 'tests' / 'gone.c').unlink()
    written(tree, 'tests/loose.c', 'v = getenv("LOOSE");\n')
    reach.update(['tracked'] * 3 + ['untracked', 'folder'])
    return tree, plain, reach


def main_made(work):
    folder, bad = work / 'main', work / 'bad'
    for one in (folder, bad):
        shutil.rmtree(one, ignore_errors=True)
    project = Project(drawn(77), where='cfg/list.toml', cases='checks').made()
    for group in project.groups.values():
        for name, text in group:
            written(folder, name, text)
    written(folder, OWN, toml_of(project.lists['own']))
    written(folder, project.where, toml_of(project.lists['test']))
    written(folder, '.toolchain/project.toml',
            PROJECT + '[check]\nenv_exempt = "cfg/list.toml"\n\n[test]\ncases = "checks"\n')
    for name in ('.toolchain/tests/data/d.py', 'tests/notes.txt', 'docs/a.c'):
        written(folder, name, 'v = getenv("OUT")\n')
    written(folder, 'tests/cases/c.toml', '[test]\nenv = { OUT = "1" }\n')
    written(bad, OWN, '[[read]\n')
    clean = work / 'clean'
    shutil.rmtree(clean, ignore_errors=True)
    for name in CLEAN:
        written(clean, name, 'int x;\n' if name.endswith(('.c', '.h', '.py')) else '')
    written(clean, '.toolchain/project.toml', PROJECT + '[test]\ncases = "checks"\n')
    for name in ('.toolchain/tests/data/d.py', 'tests/notes.txt', 'tests/cases/c.toml'):
        written(clean, name, 'v = getenv("OUT")\n' if not name.endswith('.toml') else 'env = { OUT = "1" }\n')
    runs = [('main', folder, project.want, 0), ('main-clean', clean, [], len(CLEAN) + 1)]
    return runs, bad


def ran(module, root):
    saved, sys.argv = sys.argv, ['environment.py', '--root', str(root)]
    with contextlib.redirect_stdout(io.StringIO()) as said:
        try:
            module.main()
            status = 0
        except SystemExit as error:
            status = error.code
        except Exception as error:
            status = '%s: %s' % (type(error).__name__, error)
    sys.argv = saved
    return said.getvalue().splitlines(), status


def main_faults(module, made, reach):
    runs, bad = made
    found = []
    for label, folder, want, count in runs:
        lines, status = ran(module, folder)
        reach[label] += 1
        tail = ['faults: %d' % len(want)] if want else ['no fault in %d files' % count]
        found += differ(want, lines[:-1], label)
        if lines[-1:] != tail or status != (1 if want else 0):
            found.append('%s: ends with %s and status %s, not %s' % (label, lines[-1:], status, tail))
    lines, status = ran(module, bad)
    reach['bad-list'] += 1
    if not str(status).startswith('environment.py: %s: ' % OWN) or lines:
        found.append('a list that is no TOML ends with %s and status %s' % (lines[-1:], status))
    return found


def listing_faults(module, tree, plain):
    found = []
    for label, root in (('tracked', tree), ('folder', plain)):
        try:
            got = [name for name, _ in module.tracked_texts(root, ['tests/**/*.c', 'tests/cases/**/*.toml'],
                                                            module.tracked_names(root))]
        except (Exception, SystemExit) as error:
            got = ['a stop: %s: %s' % (type(error).__name__, error)]
        if got != ['tests/kept.c']:
            found.append('the listing of %s gives %s, not tests/kept.c' % (label, got))
    return found


def scanned(module, seeds, reach, stop):
    failed, given = 0, []
    digests.fresh()
    for seed in seeds:
        draw, lines = drawn(seed), []
        for number in range(12):
            project = Project(draw).made()
            digests.seen(project.groups, project.lists)
            reach.update(project.reach)
            lines += compared(module, project, 'project %d' % number)
        given.append(digests.taken())
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the scan: %s' % (seed, line))
        if lines and stop:
            break
    print(digests.line_of(given))
    return failed


def listed(text, module, tree, plain):
    segment = text[text.index('def tracked_names('):text.index('def numbered_lines(')]
    if segment not in LISTED:
        LISTED[segment] = listing_faults(module, tree, plain)
    return LISTED[segment]


def checked(text, tools, seeds, fixtures, stop):
    space = {'__name__': 'environment', '__file__': str(tools / 'environment.py')}
    exec(compile(text, str(tools / 'environment.py'), 'exec'), space)
    module = type(sys)('environment')
    module.__dict__.update(space)
    (tree, plain, reach), made = fixtures
    reach = collections.Counter(reach)
    failed, forced = scanned(module, seeds, reach, stop), 0
    for number, kind in enumerate(tuple(C_FORMS) + tuple(PY_FORMS) + SLOTS + ENTRIES):
        if (failed or forced) and stop:
            break
        project = Project(drawn(1000 + number), kind).made()
        reach.update(project.reach)
        for line in compared(module, project, 'forced %s' % kind):
            forced += 1
            print('seed %d: the forced inputs: %s' % (1000 + number, line))
    fixed = [] if (failed or forced) and stop else listed(text, module, tree, plain) + main_faults(module, made, reach)
    for line in fixed:
        forced += 1
        print('the fixed inputs: %s' % line)
    for kind in KINDS:
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the forced inputs: %d faults' % forced)
    print('the scan: %d seeds, %d fail' % (len(seeds), failed))


def main():
    root, seeds_file, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    source, said = (tools / 'environment.py').read_text(encoding='utf-8'), {}
    fixtures = (listing_made(work), main_made(work))
    __import__('shared')
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        for cut in CUTS if mode == 'kept' else [mode] if mode in CUTS else []:
            if source.count(CUTS[cut][0]) != 1:
                print('the cut %s finds no text of environment.py to change' % cut)
        if mode in CUTS:
            text = text.replace(*CUTS[mode])
        if text not in said:
            with contextlib.redirect_stdout(io.StringIO()) as kept:
                try:
                    checked(text, tools, seeds, fixtures, mode != 'kept')
                except (Exception, SystemExit) as error:
                    print('the rule stops: %s: %s' % (type(error).__name__, error))
            said[text] = kept.getvalue()
        print(said[text], end='')
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()

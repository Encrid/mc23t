# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import os
import re
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import guard

# The branches that --branches leaves out because of a cut: cuts.py and branches.py. The program writes a project with
# 2 headers of variables and 1 source, and reads the tree of clang for its shipped build and for its test build. No
# case reaches a branch, so the report gives each branch that is not left out.
# Each condition of the source has a name of its own, a parameter or a cut, so a line of the answer is
# <name> <side>: reported, or: left out.
# Each line of the input names a mode. kept runs the tools as they are, none names no file of cuts, and missing names
# a file that is not there. Each other mode cuts 1 part of the text of a tool: CUTS.
CUT = '#ifdef TEST_BUILD\nextern bool %s;\n#else\nconstexpr bool %s = %s;\n#endif\n'
NAMED = '#pragma once\n' + ''.join(CUT % (name, name, value) for name, value in (
    ('CUT_ALONE', 'false'), ('CUT_BESIDE', 'false'), ('CUT_BODY', 'false'), ('CUT_FIRST', 'false'),
    ('CUT_ENTERED', 'false'), ('CUT_RETURN', 'false'), ('CUT_ON', 'true'), ('CUT_MORE', 'false'))) + \
    'extern bool CUT_LIKE;\nconstexpr bool FIXED = false;\n' + '''
static inline int inner(bool given)
{
    bool CUT_LOCAL = given;

    if (CUT_LOCAL)
        return 1;
    return 0;
}
''' + CUT % ('CUT_LOCAL', 'CUT_LOCAL', 'false')
OTHER = '#pragma once\n' + CUT % ('CUT_ELSEWHERE', 'CUT_ELSEWHERE', 'false')
SOURCE = '''#include "named.h"
#include "other.h"
int one(bool beside, bool body, bool other, bool first);
int one(bool beside, bool body, bool other, bool first)
{
    int found = 0;

    if (CUT_ALONE)
        found = 1;
    if (beside && !CUT_BESIDE)
        found = 2;
    if (CUT_LIKE)
        found = 3;
    if (CUT_ELSEWHERE)
        found = 4;
    if (CUT_BODY) {
        if (body)
            found = 5;
    } else if (other) {
        found = 6;
    }
    if (CUT_FIRST && first)
        found = 7;
    if (!CUT_ON)
        found = 8;
    return found;
}

int two(bool entered, bool fixed, bool shared, int at);
int two(bool entered, bool fixed, bool shared, int at)
{
    if (at)
        goto inner;
    if (CUT_ENTERED) {
inner:
        if (entered)
            at = 2;
    }
    if (FIXED) {
        if (fixed)
            at = 3;
    }
#ifdef TEST_BUILD
    if (CUT_BODY)
#endif
        if (shared)
            at = 4;
    return at;
}

int three(bool before, bool behind);
int three(bool before, bool behind)
{
    if (before)
        return 1;
    if (!CUT_RETURN)
        return 2;
    if (behind)
        return 3;
    return 4;
}

int four(int at, bool after, bool step, bool looped, bool either, bool beyond, bool arm);
int four(int at, bool after, bool step, bool looped, bool either, bool beyond, bool arm)
{
    switch (at) {
    case 0:
        at = 1;
        if (CUT_MORE) {
    case 1:
            at = 2;
        } else {
            break;
        }
        if (after)
            return 3;
    }
    if (at)
        goto body;
    for (; CUT_MORE; at += step ? 1 : 2) {
body:
        if (at > 3)
            break;
    }
    while (CUT_MORE) {
        if (looped)
            at++;
    }
    if (!CUT_MORE || either)
        at++;
    if (CUT_MORE || beyond)
        at++;
    at += CUT_MORE ? (arm ? 1 : 2) : 3;
    return at;
}

int five(int at, bool twice);
int five(int at, bool twice)
{
#include "again.inc"
    if (CUT_MORE) {
#include "again.inc"
    }
    return at + inner(twice);
}
'''
AGAIN = 'if (twice)\n    at++;\n'
WORDS = ('beside', 'body', 'other', 'first', 'entered', 'fixed', 'shared', 'behind', 'after', 'step', 'looped', 'either',
         'beyond', 'arm', 'twice', 'CUT_LOCAL', 'CUT_ALONE', '!CUT_BESIDE', 'CUT_LIKE', 'CUT_ELSEWHERE', 'CUT_BODY', 'CUT_FIRST',
         '!CUT_ON', '!CUT_RETURN')
CUTS = {
    'both': ('cuts', '[(sense, bool(side))]', '[(sense, True)]'),
    'whole': ('cuts', "at, arms = 0, {1: node['opcode'] == '&&'}", "at, arms = 1, {0: node['opcode'] != '&&'}"),
    'any': ('cuts', "next(iter(values)) for name, values in found.items()\n            if name in varies and len(values) "
                    "== 1 and isinstance(next(iter(values)), bool)",
            'next(iter(values)) is True for name, values in found.items()'),
    'constants': ('cuts', 'if name in varies and ', 'if '),
    'files': ('cuts', 'if path not in self.headers:', 'if False:'),
    'flipped': ('cuts', '{name: next(iter(values)) for', '{name: not next(iter(values)) for'),
    'arms': ('cuts', 'if not self.names or not raw:', 'if True:'),
    'labels': ('cuts', "if kind == 'LabelStmt' or (", 'if ('),
    'cases': ('cuts', " or (not inside and kind in ('CaseStmt', 'DefaultStmt'))", ''),
    'loops': ('cuts', "'WhileStmt': (0, {1: True}), ", ''),
    'steps': ('cuts', "if kind == 'ForStmt' and jumped:", 'if False:'),
    'last': ('cuts', '.setdefault(key, []).append(sides)', '[key] = [sides]'),
    'locals': ('branches', 'self.cuts.headers and not inside:', 'self.cuts.headers:'),
    'ors': ('cuts', "opcode') in ('&&', '||'):\n            at, arms", "opcode') == '&&':\n            at, arms"),
    'ands': ('cuts', "opcode') in ('&&', '||'):\n            at, arms", "opcode') == '||':\n            at, arms"),
    'swapped': ('cuts', "arms = 0, {1: node['opcode'] == '&&'}", 'arms = 0, {1: True}'),
    'ternaries': ('cuts', "'ConditionalOperator': (0, {1: True, 2: False})", "'ConditionalOperator': (0, {})"),
    'jumps': ('cuts', 'return self.after(raw)', 'return {}'),
    'each': ('cuts', 'kept[key] & gone', 'kept[key] | gone'),
    'uncounted': ('branches', '    if cut:\n', '    if False:\n'),
}


def tools(folder, mode):
    # The 2 tools from their text, with the cut of the mode. A text that is not there 1 time gives a line.
    made = {}
    for name in ('cuts', 'branches'):
        path = folder / (name + '.py')
        text = path.read_text(encoding='utf-8')
        if mode in CUTS and CUTS[mode][0] == name:
            if text.count(CUTS[mode][1]) != 1:
                print('the text of the cut %s is not 1 time in %s.py' % (mode, name))
            text = text.replace(CUTS[mode][1], CUTS[mode][2])
        made[name] = sys.modules[name] = types.ModuleType(name)
        made[name].__file__ = str(path)
        exec(compile(text, str(path), 'exec'), made[name].__dict__)
    return made['branches']


def project(home):
    (home / 'src').mkdir(parents=True, exist_ok=True)
    for name, text in (('named.h', NAMED), ('other.h', OTHER), ('one.c', SOURCE), ('again.inc', AGAIN)):
        (home / 'src' / name).write_text(text, encoding='utf-8', newline='\n')


def dumps(rewrite, zig, home):
    # The shipped build first, then the test build, as dump_jobs gives them.
    return [rewrite.dumped([zig, 'cc', '-target', 'x86_64-linux-gnu', '-std=c23', '-fsyntax-only'] + defines +
                           ['-Xclang', '-ast-dump=json', '-o', 'out/one.dump', 'src/one.c'], home)
            for defines in ([], ['-DTEST_BUILD'])]


def report(branches, home, trees, files):
    # probed joins the trees, writes the probes and marks the rows. The stand-ins give it the 2 trees and no layer.
    def each(config, values, use, tests=False, ships=None, picked=None, mark=None):
        ships += [True, False]
        return [(use(home, 'src/one.c', tree), []) for tree in trees]
    branches.rewrite = types.SimpleNamespace(**dict(vars(branches.rewrite), each=each, found=lambda *given: None,
                                                    united=lambda files: [], new_tree=lambda *given: home / 'tree'))
    branches.fail = types.SimpleNamespace(failing_calls=lambda *given: {})
    probes, gaps = branches.probed({'branches': {'cuts': files}}, {'root': str(home)})
    hits = home / 'hits.bin'
    hits.write_bytes(bytes(branches.parts(probes)[1]))
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.suppress(SystemExit):
        branches.report_branches(probes, gaps, hits)
    return out.getvalue().splitlines()


def answered(lines):
    found = {tuple(line.split(':', 3)[:3]) + (line.rsplit(' ', 1)[1],) for line in lines
             if line.endswith((' true', ' false'))}
    for name, text in (('one.c', SOURCE), ('named.h', NAMED), ('again.inc', AGAIN)):
        for number, row in enumerate(text.splitlines(), 1):
            if not row.lstrip().startswith(('if', '} else if', 'for', 'while', 'at += CUT')):
                continue
            for word in WORDS:
                seen = re.search(r'(?<![!\w])' + re.escape(word) + r'(?!\w)', row)
                for side in ('true', 'false') if seen else ():
                    spot = ('src/' + name, str(number), str(seen.start() + 1), side)
                    print('%s %s: %s' % (word, side, 'reported' if spot in found else 'left out'))
    for line in lines:
        if 'branches left out' in line:
            print(line)


def main():
    root, zig, home = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) / 'cuts'
    folder = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(folder))
    import rewrite
    project(home)
    # The guard refuses each write out of the folder of the case. zig needs a cache, and clang a folder for its own files.
    os.environ.update(dict.fromkeys(('ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR'), str(home.parent / 'zig-cache')))
    # Only the guard of Windows makes that folder.
    (home.parent / 'tmp').mkdir(exist_ok=True)
    os.environ.update(dict.fromkeys(('TMP', 'TEMP', 'TMPDIR'), str(home.parent / 'tmp')))
    trees = dumps(rewrite, zig, home)
    for number, line in enumerate(sys.stdin):
        mode = line.strip()
        print('row %d:' % (number + 1), flush=True)
        named = {'none': [], 'missing': ['src/gone.h']}.get(mode, ['src/named.h'])
        try:
            answered(report(tools(folder, mode), home, trees, named))
        except SystemExit as stop:
            print('the run stops: %s' % stop)
        print('row %d done' % (number + 1))
        print('', flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()

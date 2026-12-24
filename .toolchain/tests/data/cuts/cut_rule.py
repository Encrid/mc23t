# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import sys
import types
from pathlib import Path

# The outcomes that --branches leaves out because of a cut: cuts.py and branches.py. The program writes a project with
# 2 headers of variables and 1 source, and reads the tree of clang for its shipped build and for its test build. No
# case reaches an outcome, so the report gives each outcome that is not left out.
# Each condition of the source has a name of its own, a parameter or a cut, so a line of the answer is
# <name> <side>: reported, or: left out.
# Each line of the input names a mode. kept runs the tools as they are, none names no file of cuts, and missing names
# a file that is not there. Each other mode cuts 1 part of the text of a tool: CUTS.
CUT = '#ifdef TEST_BUILD\nextern bool %s;\n#else\nconstexpr bool %s = %s;\n#endif\n'
NAMED = '#pragma once\n' + ''.join(CUT % (name, name, value) for name, value in (
    ('CUT_ALONE', 'false'), ('CUT_BESIDE', 'false'), ('CUT_BODY', 'false'), ('CUT_FIRST', 'false'),
    ('CUT_ENTERED', 'false'), ('CUT_RETURN', 'false'), ('CUT_ON', 'true'))) + \
    'extern bool CUT_LIKE;\nconstexpr bool FIXED = false;\n'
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
'''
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
    for name, text in (('named.h', NAMED), ('other.h', OTHER), ('one.c', SOURCE)):
        (home / 'src' / name).write_text(text, encoding='utf-8', newline='\n')


def dumps(rewrite, zig, home):
    # The shipped build first, then the test build, as dump_jobs gives them.
    return [rewrite.dumped([zig, 'cc', '-target', 'x86_64-linux-gnu', '-std=c23', '-fsyntax-only'] + defines +
                           ['-Xclang', '-ast-dump=json', '-o', 'out/one.dump', 'src/one.c'], home)
            for defines in ([], ['-DTEST_BUILD'])]


def report(branches, home, trees, files):
    # probed joins the trees, writes the probes and marks the rows. The stand-ins give it the 2 trees and no layer.
    def each(config, values, use, tests=False, ships=None):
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
    text = SOURCE.splitlines()
    found = {tuple(line.split(':', 3)[1:3]) + (line.rsplit(' ', 1)[1],) for line in lines
             if line.startswith('src/one.c:') and line.endswith((' true', ' false'))}
    for number, row in enumerate(text, 1):
        for word in ('beside', 'body', 'other', 'first', 'entered', 'fixed', 'shared', 'behind', 'CUT_ALONE',
                     '!CUT_BESIDE', 'CUT_LIKE', 'CUT_ELSEWHERE', 'CUT_BODY', 'CUT_FIRST', '!CUT_ON', '!CUT_RETURN'):
            at = row.find('(' + word) + 1 or row.find('&& ' + word) + 3
            if not row.lstrip().startswith(('if', '}')) or row[at:at + len(word)] != word:
                continue
            for side in ('true', 'false'):
                print('%s %s: %s' % (word, side, 'reported' if (str(number), str(at + 1), side) in found else 'left out'))
    for line in lines:
        if 'outcomes left out' in line:
            print(line)


def main():
    root, zig, home = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]) / 'cuts'
    folder = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(folder))
    import rewrite
    project(home)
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
    main()

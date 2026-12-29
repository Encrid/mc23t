# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
from pathlib import Path

from core import exceptions
from core.shared import die, part_of
from testing import cuts, fail, rewrite, unprobed

DECIDED = {'IfStmt': 0, 'WhileStmt': 0, 'DoStmt': 1, 'ConditionalOperator': 0, 'ForStmt': 2}
LOGICAL = ('&&', '||')
UNMEASURED = ('ConstantExpr', 'UnaryExprOrTypeTraitExpr', 'GenericSelectionExpr', 'StaticAssertDecl', 'EnumDecl')
LITERALS = ('IntegerLiteral', 'CharacterLiteral', 'FloatingLiteral', 'CXXBoolLiteralExpr', 'CXXNullPtrLiteralExpr')
JOINS = ('ParenExpr', 'ImplicitCastExpr', 'CStyleCastExpr', 'ConditionalOperator')
SIGNS = ('!', '~', '-', '+', '*', '/', '%', '<<', '>>', '&', '|', '^', '<', '>', '<=', '>=', '==', '!=', '&&', '||')
WRAPPERS = ('ParenExpr', 'ImplicitCastExpr')
UNREACHED = {'true': 'no case makes this condition true',
            'false': 'no case makes this condition false',
            'function': 'no case calls this function',
            'case': 'no case reaches this case'}
SIDES = {'function': ('function',), 'case': ('case',), 'condition': ('false', 'true')}
TOP = r'''#ifdef __wasm__
[[gnu::section("c23b"), gnu::used]] static struct {
    unsigned bits;
    unsigned start;
    _Atomic unsigned char hits[%(bits)d];
} %(p)schunk = { %(bits)du, %(start)du, {} };
static _Atomic unsigned char *%(p)sat = %(p)schunk.hits;
#else
static _Atomic unsigned char %(p)shits[%(bits)d];
static _Atomic unsigned char *%(p)sat = %(p)shits;
#endif
[[maybe_unused]] static bool %(p)s(bool c, unsigned id)
{
    unsigned %(p)sk = 2u * id + (c ? 1u : 0u);

    if (!%(p)sat[%(p)sk])
        %(p)sat[%(p)sk] = 1;
    return (c);
}
[[maybe_unused]] static void %(p)shit_(unsigned id)
{
    if (!%(p)sat[2u * id + 1u])
        %(p)sat[2u * id + 1u] = 1;
}
'''
MAP = r'''#if !defined(__wasm__) && !defined(__cplusplus)
#include "%(runtime)s/branches.h"
[[gnu::constructor]] static void %(p)smap(void)
{
    _Atomic unsigned char *%(p)sall = c23_branches_keep((const unsigned char *)%(p)shits, %(start)du, %(bits)du);

    if (%(p)sall)
        %(p)sat = %(p)sall;
}
#endif
'''
COUNTER = '_Pragma("clang diagnostic ignored \\"-Wc2y-extensions\\"")'


def byte_of(loc, end, root):
    if not loc:
        return None, None
    if rewrite.is_macro(loc):
        loc = loc['expansionLoc']
        if loc.get('isMacroArgExpansion') or 'offset' not in loc:
            return 'macro', rewrite.project_path(loc, root)
    if 'offset' not in loc:
        return None, None
    return loc['offset'] + (loc.get('tokLen', 0) if end else 0), rewrite.project_path(loc, root)


def stripped(node):
    while node.get('kind') in WRAPPERS or (node.get('kind') == 'UnaryOperator' and node.get('opcode') == '!'):
        inner = [kid for kid in node.get('inner', []) if isinstance(kid, dict) and kid]
        if not inner:
            return node
        node = inner[0]
    return node


def is_reference(kind):
    return kind.get('desugaredQualType', kind['qualType']).endswith('&')


def is_logical(node):
    node = stripped(node)
    return node.get('kind') == 'BinaryOperator' and node.get('opcode') in LOGICAL


def child(raw, index):
    one = raw[index] if len(raw) > index else None
    return one if isinstance(one, dict) and one else None


def parents_of(top):
    parents, calls, stack = {}, {}, [(top, None)]
    while stack:
        node, parent = stack.pop()
        parents[node.get('id')] = parent
        for side in ('begin', 'end'):
            loc = node.get('range', {}).get(side)
            if rewrite.is_macro(loc):
                call = (loc['expansionLoc'].get('_file'), loc['expansionLoc'].get('offset'))
                token = (loc.get('spellingLoc', {}).get('_file'), loc.get('spellingLoc', {}).get('offset'))
                calls.setdefault(call, {}).setdefault(node.get('id'), set()).add(token)
        stack.extend((one, node.get('id')) for one in node.get('inner', []) if isinstance(one, dict) and one)
    return parents, calls


class Probing:
    def __init__(self, root, cut_files=()):
        self.root = root
        self.cuts = cuts.Marks(cut_files)
        self.edits = {}
        self.skips = {}
        self.texts = {}
        self.parents = {}
        self.calls = {}
        self.constants = set()
        self.decided = {}
        self.written = 0

    def add(self, path, key, edit):
        self.edits.setdefault(path, {})[key] = edit

    def skip(self, loc, kind):
        at, path = byte_of(loc, False, self.root)
        loc = loc.get('expansionLoc', loc) if isinstance(loc, dict) else {}
        at = loc.get('offset', 0) if not isinstance(at, int) else at
        if path and isinstance(at, int):
            self.skips.setdefault(path, {})[at] = kind

    def walk(self, node, inside=False, depth=0):
        kind = node.get('kind')
        if kind == 'VarDecl' and node.get('constexpr') and not is_reference(node['type']):
            self.constants.add(node.get('id'))
        if kind == 'VarDecl' and self.cuts.headers and not inside:
            self.cuts.declared(node, byte_of(node.get('loc'), False, self.root)[1])
        stored = node.get('storageClass') == 'static' or node.get('constexpr')
        if kind in UNMEASURED or (kind == 'VarDecl' and stored):
            return
        raw = node.get('inner', [])
        if kind == 'FunctionDecl':
            return self.function(node, raw, depth)
        arms, held = self.cuts.arms(node, raw), self.cuts.held
        joining = kind == 'BinaryOperator' and node.get('opcode') in LOGICAL
        if inside and kind in DECIDED:
            self.condition(child(raw, DECIDED[kind]), depth)
        elif inside and joining:
            for at, operand in enumerate(raw[:2]):
                self.cuts.held = held + arms.get(at, [])
                self.condition(operand, depth + 1)
        elif inside and kind in ('CaseStmt', 'DefaultStmt'):
            self.label(node, raw)
        for at, one in enumerate(raw):
            if isinstance(one, dict) and one:
                self.cuts.held = held + arms.get(at, [])
                self.walk(one, inside, depth + 1)
        self.cuts.held = held

    def function(self, node, raw, depth):
        body = next((one for one in raw if isinstance(one, dict) and one.get('kind') == 'CompoundStmt'), None)
        begin = body.get('range', {}).get('begin') if body else None
        at, path = byte_of(begin, False, self.root)
        if self.inward(begin):
            return
        if at == 'macro' or rewrite.is_macro(begin):
            self.skip(begin, 'function')
        if not isinstance(at, int) or not path or rewrite.is_macro(begin):
            return
        named = byte_of(node.get('loc'), False, self.root)[0]
        self.add(path, ('function', at), ('function', at + 1, named if isinstance(named, int) else at))
        self.parents, self.calls = parents_of(body)
        self.walk(body, True, depth + 1)

    def inward(self, begin):
        if not rewrite.is_macro(begin):
            return False
        spelled, call = begin.get('spellingLoc', {}), begin['expansionLoc']
        path = rewrite.project_path(spelled, self.root)
        if not path or path != rewrite.project_path(call, self.root) or 'offset' not in spelled or 'offset' not in call:
            return False
        self.written += 1
        self.add(path, ('macro', call['offset'], self.written), ('macro', spelled['offset'] + 1, call['offset'],
                                                                 self.written))
        return True

    def label(self, node, raw):
        shown, path = byte_of(node.get('range', {}).get('begin'), False, self.root)
        if node['kind'] == 'CaseStmt':
            first = child(raw, 0) or {}
            at, path = byte_of(first.get('range', {}).get('end'), True, self.root)
        else:
            at = shown + len('default') if isinstance(shown, int) else shown
        if 'macro' in (at, shown):
            self.skip(node.get('range', {}).get('begin'), 'case')
        elif isinstance(at, int) and isinstance(shown, int) and path:
            self.add(path, ('case', at), ('case', at, shown))
            self.cuts.keep(path, ('case', at))

    def condition(self, node, depth):
        if not isinstance(node, dict) or not node or is_logical(node):
            return
        ends = node.get('range', {})
        begin, path = self.edge(ends.get('begin'), False)
        end, last = self.edge(ends.get('end'), True)
        fixed = self.fixed(node)
        if 'macro' in (begin, end) or (not fixed and self.partial(node)):
            return self.skip(ends.get('begin') if rewrite.is_macro(ends.get('begin')) else ends.get('end'), 'condition')
        if not isinstance(begin, int) or not isinstance(end, int) or not path or path != last:
            return
        end = self.called(path, end) if rewrite.is_macro(ends.get('end')) else end
        if fixed:
            return self.decided.setdefault(path, set()).add((begin, end))
        self.add(path, ('condition', begin, end), ('condition', begin, end, depth))
        self.cuts.keep(path, ('condition', begin, end), node)

    def fixed(self, node):
        kind, kids = node.get('kind'), [kid for kid in node.get('inner', []) if isinstance(kid, dict) and kid]
        if kind == 'DeclRefExpr':
            named = node.get('referencedDecl', {})
            return named.get('kind') == 'EnumConstantDecl' or named.get('id') in self.constants
        joined = kind in JOINS or (kind in ('UnaryOperator', 'BinaryOperator') and node.get('opcode') in SIGNS
                                    and (kind == 'BinaryOperator' or node['opcode'] not in ('*', '&')))
        return kind in LITERALS or (joined and bool(kids) and all(self.fixed(kid) for kid in kids))

    def edge(self, loc, end):
        at, path = byte_of(loc, end, self.root)
        if at == 'macro' and 'offset' in loc['expansionLoc']:
            return byte_of(loc['expansionLoc'], end, self.root)
        return at, path

    def partial(self, node):
        inner, held = parents_of(node)
        mine = {call: set().union(*found.values()) for call, found in held.items()}
        above, at = set(), self.parents.get(node.get('id'))
        while at:
            above.add(at)
            at = self.parents.get(at)
        return any(one not in inner and (one not in above or not seen <= mine[call])
                   for call in mine for one, seen in self.calls[call].items())

    def called(self, path, at):
        text = self.texts.setdefault(path, (self.root / path).read_bytes())
        start = at
        while text[at:at + 1] in (b' ', b'\t'):
            at += 1
        if text[at:at + 1] != b'(':
            return start
        level = 0
        while at < len(text):
            level += {b'(': 1, b')': -1}.get(text[at:at + 1], 0)
            at += 1
            if not level:
                return at
        return start


def walked(root, path, found, cut_files=()):
    probing = Probing(root, cut_files)
    probing.walk(found)
    return probing


def inward(text, rows, pieces, edits, prefix):
    text_written = sorted((one for one in edits.values() if one[0] == 'macro'), key=lambda one: (one[2], one[3]))
    if not text_written:
        return
    first = len(rows)
    line = text.rindex(b'\n', 0, text_written[0][2]) + 1 if b'\n' in text[:text_written[0][2]] else 0
    pieces.append(((line, -1, 0), '%s enum { %scount = __COUNTER__ + 1 }; ' % (COUNTER, prefix)))
    for at in sorted({one[1] for one in text_written}):
        pieces.append(((at, 2, 0), ' %shit_(%d + __COUNTER__ - %scount);' % (prefix, first, prefix)))
    rows += [('function', one[2]) for one in text_written]


def probed_text(text, path, edits, prefix, part, outer=(0, '', '')):
    rows, pieces = [], [((outer[0], -1, 0), outer[1])]
    for edit in sorted((one for one in edits.values() if one[0] != 'macro'), key=lambda one: (one[1], one[0])):
        number = len(rows)
        if edit[0] == 'condition':
            _, begin, end, depth = edit
            rows.append(('condition', begin))
            pieces += [((begin, 1, depth), prefix + '(('), ((end, 0, -depth), '), %d)' % number)]
            continue
        kind, at, shown = edit
        at = text.index(b':', at) + 1 if kind == 'case' else at
        rows.append((kind, shown))
        pieces.append(((at, 2, 0), ' %shit_(%d);' % (prefix, number)))
    inward(text, rows, pieces, edits, prefix)
    out, last = bytearray(), 0
    for (at, _, _), piece in sorted(pieces, key=lambda one: one[0]):
        out += text[last:at] + piece.encode()
        last = at
    out += text[last:]
    values = {'p': prefix, 'start': part[0], 'bits': part[1], 'runtime': rewrite.RUNTIME}
    if path.endswith('.h'):
        guard = prefix.upper() + 'GUARD'
        block = '#ifndef %s\n    #define %s\n%s%s#endif\n#line 1\n' % (guard, guard, TOP % values, MAP % values)
        out = block.encode() + bytes(out)
    else:
        out = (TOP % values + '#line 1\n').encode() + bytes(out) + b'\n' + (outer[2] + MAP % values).encode()
    return out, [dict(zip(('kind', 'line', 'col'), (kind,) + rewrite.placing(text, at))) for kind, at in rows]


def gets_probes(config, path, named, claimed=None):
    top, _, inner = path.partition('/')
    if named and not (top in ('src', 'include') and part_of(config, inner) in named):
        return False
    return not claimed or claimed(path)


def measured_some(groups, files, left):
    if left and not files:
        die('the groups %s measure no file, because other groups test each of their files too: add the groups %s' % (
            ' '.join(groups), absent_of(left)))


def absent_of(left):
    return ' '.join(sorted({name for names in left.values() for name in names}))


def said_groups(groups, files, left, unmeasured):
    if unmeasured:
        print('branches: the pull request changes only documents, so this run needs no measured file')
    print('branches: the groups %s measure %d files' % (' '.join(groups), len(files)))
    if left:
        print('branches: %d files of these groups are not measured: the run has not the groups %s, which test them too'
              % (len(left), absent_of(left)))


def cut_files_of(config, root):
    files = config.get('branches', {}).get('cuts', [])
    for file in files:
        if not (root / file).is_file():
            die('.toolchain/project.toml: [branches] cuts names no file: %s' % file)
    return files


def gathered(found, probings, only=None):
    for probing in probings:
        for name, tables in found.items():
            for path, table in getattr(probing, name).items():
                if only is None or path in only:
                    tables.setdefault(path, type(table)()).update(table)


def headers_probed(config, values, found, cut_files):
    root = Path(values['root'])
    missing = unprobed.conditioned(root).difference(*found.values())
    headers = {path for path in missing if path.endswith('.h')}
    if headers:
        gathered(found, [probing for probing, _ in rewrite.each(
            config, values, lambda top, path, tree: walked(top, path, tree, cut_files), tests=rewrite.EVERY,
            picked=unprobed.tests_reading(root, headers))], headers)
    return unprobed.rows_of(config, values, missing.difference(*found.values()))


def probed(config, values, named=(), claimed=None):
    calls, root, ships = fail.failing_calls(config, values), Path(values['root']), []
    found, outers, cut_files = {'edits': {}, 'skips': {}, 'decided': {}}, {}, cut_files_of(config, root)
    trees = rewrite.each(config, values, lambda top, path, tree: (walked(top, path, tree, cut_files),
                                                                  rewrite.found(top, path, tree, calls)), ships=ships)
    _, left = cuts.left_out([(probing.cuts, one) for ((probing, _), _), one in zip(trees, ships)]) \
        if cut_files else ({}, {})
    gathered(found, [probing for (probing, _), _ in trees])
    found['unprobed'] = headers_probed(config, values, found, cut_files)
    for (name, used, declared, _), named_parts in rewrite.united([(one, named_parts) for (_, one),
                                                                  named_parts in trees]):
        outers[name] = fail.layer((root / name).read_bytes(), used, declared, calls, named_parts, Path(name).as_posix())
    edits, skips, decided, missing = [{path: table for path, table in tables.items()
                                       if gets_probes(config, path, named, claimed)} for tables in found.values()]
    probes, gaps = written(root, rewrite.new_tree(values, 'branches'), edits, skips, outers, decided)
    for path, rows in probes.items():
        mark_cuts(rows, edits[path], left.get(path, {}))
    return probes, {**gaps, **missing}


def mark_cuts(rows, edits, left):
    keys = sorted((key for key, one in edits.items() if one[0] != 'macro'), key=lambda key: (edits[key][1], key[0]))
    for key, row in zip(keys, rows):
        if key in left:
            row['cut'] = sorted(left[key])


def written(root, where, edits, skips, outers, decided):
    rewrite.copy_area(root, where)
    headers = sorted(path for path in edits if path.endswith('.h'))
    probes, (found, _) = {}, parts(edits)
    for path in sorted(edits):
        prefix = 'c23b_h%d_' % headers.index(path) if path in headers else 'c23b_'
        outer = outers.get(path, (0, '', ''))
        out, probes[path] = probed_text((root / path).read_bytes(), path, edits[path], prefix, found[path], outer)
        (where / path).write_bytes(out)
    for path, outer in outers.items():
        if path not in edits and outer[2]:
            (where / path).write_bytes(fail.layered((root / path).read_bytes(), outer))
    found = {path: sorted(table.items()) for path, table in skips.items()}
    for path, spots in decided.items():
        left = [(at, DECIDES) for at, end in sorted(spots) if ('condition', at, end) not in edits.get(path, {})]
        found.setdefault(path, []).extend(left)
    gaps = {path: [dict(zip(('kind', 'line', 'col'), (kind,) + rewrite.placing((root / path).read_bytes(), at)))
                   for at, kind in rows] for path, rows in found.items() if rows}
    return probes, gaps


def parts(rows):
    found, size = {}, 0
    for path in sorted(rows):
        found[path] = (size, 2 * max(1, len(rows[path])))
        size += found[path][1]
    return found, size


def bits_of(probes, hits):
    data, (found, _) = hits.read_bytes(), parts(probes)
    return {name: ''.join('1' if one else '0' for one in data[start:start + bits])
            for name, (start, bits) in found.items()}


DECIDES = 'decided'
MACRO = 'is in a macro, and is not measured'


def sided(side, said):
    return UNREACHED.get(side) == said or (side == 'macro' and said.endswith(MACRO)) \
        or (side == 'file' and said == unprobed.SAYS)


def matched(entry, system, name, line, col, said):
    whole = entry.get('side') in ('macro', 'file') and 'line' not in entry and 'col' not in entry
    return ((whole or (entry.get('line') == line and entry.get('col') == col)) and sided(entry.get('side'), said)
            and exceptions.is_path(entry, name) and exceptions.is_system(entry, system))


def excused(listed, system, *fault):
    return any(exceptions.used(entry) for entry in listed if matched(entry, system, *fault))


def unreached_of(probes, hits):
    seen, unreached, every, cut = bits_of(probes, hits), [], [], 0
    for name, rows in probes.items():
        bits = seen[name]
        for number, row in enumerate(rows):
            sides = [UNREACHED[side] for side in SIDES[row['kind']]]
            for side, said in zip(range(2 - len(sides), 2), sides):
                if side in row.get('cut', ()) and bits[2 * number + side] == '0':
                    cut += 1
                    continue
                every.append((name, row['line'], row['col'], said))
                if bits[2 * number + side] == '0':
                    unreached.append((name, row['line'], row['col'], said))
    return unreached, every, cut


def said_first(gaps, named):
    if named:
        print('branches: measured parts %s' % ', '.join(named))
    decided = sorted((name, row['line'], row['col']) for name, rows in gaps.items() for row in rows
                     if row['kind'] == DECIDES)
    for spot in decided:
        print('%s:%d:%d: the build decides this condition, so it has no probe' % spot)
    if decided:
        print('branches: conditions with no probe, because the build decides them: %d' % len(decided))
    unprobed.tell(gaps)


def report_branches(probes, gaps, hits, excepted=(), system=None, named=()):
    said_first(gaps, named)
    unreached, every, cut = unreached_of(probes, hits)
    if cut:
        print('branches: branches left out, because the shipped build turns their cut off: %d' % cut)
    total = len(every)
    gapped = [(name, row['line'], row['col'], unprobed.SAYS if row['kind'] == unprobed.UNPROBED
               else 'this %s %s' % (row['kind'], MACRO))
              for name, rows in gaps.items() for row in rows if row['kind'] not in (DECIDES, unprobed.ELSEWHERE)]
    listed, wrong = exceptions.listed(excepted, 'branches', ('branches',))
    missed = [fault for fault in unreached if not excused(listed, system, *fault)]
    macros = [fault for fault in gapped if not excused(listed, system, *fault)]
    exempt = len(unreached) - len(missed) + len(gapped) - len(macros)
    for entry in listed:
        if entry.get('may_reach') and any(matched(entry, system, *one) for one in every):
            exceptions.used(entry)
    stale = wrong + exceptions.stale(listed, system)
    for fault in sorted(missed + macros):
        print('%s: %s' % (fault[0], fault[3]) if fault[3] == unprobed.SAYS else '%s:%d:%d: %s' % fault)
    for fault in stale:
        print(fault)
    print('branches: %d branches, %d reached%s'
          % (total, total - len(unreached), ', %d exempt' % exempt if exempt else ''))
    if missed or macros or stale:
        whole = sum(fault[3] == unprobed.SAYS for fault in macros)
        die('branches not reached: %d; branches not measured: %d%s' % (
            len(missed), len(macros) - whole, '; files with no probe: %d' % whole if whole else ''))

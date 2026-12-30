# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_writer writes the probes into the copy of a file.

The first line of the code keeps its number, so a message of the compiler names
the correct line.

parts    The branches of C# come after all those of C.
inward   A macro can write a whole function. Each call of it is a function of
         its own, and __COUNTER__ tells them apart.
"""
from instrumenting import code_rewriter

NO_LAYER = ([], '')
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


def probed_text(text, path, edits, prefix, part, layer=NO_LAYER):
    rows, pieces = [], [((at, -1, 0), block) for at, block in code_rewriter.blocks_of(text, layer)]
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
    values = {'p': prefix, 'start': part[0], 'bits': part[1], 'runtime': code_rewriter.RUNTIME}
    if path.endswith('.h'):
        guard = prefix.upper() + 'GUARD'
        block = '#ifndef %s\n    #define %s\n%s%s#endif\n#line 1\n' % (guard, guard, TOP % values, MAP % values)
        out = block.encode() + bytes(out)
    else:
        out = (TOP % values + '#line 1\n').encode() + bytes(out) + b'\n' + (layer[1] + MAP % values).encode()
    return out, [dict(zip(('kind', 'line', 'col'), (kind,) + code_rewriter.placing(text, at))) for kind, at in rows]


def written(root, where, edits, skips, layers, decided):
    code_rewriter.copy_area(root, where, layers)
    headers = sorted(path for path in edits if path.endswith('.h'))
    probes, (found, _) = {}, parts(edits)
    for path in sorted(edits):
        prefix = 'c23b_h%d_' % headers.index(path) if path in headers else 'c23b_'
        out, probes[path] = probed_text((root / path).read_bytes(), path, edits[path], prefix, found[path],
                                        layers.get(path, NO_LAYER))
        (where / path).write_bytes(out)
    for path, layer in layers.items():
        if path not in edits and layer[1]:
            (where / path).write_bytes(code_rewriter.layered((root / path).read_bytes(), layer))
    found = {path: sorted(table.items()) for path, table in skips.items()}
    for path, spots in decided.items():
        left = [(at, DECIDES) for at, end in sorted(spots) if ('condition', at, end) not in edits.get(path, {})]
        found.setdefault(path, []).extend(left)
    gaps = {path: [dict(zip(('kind', 'line', 'col'), (kind,) + code_rewriter.placing((root / path).read_bytes(), at)))
                   for at, kind in rows] for path, rows in found.items() if rows}
    return probes, gaps


def parts(rows):
    found, size = {}, 0
    for path in sorted(rows, key=lambda path: (path.endswith('.cs'), path)):
        found[path] = (size, 2 * max(1, len(rows[path])))
        size += found[path][1]
    return found, size


DECIDES = 'decided'

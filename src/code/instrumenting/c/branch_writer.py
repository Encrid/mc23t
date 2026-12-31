# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_writer writes the probes into the copy of a file.

A text of C stands here only if it needs a name or a number of the copy. All
other code is in runtime/c, where each check reads it.

The first line of the code keeps its number, so a message of the compiler names
the correct line. Only declarations stand before it, and each #include of ours
stands behind the last line. A header of the system can depend on a macro that
the file sets.

WRAPS    The probe of a condition stands around it.
HITS     A run can come to a label from the code before it. So the probe of a
         label stands in a block that only a jump to the label enters. Then
         `[[fallthrough]]` has no label behind it.
FELL     This empty statement stands in its place, with the same lines.
FILE     The headers of 1 source share the mapping of the file, so a program
         maps it only 1 time for each source.
around   Texts that stand around a part of the code and measure nothing.
inward   A macro can write a whole function. Each call of it is a function of
         its own, and __COUNTER__ tells them apart.
"""
from core.own_writes import data_written
from instrumenting.branch_places import DECIDES, parts
from instrumenting.c import code_rewriter

NO_LAYER = ([], '')
TOP = r'''static void c23_probes_mark(unsigned char *sides, bool value);
#ifdef __wasm__
[[gnu::section("c23b"), gnu::used]] static struct {
    unsigned bits;
    unsigned start;
    unsigned char hits[%(bits)d];
} %(p)schunk = { %(bits)du, %(start)du, {} };
static unsigned char *%(p)sat = %(p)schunk.hits;
#else
static unsigned char %(p)shits[%(bits)d];
static unsigned char *%(p)sat = %(p)shits;
#endif
[[maybe_unused]] static bool %(p)s(bool c, unsigned id)
{
    c23_probes_mark(&%(p)sat[2u * id], c);
    return (c);
}
[[maybe_unused]] static void %(p)shit_(unsigned id)
{
    c23_probes_mark(&%(p)sat[2u * id], true);
}
'''
FILE = '''#ifndef C23B_FILE
    #define C23B_FILE
static c23_branches_file_t c23b_file;
#endif
'''
MAP = r'''#include "%(runtime)s/probes.h"
#if !defined(__wasm__) && !defined(__cplusplus)
#pragma clang diagnostic ignored "-Wshadow"
#include "%(runtime)s/branches.h"
''' + FILE + r'''[[gnu::constructor]] static void %(p)smap(void)
{
    void *%(p)sall = c23_branches_keep_own(&c23b_file,
        %(p)shits, %(start)du, %(bits)du);

    if (%(p)sall)
        %(p)sat = %(p)sall;
}
#endif
'''
WRAPS = {'condition': ('%(p)s((', '), %(n)d)')}
FELL = '(void)0;'
HITS = {'case': ' %shit_(%d); }', 'past': ' if (0) { default: %shit_(%d); break; }'}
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


def wrapped(text, edit, prefix, number, forms):
    kind, begin, end, depth = edit
    before, after = (one % {'p': prefix, 'n': number, 't': text[begin:end].decode('utf-8', 'replace')}
                     for one in forms.wraps[kind])
    return [((begin, 1, depth), before), ((end, 0, -depth), after)]


def guarded(name, text):
    return '#ifndef %s\n    #define %s\n%s#endif\n' % (name, name, text)


def probed_text(text, path, edits, prefix, part, forms, around=(), layer=NO_LAYER):
    rows, pieces = [], [((at, -1, 0), block) for at, block in code_rewriter.blocks_of(text, layer)]
    for edit in sorted((one for one in edits.values() if one[0] != 'macro'), key=lambda one: (one[1], one[0])):
        number = len(rows)
        if edit[0] in forms.wraps:
            rows.append(('condition', edit[1]))
            pieces += wrapped(text, edit, prefix, number, forms)
            continue
        kind, at, shown = edit
        rows.append((kind, shown))
        if kind == 'case':
            at = text.index(b':', at) + 1
            pieces.append(((shown, 3, 0), 'if (0) { '))
        pieces.append(((at, 2, 0), HITS.get(kind, ' %shit_(%d);') % (prefix, number)))
    inward(text, rows, pieces, edits, prefix)
    pieces += [piece for edit in around if edit[0] != 'unsaid' for piece in wrapped(text, edit, prefix, 0, forms)]
    fell = {begin: end for kind, begin, end, _ in around if kind == 'unsaid'}
    pieces += [((begin, 1, 0), FELL + '\n' * text.count(b'\n', begin, end)) for begin, end in fell.items()]
    out, last = bytearray(), 0
    for (at, _, _), piece in sorted(pieces, key=lambda one: one[0]):
        out += text[last:at] + piece.encode()
        last = fell.get(at, at)
    out += text[last:]
    values = {'p': prefix, 'start': part[0], 'bits': part[1], 'runtime': code_rewriter.RUNTIME}
    top, ends = forms.top % values, forms.map % values
    if path.endswith(forms.headers):
        begun, ended = (guarded(prefix.upper() + name, part) for name, part in (('TOP', top), ('END', ends)))
        out = (begun + '#line 1\n').encode() + bytes(out) + b'\n' + ended.encode()
    else:
        out = (top + '#line 1\n').encode() + bytes(out) + b'\n' + (layer[1] + ends).encode()
    return out, [dict(zip(('kind', 'line', 'col'), (kind,) + code_rewriter.placing(text, at))) for kind, at in rows]


def written(root, where, found, layers, first, forms):
    edits, skips, decided = found['edits'], found['skips'], found['decided']
    code_rewriter.copy_area(root, where, layers)
    headers = sorted(path for path in edits if path.endswith(forms.headers))
    probes, (places, _) = {}, parts({path: edits[path] for path in sorted(edits)}, first)
    for path in sorted(edits):
        prefix = forms.prefix % headers.index(path) if path in headers else 'c23b_'
        out, probes[path] = probed_text((root / path).read_bytes(), path, edits[path], prefix, places[path],
                                        forms, sorted(found['around'].get(path, {}).values()),
                                        layers.get(path, NO_LAYER))
        data_written(where / path, out)
    for path, layer in layers.items():
        if path not in edits and layer[1]:
            data_written(where / path, code_rewriter.layered((root / path).read_bytes(), layer))
    gone = {path: sorted(table.items()) for path, table in skips.items()}
    for path, spots in decided.items():
        left = [(at, DECIDES) for at, end in sorted(spots) if ('condition', at, end) not in edits.get(path, {})]
        gone.setdefault(path, []).extend(left)
    gaps = {path: [dict(zip(('kind', 'line', 'col'), (kind,) + code_rewriter.placing((root / path).read_bytes(), at)))
                   for at, kind in rows] for path, rows in gone.items() if rows}
    return probes, gaps

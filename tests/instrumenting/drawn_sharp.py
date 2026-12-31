# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_sharp gives the steps that only C# has, for the programs of
drawn_code.

A step here is its lines, each with its branches, and the function that runs it
in the model. A value that can be null is a branch too: each case gives null
there, or a value.

fallback  `??` takes its other value. This row and the next one also hold the
          report of the other languages: 1 branch of a kind that the report does
          not know ends it, and the files of C beside it lose their lines too.
member    `?.` ends early, and its answer is then a value for `??`.
kept      `??=` writes only over null.
worded    A text that the place wants as another type than `string`.
thrown    The value after `??=` ends with an error, and nothing counts after that.
quiet     The copy writes a type and a condition here, and the compiler warns about
          them. The person did not write that, so no warning may come.
given_run `??=` gives a place a function, and a second line calls it or not. So
          the place and the function are 2 branches of 1 line.
trees     A lambda that becomes a tree has no body, and a lambda in it has none
          too. The type of a small number comes only from its place.
unproved  Such a lambda with no value. No probe can stand there, so the report
          names it and does not count it.
endless   A loop whose condition is always true, and only `return` ends it. The
          compiler has to know that in the copy too, so it is no branch. Each
          loop has a line that never runs, and the report names it. A condition
          beside a known one stays a branch, also if the known one ends it.
called    A function with no name. It is made each time, and not always called.
shared    2 labels with the same steps. One of them is `default`.
beside    The value always has the label beside `default`. So `default` is never
          reached, and a count of the steps would say that it is.
open_ways A switch with no `default` has a branch for each other value.
whole     Each value has a label, and each label ends the function. So no value
          is left, and the compiler has to know that in the copy too. patterns
          and others have the same with labels that are no values.
TYPES     What stands outside of the functions: a field with a start value, a
          constructor that calls `base`, and one that calls `this`. The machine
          has a processor, so MANY is always true.
"""
UNPROVED = 'the code reads this lambda as a tree, and it gives no value, so a probe cannot tell if it runs'
MANY = 'System.Environment.ProcessorCount > 0'


def valued(model, spot, has):
    model.spots.add((spot, 'value' if has else 'null'))


def fallback(spot, leaf, tested):
    first, value = leaf(), spot()

    def ran(model, a, total):
        has = model.leaf(first, a, total)
        valued(model, value, has)
        return total + (4 if has else 3)
    return [('total += (%s ? 4 : (int?)null) ?? 3;' % tested(first), ('condition', first[0]), ('value', value))], ran


def member(spot, leaf, tested):
    first, asked, answer = leaf(), spot(), spot()

    def ran(model, a, total):
        has = model.leaf(first, a, total)
        valued(model, asked, has)
        valued(model, answer, has)
        return total + (6 if has else 3)
    return [('total += (%s ? "a text" : null)?.Length ?? 3;' % tested(first), ('condition', first[0]),
             ('value', asked), ('value', answer))], ran


def kept(spot, leaf, tested):
    first, value = leaf(), spot()

    def ran(model, a, total):
        has = model.leaf(first, a, total)
        valued(model, value, has)
        return total + (4 if has else 3)
    return [('int? held%d = %s ? 4 : null;' % (value, tested(first)), ('condition', first[0])),
            ('held%d ??= 3;' % value, ('value', value)), ('total += held%d.Value;' % value,)], ran


def worded(spot, leaf, tested):
    first, value = leaf(), spot()

    def ran(model, a, total):
        has = model.leaf(first, a, total)
        valued(model, value, has)
        return total + (3 if has else 4)
    wanted = 'System.FormattableString'
    return [('%s? word%d = %s ? (%s)$"a" : null;' % (wanted, value, tested(first), wanted), ('condition', first[0])),
            ('word%d ??= $"b{total}";' % value, ('value', value)),
            ('total += word%d.ArgumentCount + 3;' % value,)], ran


def thrown(spot, leaf, tested):
    value, never, caught = spot(), spot(), spot()

    def ran(model, a, total):
        valued(model, value, False)
        model.note(never, False)
        model.note(caught, True)
        return total + 3
    return [('int? none%d = null;' % value,), ('try {',),
            ('    none%d ??= total < 0 ? 4 : throw new System.ArgumentException();' % value, ('value', value),
             ('condition', never)),
            ('    total += none%d.Value;' % value,), ('}',),
            ('catch (System.ArgumentException) {', ('case', caught)), ('    total += 3;',), ('}',)], ran


def quiet(spot, leaf, tested):
    tree, first, second = spot(), spot(), spot()

    def ran(model, a, total):
        model.spots.add((tree, 'true'))
        model.note(first if total % 3 < 2 else second, True)
        return total + (5 if total % 3 < 2 else 4)
    return [('System.Linq.Expressions.Expression<System.Func<string?>> bare%d = () => null;' % tree,
             ('function', tree)),
            ('total += (total % 3 < 2) switch { true => 4, false => 3 };', ('case', first), ('case', second)),
            ('total += System.Convert.ToInt32( bare%d.Compile()() is null );' % tree,)], ran


def given_run(spot, leaf, tested):
    first, value, function, asked = leaf(), spot(), spot(), spot()

    def ran(model, a, total):
        has = model.leaf(first, a, total)
        valued(model, value, has)
        if not model.tested(asked, total % 7 < 3):
            return total
        if not has:
            model.spots.add((function, 'true'))
        return total + (1 if has else 3)
    return [('System.Func<int, int>? run%d = %s ? System.Math.Sign : null;' % (value, tested(first)),
             ('condition', first[0])),
            ('run%d ??= static b => 3;' % value, ('value', value), ('function', function)),
            ('total += total %% 7 < 3 ? run%d( total + 1 ) : 0;' % value, ('condition', asked))], ran


def trees(spot, leaf, tested):
    outer, inner, small, first = spot(), spot(), spot(), leaf()

    def ran(model, a, total):
        model.spots.update(((outer, 'true'), (small, 'true')))
        if not model.leaf(first, a, total):
            return total + 5
        model.spots.add((inner, 'true'))
        return total + 6
    tree = 'System.Linq.Expressions.Expression<System.Func<%s>> %s%d = '
    return [((tree + 'b => System.Linq.Enumerable.Count( b, c => c > 1 );') % ('int[], int', 'tree', outer),
             ('function', outer), ('function', inner)),
            ((tree + '() => 5;') % ('byte', 'small', outer), ('function', small)),
            ('total += tree%d.Compile()( %s ? [2] : [] ) + small%d.Compile()();' % (outer, tested(first), outer),
             ('condition', first[0]))], ran


def unproved(spot, leaf, tested):
    tree = spot()
    return [('System.Linq.Expressions.Expression<System.Action> tree%d = () => System.Console.WriteLine();' % tree,
             ('tree', tree)), ('total += tree%d.Parameters.Count + 1;' % tree,)], lambda model, a, total: total + 1


def called(spot, leaf, tested):
    first, function, inner = leaf(), spot(), spot()

    def ran(model, a, total):
        if not model.leaf(first, a, total):
            return total
        model.spots.add((function, 'true'))
        return total + (4 if model.tested(inner, total % 3 < 2) else 3)
    return [('System.Func<int, int> call%d = b => b %% 3 < 2 ? 4 : 3;' % function, ('function', function),
             ('condition', inner)),
            ('total += %s ? call%d( total ) : 0;' % (tested(first), function), ('condition', first[0]))], ran


def endless(spot, leaf, tested):
    loops = [(opens, ends, spot(), spot(), spot()) for opens, ends in LOOPS]
    known, unknown, skipped = spot(), leaf(), spot()

    def ran(model, a, total):
        for *_, function, asked, never in loops:
            model.spots.add((function, 'true'))
            for past in range(total % 3, 3):
                model.note(asked, past > 1)
                model.spots.update([(never, 'false')] if past < 2 else ())
        return total + 3 * len(loops) + (1 if model.leaf(unknown, a, total) else 2)
    rows = [('const bool always%d = true;' % known,)]
    for opens, ends, function, asked, never in loops:
        rows += [('static int find%d( int b )' % function, ('function', function)), ('{',),
                 ('    %s' % opens.format(known),), ('        if (b > 1)', ('condition', asked)),
                 ('            return 3;',), ('        if (b > 7)', ('condition', never)), ('            return 9;',),
                 ('        b++;',), ('    %s' % ends,), ('}',), ('total += find%d( total %% 3 );' % function,)]
    return rows + [('total += %s && always%d ? 1 : 2;' % (tested(unknown), known), ('condition', unknown[0])),
                   ('total += always%d || total > 7 ? 0 : 1;' % known, ('condition', skipped))], ran


def shared(spot, leaf, tested, value='total % 5', known=None):
    spots = [spot() for _ in range(4)]
    labels = ['case 0:', 'case 1:', 'case 2:', 'default:']
    rows = [('    ' + label, ('case', one)) for label, one in zip(labels, spots)]

    def ran(model, a, total):
        at = min(total % 5, 3) if known is None else known
        model.note(spots[at], True)
        return total + 2 + at // 2
    ends = [[('        total += %d;' % count,), ('        break;',)] for count in (2, 3)]
    return [('switch (%s) {' % value,), *rows[:2], *ends[0], *rows[2:], *ends[1], ('}',)], ran


def beside(spot, leaf, tested):
    return shared(spot, leaf, tested, 'total % 1 + 2', 2)


def open_ways(spot, leaf, tested):
    label, past = spot(), spot()

    def ran(model, a, total):
        model.note(label if total % 5 == 1 else past, True)
        return total + (2 if total % 5 == 1 else 0)
    return [('switch (total % 5) {', ('past', past)), ('    case 1:', ('case', label)), ('        total += 2;',),
            ('        break;',), ('}',)], ran


def whole(spot, leaf, tested, value='bool', asked='total % 3 < 2', labels=('true', 'false')):
    function, first, second = spot(), spot(), spot()

    def ran(model, a, total):
        model.spots.add((function, 'true'))
        model.note(first if total % 3 < 2 else second, True)
        return total + (4 if total % 3 < 2 else 3)
    return [('static int pick%d( %s b )' % (function, value), ('function', function)), ('{',), ('    switch (b) {',),
            ('    case %s:' % labels[0], ('case', first)), ('        return 4;',),
            ('    case %s:' % labels[1], ('case', second)), ('        return 3;',), ('    }',), ('}',),
            ('total += pick%d( %s );' % (function, asked),)], ran


def patterns(spot, leaf, tested):
    return whole(spot, leaf, tested, 'int', 'total % 3', ('< 2', '>= 2'))


def others(spot, leaf, tested):
    return whole(spot, leaf, tested, 'int', 'total % 3', ('0 or 1', 'var other'))


LOOPS = (('while (true) {{', '}'), ('while (always{0}) {{', '}'), ('for ( ; ; ) {{', '}'), ('do {{', '} while (true);'))
KINDS = (fallback, member, kept, worded, thrown, quiet, given_run, trees, unproved, called, endless, shared, beside,
         open_ways, whole, patterns, others)


def types(spot, leaf, tested):
    field, more, named, passed, unnamed, given, every = [spot() for _ in range(7)]
    rows = [('private static readonly int Start = %s ? 1 : 2;' % MANY, ('condition', field)), ('',),
            ('private class Half( int held )',), ('{',), ('    public int Held { get; } = held;',), ('}',), ('',),
            ('private sealed class Whole : Half',), ('{',),
            ('    private readonly int _more = %s ? 1 : 2;' % MANY, ('condition', more)), ('',),
            ('    public Whole( int a ) : base( a % 5 < 2 ? 1 : 2 )', ('function', named), ('condition', passed)),
            ('    {',), ('    }',), ('',),
            ('    public Whole() : this( %s ? 1 : 2 )' % MANY, ('function', unnamed), ('condition', given)),
            ('    {',), ('    }',), ('',), ('    public int All => Held + _more;', ('function', every)), ('}',)]

    def ran(model, a, total):
        for one in (field, more, named, every):
            model.note(one, True)
        return total + 2 + (1 if model.tested(passed, a % 5 < 2) else 2)
    return rows, ('lines', [('total += new Whole( a ).All + Start;',)], ran)

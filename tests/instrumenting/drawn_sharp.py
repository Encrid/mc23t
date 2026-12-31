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
called    A function with no name. It is made each time, and not always called.
shared    2 labels with the same steps. One of them is `default`.
beside    The value always has the label beside `default`. So `default` is never
          reached, and a count of the steps would say that it is.
open_ways A switch with no `default` has a branch for each other value.
TYPES     What stands outside of the functions: a field with a start value, a
          constructor that calls `base`, and one that calls `this`. The machine
          has a processor, so MANY is always true.
"""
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


def shared(spot, leaf, tested, value='total % 5', known=None):
    spots = [spot() for _ in range(4)]
    labels = ['case 0:', 'case 1:', 'case 2:', 'default:']
    rows = [('    ' + label, ('case', one)) for label, one in zip(labels, spots)]

    def ran(model, a, total):
        at = min(total % 5, 3) if known is None else known
        model.tested(spots[at], True)
        return total + 2 + at // 2
    ends = [[('        total += %d;' % count,), ('        break;',)] for count in (2, 3)]
    return [('switch (%s) {' % value,), *rows[:2], *ends[0], *rows[2:], *ends[1], ('}',)], ran


def beside(spot, leaf, tested):
    return shared(spot, leaf, tested, 'total % 1 + 2', 2)


def open_ways(spot, leaf, tested):
    label, past = spot(), spot()

    def ran(model, a, total):
        model.tested(label if total % 5 == 1 else past, True)
        return total + (2 if total % 5 == 1 else 0)
    return [('switch (total % 5) {', ('past', past)), ('    case 1:', ('case', label)), ('        total += 2;',),
            ('        break;',), ('}',)], ran


KINDS = fallback, member, kept, called, shared, beside, open_ways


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
            model.tested(one, True)
        return total + 2 + (1 if model.tested(passed, a % 5 < 2) else 2)
    return rows, ('lines', [('total += new Whole( a ).All + Start;',)], ran)

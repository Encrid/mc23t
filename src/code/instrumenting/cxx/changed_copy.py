# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copy lets the writers of C change the sources of C++. FORMS holds what
C++ writes in a different way.

TOP        A constant expression can hold a probe, so the probes are constexpr.
           They count only at run time.
MAP        With the library of C++, the type of <stdatomic.h> has a name of its
           own and the same bytes.
WRAPS      selected repeats the constant after its probe. runtime hides the
           word consteval.
CONDITION  A header of only concepts has && too, and needs no probe.
"""
import re

from instrumenting.c import changed_copy as copy_of_c
from instrumenting.c.language_forms import Forms
from instrumenting.cxx import branch_probes, calls_in_cxx

BUILT, DROPPED, HOLD = copy_of_c.BUILT, copy_of_c.DROPPED, copy_of_c.HOLD
QUIET = '#pragma clang diagnostic push\n#pragma clang diagnostic ignored "-Weverything"\n'
TOP = QUIET + r'''#ifdef __wasm__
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
[[maybe_unused]] static constexpr bool %(p)s(bool c, unsigned id)
{
    unsigned %(p)sk = 2u * id + (c ? 1u : 0u);

    if (!__builtin_is_constant_evaluated() && !%(p)sat[%(p)sk])
        %(p)sat[%(p)sk] = 1;
    return (c);
}
[[maybe_unused]] static constexpr void %(p)shit_(unsigned id)
{
    (void)%(p)s(true, id);
}
template <typename item_t, __SIZE_TYPE__ size>
struct %(p)sitems_t {
    item_t *first;
    unsigned id;
    struct at_t {
        item_t *at;
        unsigned id;
        constexpr bool operator!=(const at_t &end) const { return (%(p)s(at != end.at, id)); }
        constexpr void operator++() { at++; }
        constexpr item_t &operator*() const { return (*at); }
    };
    constexpr at_t begin() const { return {first, id}; }
    constexpr at_t end() const { return {first + size, id}; }
};
template <typename item_t, __SIZE_TYPE__ size>
constexpr %(p)sitems_t<item_t, size> %(p)sitems_(item_t (&all)[size], unsigned id)
{
    return {all, id};
}
#pragma clang diagnostic pop
'''
MAP = '#ifndef __wasm__\n' + QUIET + r'''#include "%(runtime)s/branches.h"
[[gnu::constructor]] static void %(p)smap(void)
{
    _Atomic unsigned char *%(p)sall = (_Atomic unsigned char *)c23_branches_keep_own(
        (const unsigned char *)%(p)shits, %(start)du, %(bits)du);

    if (%(p)sall)
        %(p)sat = %(p)sall;
}
#pragma clang diagnostic pop
#endif
'''
WRAPS = {'condition': ('%(p)s(static_cast<bool>(', '), %(n)d)'), 'items': ('%(p)sitems_(', ', %(n)d)'),
         'selected': ('(void)(', '); %(t)s'), 'runtime': ('constexpr /*', '*/'),
         'unsaid': ('/* ', ' */')}
CONDITION = re.compile(rb'\b(?:if(?:\s+constexpr)?|while|for|switch)\s*\(|&&|\|\||\?')
FORMS = Forms('cxx', ('.h', '.hpp'), 'c23b_x%d_', calls_in_cxx.OWN, calls_in_cxx.ASKED, branch_probes.walked,
              calls_in_cxx.calls_found, calls_in_cxx.worded, TOP, MAP, WRAPS, CONDITION)


def changed_copy(config, values, change):
    return copy_of_c.changed_copy(config, values, change, FORMS)

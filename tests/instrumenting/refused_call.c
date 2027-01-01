/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

refused_call.c calls the code of runtime/c as a wrapper of refused_calls.py
does. It is built for a program and for a wasm module, so each check reads both
parts of that code. c.toml of .toolchain makes archives of it and links none.
A module has no entry and names its exports. The rule wasm_modules links the
runtime in that form, also for a refused call.

allocate    The wrapper of a call with 1 result, without the call.

===============================================================================
*/
#include <stdatomic.h>
#include <stdint.h>

#include "refused.h"

int32_t allocate(int32_t size, atomic_int_least64_t *ended)
{
    mtc_refused_t own = { .ended = ended, .turn = -1 };
    atomic_int_least64_t count = 0;
    int64_t counted = 0;

    if (mtc_refused_is_turn(&own))
        own.is_own = mtc_plan_is_for(" module ");
    mtc_plan_require(!mtc_plan_is_named(" malloc:"), "malloc has 1 result");
    mtc_refused_begin(&own, "a.c:allocate:malloc", "", "malloc has 1 result");
    if (mtc_refused_count(&own, &count, &counted) == 1 ||
        mtc_refused_is_now("a.c:allocate:malloc", ""))
        mtc_plan_tell();
    mtc_refused_end(&own, "a.c:allocate:malloc", "malloc");
    return (size);
}

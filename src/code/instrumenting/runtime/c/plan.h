/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

plan.h reads the plan of a case: which calls must fail. A case or a sweep
writes it, and places.h has its rows. A program can change its plan while it
runs.

plan_system.h and plan_wasm.h have the same 5 functions. One gives the plan, or
nullptr if the case has none. One gives the place after a key, and one the
number there, or 0. One tells if the plan is for 1 of these parts, each with a
space before it and after it. A plan with no part is for all. The last one ends
the program with a text, if the plan names something that the code does not
have.

mtc_plan_is_named    It tells if the plan has the key.
mtc_plan_tell        A sweep goes on only if a call was refused in this turn.

===============================================================================
*/
#ifndef MTC_PLAN_H
    #define MTC_PLAN_H

    #ifdef __wasm__
        #include "plan_wasm.h"
    #else
        #include "plan_system.h"
    #endif

[[nodiscard]] static inline bool mtc_plan_is_named(const char *key)
{
    const char *plan = mtc_plan_get();

    return (plan && mtc_plan_find(plan, key) != nullptr);
}

static inline void mtc_plan_tell(void)
{
    char *plan = mtc_plan_get();
    const char *after = plan ? mtc_plan_find(plan, " told=") : nullptr;

    if (after && *after == '0')
        plan[after - plan] = '1';
}

#endif

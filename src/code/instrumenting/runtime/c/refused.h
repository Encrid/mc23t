/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

refused.h makes a call fail where the plan of a case asks for it. The layer of
refused_calls.py calls it in the copy of each source, before a call and after
it.

c23_refused_t         What 1 source knows. ended is the number of the calls
                      that a hold counts, for the whole program. turn is the
                      turn of the sweep that the numbers of the source are
                      from. Only a call of the part of the plan has a number.
c23_refused_begin     A call comes to its place. The program ends with the text
                      if c23_places_begin tells that the plan is wrong.
c23_refused_is_now    It tells if the plan refuses the call here.
c23_refused_end       The call has ended.
c23_refused_is_turn   A new turn of the sweep began, so the source reads its
                      numbers again.
c23_refused_count     It gives the number of the call, or -1. Each turn counts
                      from 1.

===============================================================================
*/
#ifndef C23_REFUSED_H
    #define C23_REFUSED_H

    #include <stdatomic.h>
    #include <stdint.h>

    #include "places.h"
    #include "plan.h"
    #ifdef __wasm__
        #include "places_wasm.h"
    #else
        #include "places_hold.h"
        #include "places_told.h"
    #endif

typedef struct {
    atomic_int_least64_t *ended;
    int64_t turn;
    bool is_own;
} c23_refused_t;

static inline void c23_refused_begin(const c23_refused_t *own,
    const char *place, const char *results, const char *said)
{
    char *plan = c23_plan_get();
    bool fits = !plan || c23_places_begin(plan, place, results);
    int64_t times = 0;

    if (plan)
        c23_places_tell(plan);
    c23_plan_require(fits, said);
    if (plan)
        times = c23_places_get_times(plan, place);
    if (times)
        c23_places_tell(plan);
    while (atomic_load_explicit(own->ended, memory_order_acquire) < times)
        c23_system_give_turn();
}

[[nodiscard]] static inline bool c23_refused_is_now(const char *place,
    const char *result)
{
    char *plan = c23_plan_get();
    bool refused = plan && c23_places_refuse(plan, place, result);

    if (refused)
        c23_places_tell(plan);
    return (refused);
}

static inline void c23_refused_end(const c23_refused_t *own, const char *place,
    const char *call)
{
    char *plan = c23_plan_get();
    int64_t ended = 0;

    if (!plan)
        return;
    c23_places_end(plan, place);
    if (c23_places_is_until(plan, call))
        ended = atomic_fetch_add_explicit(own->ended, 1, memory_order_acq_rel);
    c23_plan_require(ended >= 0, "the number of a hold is too large\n");
}

[[nodiscard]] static inline bool c23_refused_is_turn(c23_refused_t *own)
{
    int64_t now = c23_plan_get_number(" turn=");
    bool begins = now != own->turn;

    own->turn = now;
    return (begins);
}

[[nodiscard]] static inline int64_t c23_refused_count(const c23_refused_t *own,
    atomic_int_least64_t *count, int64_t *counted)
{
    if (own->turn != *counted) {
        *counted = own->turn;
        atomic_store_explicit(count, 0, memory_order_release);
    }
    if (!own->is_own)
        return (-1);
    return (atomic_fetch_add_explicit(count, 1, memory_order_acq_rel) + 1);
}

#endif

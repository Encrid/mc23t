/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_state.h changes the state of a row. The state is 1 sign in the text of
the plan. So each file, thread and shared library of a program sees it. A host
can read it in the memory of a wasm module:

    @       No call came to the place.
    +       A call came to the place, and no line tells it.
    -       A line tells it.
    !       The row has ended, and no line tells it.
    |       A line tells it.

mtc_places_come         A call came to the place.
mtc_places_finish       The row has ended. It never starts again.
mtc_places_is_ended     It tells if the row has ended.

===============================================================================
*/
#ifndef MTC_PLACES_STATE_H
    #define MTC_PLACES_STATE_H

    #include <stdatomic.h>

    #include "places_row.h"

static inline void mtc_places_come(const mtc_places_row_t *row)
{
    char was = '@';

    while (was == '@' && !atomic_compare_exchange_weak_explicit(row->state,
        &was, '+', memory_order_acq_rel, memory_order_acquire))
        ;
}

static inline void mtc_places_finish(const mtc_places_row_t *row)
{
    char was = '@';

    while (was != '!' && was != '|' && !atomic_compare_exchange_weak_explicit(
        row->state, &was, '!', memory_order_acq_rel, memory_order_acquire))
        ;
}

[[nodiscard]] static inline bool mtc_places_is_ended(
    const mtc_places_row_t *row)
{
    char state = atomic_load_explicit(row->state, memory_order_acquire);

    return (state == '!' || state == '|');
}

#endif

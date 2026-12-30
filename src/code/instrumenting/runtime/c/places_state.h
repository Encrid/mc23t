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

c23_places_come         A call came to the place.
c23_places_finish       The row has ended. It never starts again.
c23_places_is_ended     It tells if the row has ended.

===============================================================================
*/
#ifndef C23_PLACES_STATE_H
    #define C23_PLACES_STATE_H

    #include "places_row.h"

static inline void c23_places_come(const c23_places_row_t *row)
{
    char was = '@';

    while (was == '@' && !__atomic_compare_exchange_n(row->state, &was, '+',
        true, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
        ;
}

static inline void c23_places_finish(const c23_places_row_t *row)
{
    char was = '@';

    while (was != '!' && was != '|' && !__atomic_compare_exchange_n(
        row->state, &was, '!', true, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
        ;
}

[[nodiscard]] static inline bool c23_places_is_ended(
    const c23_places_row_t *row)
{
    char state = __atomic_load_n(row->state, __ATOMIC_ACQUIRE);

    return (state == '!' || state == '|');
}

#endif

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places.h follows the calls at the places that a case names. A place is
<file>:<function that makes the call>:<call>. The file has no call of the
system, so that a copy for wasm can include it.

The plan has these rows, with a space before each one. The number joins the
rows of 1 line of the case:

    at@<place>=<number>             Each call there is refused. The place of a
                                    call with named results ends with
                                    :<result>.
    trap@<place>=<number>           No call may come there. The call goes on.
    after@<place>=<number>          The other row of this number starts when a
                                    call at this place has ended.
    hold@<place>=<number>           Each call there waits: places_hold.h.
    until@<call>=<number>           It waits for this call.
    @times=<number>                 It waits until so many have ended.

c23_places_is_started   The row can act.
c23_places_arrive       It changes the row if it names the place.
c23_places_begin        A call comes to its place. It gives false if the plan
                        asks for a result that no such call gives.
c23_places_refuse       It tells if the call gives this result now.
c23_places_end          The call has ended.

===============================================================================
*/
#ifndef C23_PLACES_H
    #define C23_PLACES_H

    #include "places_result.h"
    #include "places_row.h"
    #include "places_state.h"

[[nodiscard]] static inline bool c23_places_is_started(char *plan,
    const c23_places_row_t *of)
{
    c23_places_row_t row = c23_places_get_row(plan);

    for (; *row.word; row = c23_places_get_row(row.next))
        if (c23_places_is(&row, "after") && c23_places_is_joined(&row, of))
            return (c23_places_is_ended(&row));
    return (true);
}

static inline void c23_places_arrive(char *plan, const c23_places_row_t *row,
    const char *place)
{
    if (!c23_places_match(row, place) || c23_places_is(row, "hold"))
        return;
    c23_places_come(row);
    if (c23_places_is(row, "trap") && c23_places_is_started(plan, row))
        c23_places_finish(row);
}

[[nodiscard]] static inline bool c23_places_begin(char *plan,
    const char *place, const char *results)
{
    c23_places_row_t row = c23_places_get_row(plan);
    bool fits = true;

    for (; *row.word; row = c23_places_get_row(row.next)) {
        fits = fits && c23_places_fits(&row, place, results);
        c23_places_arrive(plan, &row, place);
    }
    return (fits);
}

[[nodiscard]] static inline bool c23_places_refuse(char *plan,
    const char *place, const char *result)
{
    c23_places_row_t row = c23_places_get_row(plan);

    while (*row.word && !(c23_places_asks(&row, place, result)
        && c23_places_is_started(plan, &row)))
        row = c23_places_get_row(row.next);
    if (*row.word)
        c23_places_finish(&row);
    return (*row.word != '\0');
}

static inline void c23_places_end(char *plan, const char *place)
{
    c23_places_row_t row = c23_places_get_row(plan);

    for (; *row.word; row = c23_places_get_row(row.next))
        if (c23_places_match(&row, place) && c23_places_is(&row, "after"))
            c23_places_finish(&row);
}

#endif

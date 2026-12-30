/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_hold.h lets a call wait until another call has ended so many times. The
rows of a hold stand in places.h. A wasm module has no second thread, so it
does not have this file. Then no line tells that the place ran, and the case
fails.

c23_places_get_times    How many calls the hold of the place waits for. It is 0
                        for a place with no hold.
c23_places_is_until     It tells if a hold waits for this call.

===============================================================================
*/
#ifndef C23_PLACES_HOLD_H
    #define C23_PLACES_HOLD_H

    #include <assert.h>
    #include <stdint.h>
    #include <stdlib.h>

    #include "places_row.h"
    #include "places_state.h"

[[nodiscard]] static inline int64_t c23_places_get_times(char *plan,
    const char *place)
{
    c23_places_row_t row = c23_places_get_row(plan);
    int64_t times = 0;
    bool waits = false;

    assert(plan != place);
    for (; *row.word; row = c23_places_get_row(row.next)) {
        if (c23_places_match(&row, place) && c23_places_is(&row, "hold")) {
            c23_places_come(&row);
            waits = true;
        }
        if (c23_places_is(&row, "") && c23_places_match(&row, "times"))
            times = atoll(row.equals + 1);
    }
    return (waits ? times : 0);
}

[[nodiscard]] static inline bool c23_places_is_until(char *plan,
    const char *call)
{
    c23_places_row_t row = c23_places_get_row(plan);

    for (; *row.word; row = c23_places_get_row(row.next))
        if (c23_places_match(&row, call) && c23_places_is(&row, "until"))
            return (true);
    return (false);
}

#endif

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_result.h finds the result that a row of the plan asks for.

c23_places_is_name      name starts with the text from at to end, and a space
                        or nothing follows it there.
c23_places_is_result    results is nullptr for a call that gives nothing. It
                        is empty for a call whose result has no name. Else each
                        name has a space before it. at is the length of the
                        place without the result.
c23_places_asks         The row refuses a call at this place, with 1 of these
                        results.
c23_places_fits         The row does not ask for a result that is not there.

===============================================================================
*/
#ifndef C23_PLACES_RESULT_H
    #define C23_PLACES_RESULT_H

    #include "places_row.h"

[[nodiscard]] static inline bool c23_places_is_name(const char *name,
    const char *at, const char *end)
{
    while (at < end && *name == *at) {
        name++;
        at++;
    }
    return (at == end && (!*name || *name == ' '));
}

[[nodiscard]] static inline bool c23_places_is_result(
    const c23_places_row_t *row, size_t at, const char *results)
{
    const char *said = row->state + 1 + at;

    if (!results || !*results || said == row->equals)
        return (results && !*results && said == row->equals);
    for (; *results; results++)
        if (*results == ' '
            && c23_places_is_name(results + 1, said + 1, row->equals))
            return (true);
    return (false);
}

[[nodiscard]] static inline bool c23_places_asks(const c23_places_row_t *row,
    const char *place, const char *results)
{
    size_t length = c23_places_match(row, place);

    return (length && c23_places_is(row, "at")
        && c23_places_is_result(row, length, results));
}

[[nodiscard]] static inline bool c23_places_fits(const c23_places_row_t *row,
    const char *place, const char *results)
{
    return (!c23_places_match(row, place) || !c23_places_is(row, "at")
        || c23_places_asks(row, place, results));
}

#endif

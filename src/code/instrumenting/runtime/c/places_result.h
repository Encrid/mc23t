/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_result.h finds the result that a row of the plan asks for.

mtc_places_is_name      name starts with the text from at to end, and a space
                        or nothing follows it there.
mtc_places_is_result    results is nullptr for a call that gives nothing. It
                        is empty for a call whose result has no name. Else each
                        name has a space before it. at is the length of the
                        place without the result.
mtc_places_asks         The row refuses a call at this place, with 1 of these
                        results.
mtc_places_fits         The row does not ask for a result that is not there.

===============================================================================
*/
#ifndef MTC_PLACES_RESULT_H
    #define MTC_PLACES_RESULT_H

    #include "places_row.h"

[[nodiscard]] static inline bool mtc_places_is_name(const char *name,
    const char *at, const char *end)
{
    while (at < end && *name == *at) {
        name++;
        at++;
    }
    return (at == end && (!*name || *name == ' '));
}

[[nodiscard]] static inline bool mtc_places_is_result(
    const mtc_places_row_t *row, size_t at, const char *results)
{
    const char *said = row->place + at;

    if (!results || !*results || said == row->equals)
        return (results && !*results && said == row->equals);
    for (; *results; results++)
        if (*results == ' '
            && mtc_places_is_name(results + 1, said + 1, row->equals))
            return (true);
    return (false);
}

[[nodiscard]] static inline bool mtc_places_asks(const mtc_places_row_t *row,
    const char *place, const char *results)
{
    size_t length = mtc_places_match(row, place);

    return (length && mtc_places_is(row, "at")
        && mtc_places_is_result(row, length, results));
}

[[nodiscard]] static inline bool mtc_places_fits(const mtc_places_row_t *row,
    const char *place, const char *results)
{
    return (!mtc_places_match(row, place) || !mtc_places_is(row, "at")
        || mtc_places_asks(row, place, results));
}

#endif

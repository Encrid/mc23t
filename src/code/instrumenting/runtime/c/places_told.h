/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_told.h writes what happened at the places of a plan into the file that
MTC_PLACES names. A copy for a system uses it after each new state.

    ran <place>         A call came to the place. The line has no :<result>,
                        and it can come more than 1 time.
    refused <number>    The first call that the row refuses.
    trapped <number>    The first call that comes to the trap.

mtc_places_say          A line goes out with 1 write, since another program
                        can write into the same file.
mtc_places_get_length   A : divides the parts of a place. The name of a
                        function can have ::, and this divides nothing.
mtc_places_tell         It writes the lines of all states that no line tells.
                        A host calls it with the plan of a module, before the
                        memory of the instance goes.
mtc_places_give         It writes the plan of the case into the area of a
                        module. If the plan is larger than room, it writes
                        nothing and gives false.

===============================================================================
*/
#ifndef MTC_PLACES_TOLD_H
    #define MTC_PLACES_TOLD_H

    #include <assert.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>
    #include <string.h>

    #include "places_row.h"
    #include "system.h"

static constexpr size_t MTC_PLACES_LINE = 1024u;

static inline void mtc_places_say(const char *word, const char *text,
    size_t length)
{
    const char *into = getenv("MTC_PLACES");
    char line[MTC_PLACES_LINE];
    size_t at = 0;

    assert(word != text);
    if (!into)
        return;
    for (; word[at]; at++)
        line[at] = word[at];
    if (length > sizeof(line) - at - 1u)
        abort();
    for (size_t i = 0; i < length; i++)
        line[at++] = text[i];
    line[at++] = '\n';
    if (!mtc_system_append(into, line, at))
        abort();
}

[[nodiscard]] static inline size_t mtc_places_get_length(
    const mtc_places_row_t *row)
{
    const char *at = row->place;
    int32_t parts = 0;

    assert(row->equals >= at);
    for (; at < row->equals; at++) {
        if (*at == ':' && at[1] == ':')
            at++;
        else if (*at == ':' && ++parts == 3)
            break;
    }
    return ((size_t)(at - row->place));
}

static inline void mtc_places_tell(char *plan)
{
    mtc_places_row_t row = mtc_places_get_row(plan);

    assert(plan != nullptr);
    for (; *row.word; row = mtc_places_get_row(row.next)) {
        char was = atomic_load_explicit(row.state, memory_order_acquire);
        char now = was == '+' ? '-' : '|';

        if ((was != '+' && was != '!')
            || !atomic_compare_exchange_strong_explicit(row.state, &was, now,
                memory_order_acq_rel, memory_order_acquire))
            continue;
        mtc_places_say("ran ", row.place, mtc_places_get_length(&row));
        if (now == '|' && !mtc_places_is(&row, "after"))
            mtc_places_say(mtc_places_is(&row, "at") ? "refused " : "trapped ",
                row.equals + 1, (size_t)(row.next - row.equals - 1));
    }
}

[[nodiscard]] static inline bool mtc_places_give(char *plan, size_t room)
{
    const char *texts[] = {getenv("MTC_FAIL"), getenv("MTC_FAIL_PART")};
    size_t at = 0;

    assert(plan != nullptr);
    for (size_t i = 0; i < 2u; i++)
        at += (texts[i] ? strlen(texts[i]) : 0u) + 1u;
    if (at > room)
        return (false);
    at = 0;
    for (size_t i = 0; i < 2u; i++) {
        for (const char *from = texts[i]; from && *from; from++)
            plan[at++] = *from;
        plan[at++] = '\0';
    }
    return (true);
}

#endif

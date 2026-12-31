/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_row.h reads 1 row of the plan that a case gives in C23_FAIL:
<word><state><place>=<number>. It needs no library, so the code of a wasm
module can have it too. places_state.h has the signs of the state.

c23_places_row_t        place is after the sign of the state, and next is after
                        the row. If the row has no place, equals is before it.
c23_places_get_row      The word is empty after the last row.
c23_places_is           The row has this word and a place.
c23_places_match        It gives the length of the place. It gives 0 for
                        another place. The place of a row can have :<result>
                        at its end.
c23_places_is_joined    Both rows have the same number.

===============================================================================
*/
#ifndef C23_PLACES_ROW_H
    #define C23_PLACES_ROW_H

    #include <stdatomic.h>
    #include <stddef.h>

typedef struct {
    const char *word;
    atomic_char *state;
    const char *place;
    const char *equals;
    char *next;
} c23_places_row_t;

[[nodiscard]] static inline c23_places_row_t c23_places_get_row(char *text)
{
    c23_places_row_t row = {};

    static_assert('z' - 'a' == 25, "the letters stand in 1 range");
    static_assert(sizeof(*row.state) == 1, "the state is 1 sign of the text");
    while (*text == ' ')
        text++;
    row.word = text;
    while (*text >= 'a' && *text <= 'z')
        text++;
    row.state = (atomic_char *)(void *)text;
    row.place = text + 1;
    row.equals = text;
    for (; *text && *text != ' '; text++)
        if (*text == '=')
            row.equals = text;
    row.next = text;
    return (row);
}

[[nodiscard]] static inline bool c23_places_is(const c23_places_row_t *row,
    const char *word)
{
    const char *at = row->word;

    while (*word && *at == *word) {
        at++;
        word++;
    }
    return (!*word && at + 1 == row->place && row->equals >= row->place);
}

[[nodiscard]] static inline size_t c23_places_match(
    const c23_places_row_t *row, const char *place)
{
    const char *at = row->place;

    while (*place && at < row->equals && *at == *place) {
        at++;
        place++;
    }
    if (*place || (at < row->equals && *at != ':'))
        return (0);
    return (at < row->next ? (size_t)(at - row->place) : 0);
}

[[nodiscard]] static inline bool c23_places_is_joined(
    const c23_places_row_t *row, const c23_places_row_t *other)
{
    const char *at = row->equals;
    const char *mine = other->equals;

    while (at < row->next && mine < other->next && *at == *mine) {
        at++;
        mine++;
    }
    return (at == row->next && mine == other->next);
}

#endif

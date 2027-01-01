/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

counts.h writes the counts of 1 file of the code into the file of the leaks of
a case. test --leaks puts it into the code, and a host of wasm modules calls it
for each chunk of counts.

MTC_COUNTS_ROOM         The size of the line, for the length of the path and
                        the number of counts. A count has 20 characters at
                        most.
mtc_counts_put_number   It gives the place after the number.
mtc_counts_put_path     It gives the place after the path.
mtc_counts_put_line     It writes the line into the file, and sets its end. A
                        file with counts also tells with it that its program
                        or library began. So a run knows of counts that never
                        come.
mtc_counts_write        The line is the path, then each count after a space. If
                        MTC_LEAKS is not set, it writes nothing.
mtc_counts_keep         The same for a host. It tells if MTC_LEAKS is set.

===============================================================================
*/
#ifndef MTC_COUNTS_H
    #define MTC_COUNTS_H

    #include <assert.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>

    #include "system.h"

    #define MTC_COUNTS_ROOM(length, slots) ((length) + 2 + 22 * (slots))

[[nodiscard]] static inline size_t mtc_counts_put_number(char *line, size_t at,
    int64_t n)
{
    char digits[24];
    uint64_t left = n < 0 ? 0ull - (uint64_t)n : (uint64_t)n;
    size_t count = 0;

    assert(line != nullptr);
    if (n < 0)
        line[at++] = '-';
    do {
        digits[count++] = (char)('0' + left % 10u);
        left /= 10u;
    } while (left);
    while (count)
        line[at++] = digits[--count];
    return (at);
}

[[nodiscard]] static inline size_t mtc_counts_put_path(char *line,
    const char *path)
{
    size_t at = 0;

    assert(line != path);
    for (; path[at]; at++)
        line[at] = path[at];
    return (at);
}

static inline void mtc_counts_put_line(const char *into, char *line, size_t at)
{
    assert(line != nullptr);
    line[at++] = '\n';
    if (!mtc_system_append(into, line, at))
        mtc_system_stop("write its counts: ", into);
}

static inline void mtc_counts_write(char *line, const char *path,
    const atomic_int_least64_t *counts, size_t slots)
{
    const char *into = getenv("MTC_LEAKS");
    size_t at = mtc_counts_put_path(line, path);

    static_assert(sizeof(*counts) == sizeof(int64_t), "a count has 8 bytes");
    for (size_t i = 0; i < slots; i++) {
        line[at++] = ' ';
        at = mtc_counts_put_number(line, at,
            atomic_load_explicit(&counts[i], memory_order_relaxed));
    }
    if (into)
        mtc_counts_put_line(into, line, at);
}

[[nodiscard]] static inline bool mtc_counts_keep(char *line, const char *path,
    const atomic_int_least64_t *counts, size_t slots)
{
    mtc_counts_write(line, path, counts, slots);
    return (getenv("MTC_LEAKS") != nullptr);
}

#endif

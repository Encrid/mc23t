/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

rows.h turns a test program that reads its arguments into the program of a
table: 1 line of the input is 1 row. The program calls rows_run from main and
defines rows_run_row, which has the arguments and the result of main.

rows_run_row    The program defines it. Each row starts from a clean state, so
                it sets again each variable that a row before it changed. If
                it calls exit, no row after it has an answer. held is the
                pointer that main gave to rows_run, so the state of the program
                needs no global variable.
ROWS_WORDS      A row has at most 61 words of its own.
rows_split      The word "" is an empty argument.
rows_refuse     The calls of 1 mark have a comma between them.
rows_mark       +refuse <function>=<number> at the start of a row makes that
                call of the function fail in this row only. Another word that
                begins with + is an argument.
rows_run        Writes "row <n>:" before a row, then "status <result>" and
                "row <n> done". The runner cuts the answers at these lines.

===============================================================================
*/
#ifndef ROWS_H
    #define ROWS_H

    #include <assert.h>

    #include "sweep.h"

constexpr int32_t ROWS_WORDS = 64;
constexpr int32_t ROWS_LINE = 16'384;

[[nodiscard]] int32_t rows_run_row(void *held, int32_t count,
    char **words);

[[nodiscard]] static inline int32_t rows_split(char *line, char **words)
{
    char *word = strtok(line, " \t\r\n");
    int32_t count = 0;

    while (word && count < ROWS_WORDS - 2) {
        words[count++] = strcmp(word, "\"\"") ? word : word + 2;
        word = strtok(nullptr, " \t\r\n");
    }
    return (count);
}

static inline void rows_refuse(char *calls, bool on)
{
    char *comma = strchr(calls, ',');

    while (comma) {
        *comma = ' ';
        comma = strchr(comma, ',');
    }
    sweep_plan(on ? calls : "");
}

[[nodiscard]] static inline int32_t rows_mark(char **words, int32_t count,
    bool on, char **given)
{
    static char name[] = "row";
    int32_t at = 0;

    assert(words != nullptr);
    while (at + 1 < count && !strcmp(words[at], "+refuse")) {
        rows_refuse(words[at + 1], on);
        at += 2;
    }
    for (int32_t i = at; given && i < count; i++)
        given[i - at + 1] = words[i];
    if (given) {
        given[0] = name;
        given[count - at + 1] = nullptr;
    }
    return (count - at + 1);
}

[[nodiscard]] static inline int32_t rows_run(void *held)
{
    static char line[ROWS_LINE];
    char *words[ROWS_WORDS];
    char *given[ROWS_WORDS];
    int32_t count;
    int32_t row = 0;

    static_assert(ROWS_WORDS > 2);
    while (fgets(line, sizeof(line), stdin)) {
        printf("row %d:\n", ++row);
        (void)fflush(stdout);
        if (!strchr(line, '\n') && !feof(stdin))
            return (printf("a row is too long\n"), 1);
        count = rows_split(line, words);
        printf("status %d\n", rows_run_row(held,
            rows_mark(words, count, true, given), given));
        printf("row %d done\n", row);
        (void)rows_mark(words, count, false, nullptr);
        (void)fflush(stdout);
    }
    return (0);
}

#endif

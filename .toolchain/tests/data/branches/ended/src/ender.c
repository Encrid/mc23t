/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cuts.h"

#define WRAP(c) (c)
#define PICK(c) c ? 0 : 1
#define MAKE(name, word) static void name(void) { puts(word); }

MAKE(started, "started")

constexpr bool LOUD = false;
enum { LOWEST = 1 };

int main(int count, char **words)
{
#ifdef STEADY
    constexpr int level = 2;
#else
    int level = count;
#endif

    started();
    if (LOUD || LOWEST > 1)
        puts("loud");
    if (level > LOWEST)
        puts("more");
    if (WRAP(count > 1) && !strcmp(words[1], "exit"))
        _Exit(1);
    if (WRAP(count > 1) && !(NO_ABORT && count > 2))
        abort();
    return (PICK(count));
}

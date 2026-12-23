/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WRAP(c) (c)
#define PICK(c) c ? 0 : 1
#define MAKE(name, word) static void name(void) { puts(word); }

MAKE(started, "started")

int main(int count, char **words)
{
    started();
    if (WRAP(count > 1) && !strcmp(words[1], "exit"))
        _Exit(1);
    if (WRAP(count > 1))
        abort();
    return (PICK(count));
}

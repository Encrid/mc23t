// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only
#include <stdio.h>

#define MAKE(name, word) static void name(void) { puts(word); }

MAKE(first, "first")
MAKE(second, "second")

int main(int argc, char **argv)
{
    (void)argv;
    first();
    if (argc > 1)
        second();
    return (0);
}

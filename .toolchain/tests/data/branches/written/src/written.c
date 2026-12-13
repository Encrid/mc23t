// Copyright (C) 2026 Enkrid
//
// Under the GNU Affero General Public License, version 3 only: see license.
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

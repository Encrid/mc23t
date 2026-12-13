/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>
#include <string.h>

#include "things.h"

int main(int argc, char **argv)
{
    void *thing = open_thing(8);

    if (argc < 2 || strcmp(argv[1], "kept"))
        close_thing(thing);
    printf("done\n");
    return (0);
}

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "smashed.h"

static uint32_t smash_here(uint32_t len)
{
    char buffer[16] = {0};
    char *volatile place = buffer;

    for (uint32_t at = 0; at < len; at++)
        place[at] = 'x';
    return ((uint32_t)buffer[0]);
}

int main(int count, char **args)
{
    uint32_t len;

    if (count != 3)
        return (2);
    len = (uint32_t)strtoul(args[2], nullptr, 10);
    printf("%s: %u\n", args[1], strcmp(args[1], "library") ? smash_here(len) : smash(len));
    printf("returned\n");
    return (0);
}

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "take.h"

bool take_one(void)
{
    char *one = malloc(8);
    bool taken = one != nullptr;

    free(one);
    return (taken);
}

bool take_two(void)
{
    char *one = malloc(8);
    char *two = one ? malloc(8) : nullptr;
    bool taken = two != nullptr;

    free(two);
    free(one);
    return (taken);
}

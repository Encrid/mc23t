/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "heap.h"

[[clang::export_name("pick")]] int pick(int x)
{
    int *kept = malloc(sizeof(*kept));
    int picked;

    if (!kept)
        return (-1);
    *kept = x;
    picked = *kept > 0 ? 1 : 0;
    free(kept);
    return (picked);
}

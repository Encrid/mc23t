/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

static char *held;

int chunk_make(void)
{
    held = malloc(32);
    return (held != nullptr);
}

void chunk_drop(void)
{
    free(held);
    held = nullptr;
}

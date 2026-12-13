/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "grab.h"
#include "pool.h"

void *pool_take(void)
{
    return (malloc(16));
}

note_t *pool_refuse(int ok)
{
    return (ok ? note_new() : nullptr);
}

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "things.h"

static void *made(int size)
{
    return (malloc((size_t)size));
}

static void freed(void *thing)
{
    free(thing);
}

open_thing_t open_thing = made;
close_thing_t close_thing = freed;

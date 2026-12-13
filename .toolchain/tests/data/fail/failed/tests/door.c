/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdarg.h>
#include <stdio.h>

#include "failed.h"

static bool opened;

int door_open(void)
{
    opened = true;
    return (0);
}

bool door_lock(void)
{
    return (opened);
}

void door_shut(void)
{
    opened = false;
}

[[gnu::format(printf, 1, 2)]] int say(const char *format, ...)
{
    va_list list;
    int written = 0;

    va_start(list, format);
    written = vprintf(format, list);
    va_end(list);
    return (written);
}

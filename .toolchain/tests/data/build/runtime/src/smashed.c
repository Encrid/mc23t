/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "smashed.h"

uint32_t smash(uint32_t len)
{
    char buffer[16] = {0};
    char *volatile place = buffer;

    for (uint32_t at = 0; at < len; at++)
        place[at] = 'x';
    return ((uint32_t)buffer[0]);
}

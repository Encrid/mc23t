/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "held.h"

void worker(void)
{
    if (wait_turn())
        puts("worker refused");
    puts("worker");
    fflush(stdout);
    done();
}

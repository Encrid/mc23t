/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "held.h"

void mine(void)
{
    if (wait_turn())
        puts("main refused");
    puts("main");
    fflush(stdout);
    done();
}

int main(void)
{
    if (both())
        return (puts("no thread"), 1);
    return (0);
}

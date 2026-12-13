/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "core/core.h"

int main(void)
{
    printf("core %d\n", core_pick(1));
    printf("core %d\n", core_pick(20));
    printf("sign %d %d\n", core_sign(-1), core_sign(1));
    return (0);
}

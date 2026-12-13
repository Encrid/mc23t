/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "core/core.h"

int main(int argc, char **argv)
{
    (void)argv;
    if (argc > 1)
        printf("app many\n");
    else
        printf("app one\n");
    printf("pick %d\n", core_pick(1));
    return (0);
}

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

int defend(int value)
{
    if (value < 0)
        return (printf("guard\n"));
    return (printf("ok %d\n", value));
}

int main(int argc, char **argv)
{
    (void)argv;
    return (defend(2 - argc) < 0);
}

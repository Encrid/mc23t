/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "pointed.h"

int main(void)
{
    int value = take_value(21);

    if (value < 0) {
        printf("no value\n");
        return (1);
    }
    printf("value %d\n", value);
    return (0);
}

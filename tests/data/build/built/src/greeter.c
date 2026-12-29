/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "greet.h"
#include "system.h"

int main(void)
{
    printf("%s, on %s\n", greeting(), system_name());
    return 0;
}

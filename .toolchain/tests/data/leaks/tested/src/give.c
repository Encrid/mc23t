/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "give.h"

char *give(void)
{
    return (malloc(8));
}

void drop(char *block)
{
    free(block);
}

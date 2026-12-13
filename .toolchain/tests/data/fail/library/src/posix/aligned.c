/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "library.h"

void *aligned_block(void)
{
    return (aligned_alloc(16, 16));
}

void aligned_drop(void *block)
{
    free(block);
}

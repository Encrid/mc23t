/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <malloc.h>

#include "library.h"

void *aligned_block(void)
{
    return (_aligned_malloc(16, 16));
}

void aligned_drop(void *block)
{
    _aligned_free(block);
}

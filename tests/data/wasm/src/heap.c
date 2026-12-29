/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "heap.h"

void *malloc(size_t size)
{
    static unsigned char heap[256];
    static size_t used;

    if (size > sizeof(heap) - used)
        return (nullptr);
    used += size;
    return (heap + used - size);
}

void free([[maybe_unused]] void *at)
{
}

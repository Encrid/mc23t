/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

windows_x86_64_move.c copies a short part of memory, and gives a long one to
ntdll.dll.

A copy reads all its bytes before it writes one, so the 2 parts can overlap. It
has no loop. The first and the last word can overlap, and together they hold
each byte. A loop is a danger here, since the compiler turns it into a call of
memcpy, and memcpy then calls itself.

===============================================================================
*/
#include <assert.h>
#include <emmintrin.h>

#include "windows_x86_64.h"

static void move_bytes(uint8_t *to, const uint8_t *from, size_t len)
{
    __m128i head = len >= 4 ? _mm_loadu_si32(from) : _mm_cvtsi32_si128(*from);
    __m128i tail;
    uint8_t middle = from[len / 2];
    uint8_t last = from[len - 1];

    assert(len && len < 8);
    if (len >= 4) {
        tail = _mm_loadu_si32(from + len - 4);
        _mm_storeu_si32(to, head);
        _mm_storeu_si32(to + len - 4, tail);
    } else {
        to[0] = (uint8_t)_mm_cvtsi128_si32(head);
        to[len / 2] = middle;
        to[len - 1] = last;
    }
}

static void move_words(uint8_t *to, const uint8_t *from, size_t len)
{
    __m128i head = _mm_loadu_si64(from);
    __m128i tail = _mm_loadu_si64(from + len - 8);

    _mm_storeu_si64(to, head);
    _mm_storeu_si64(to + len - 8, tail);
}

static void move_vectors(uint8_t *to, const uint8_t *from, size_t len)
{
    size_t inner = len > 32 ? 16 : 0;
    __m128i head = _mm_loadu_si128((const __m128i *)from);
    __m128i second = _mm_loadu_si128((const __m128i *)(from + inner));
    __m128i third = _mm_loadu_si128(
        (const __m128i *)(from + len - 16 - inner));
    __m128i tail = _mm_loadu_si128((const __m128i *)(from + len - 16));

    assert(len > 16 && len <= SHORT_COPY);
    _mm_storeu_si128((__m128i *)to, head);
    _mm_storeu_si128((__m128i *)(to + inner), second);
    _mm_storeu_si128((__m128i *)(to + len - 16 - inner), third);
    _mm_storeu_si128((__m128i *)(to + len - 16), tail);
}

void *memmove(void *to, const void *from, size_t len)
{
    if (len > SHORT_COPY)
        return (move_memory(to, from, len));
    if (len > 16)
        move_vectors(to, from, len);
    else if (len >= 8)
        move_words(to, from, len);
    else if (len)
        move_bytes(to, from, len);
    return (to);
}

void *memcpy(void *to, const void *from, size_t len)
{
    return (memmove(to, from, len));
}

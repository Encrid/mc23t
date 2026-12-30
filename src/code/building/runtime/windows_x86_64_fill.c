/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

windows_x86_64_fill.c fills up to SHORT_COPY bytes itself, and lets ntdll.dll
fill more. It has no loop, for the reason of windows_x86_64_move.c.

===============================================================================
*/
#include <assert.h>
#include <emmintrin.h>

#include "windows_x86_64.h"

static void fill_words(uint8_t *to, __m128i fill, size_t len)
{
    assert(len && len <= 16);
    if (len >= 8) {
        _mm_storeu_si64(to, fill);
        _mm_storeu_si64(to + len - 8, fill);
    } else if (len >= 4) {
        _mm_storeu_si32(to, fill);
        _mm_storeu_si32(to + len - 4, fill);
    } else {
        to[0] = (uint8_t)_mm_cvtsi128_si32(fill);
        to[len / 2] = to[0];
        to[len - 1] = to[0];
    }
}

static void fill_vectors(uint8_t *to, __m128i fill, size_t len)
{
    size_t inner = len > 32 ? 16 : 0;

    _mm_storeu_si128((__m128i *)to, fill);
    _mm_storeu_si128((__m128i *)(to + inner), fill);
    _mm_storeu_si128((__m128i *)(to + len - 16 - inner), fill);
    _mm_storeu_si128((__m128i *)(to + len - 16), fill);
}

void *memset(void *to, int32_t fill, size_t len)
{
    __m128i word = _mm_set1_epi8((char)fill);

    if (len > SHORT_COPY)
        return (fill_memory(to, fill, len));
    if (len > 16)
        fill_vectors(to, word, len);
    else if (len)
        fill_words(to, word, len);
    return (to);
}

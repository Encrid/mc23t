/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "windows_x86_64.h"

[[clang::no_builtin]]
int memcmp(const void *left, const void *right, size_t len)
{
    const unsigned char *a = left;
    const unsigned char *b = right;

    for (size_t i = 0; i < len; i++)
        if (a[i] != b[i])
            return (a[i] - b[i]);
    return (0);
}

[[clang::no_builtin]]
size_t strlen(const char *text)
{
    size_t len = 0;

    while (text[len])
        len++;
    return (len);
}

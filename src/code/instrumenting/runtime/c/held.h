/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

held.h tells if a handle holds a resource. test --leaks counts only such a one,
since a call that failed took nothing.

c23_held_is     A handle is a number, a pointer or a structure. One with no
                byte but 0 holds nothing.

===============================================================================
*/
#ifndef C23_HELD_H
    #define C23_HELD_H

    #include <stddef.h>

[[nodiscard]] static inline bool c23_held_is(const void *handle, size_t size)
{
    const unsigned char *bytes = (const unsigned char *)handle;

    for (size_t i = 0; i < size; i++)
        if (bytes[i])
            return (true);
    return (false);
}

#endif

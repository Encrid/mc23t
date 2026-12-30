/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

windows_x86_64.h declares the functions of memory that each shared library of
x86_64 Windows has itself. windows_x86_64.def names the other ones, which come
from ntdll.dll.

SHORT_COPY      Up to this size, a copy here is faster than a call of the
                system. ntdll.dll needs about 2 ns more for 32 bytes. A longer
                copy is faster there.
move_memory     memmove of ntdll.dll, under the name that the .def file gives.
fill_memory     memset of ntdll.dll, in the same way.

===============================================================================
*/
#ifndef WINDOWS_X86_64_H
    #define WINDOWS_X86_64_H

    #include <stddef.h>
    #include <stdint.h>

constexpr size_t SHORT_COPY = 64;

[[nodiscard]] void *memcpy(void *to, const void *from, size_t len);
[[nodiscard]] void *memmove(void *to, const void *from, size_t len);
[[nodiscard]] void *memset(void *to, int32_t fill, size_t len);

[[nodiscard]] void *move_memory(void *to, const void *from, size_t len);
[[nodiscard]] void *fill_memory(void *to, int32_t fill, size_t len);

#endif

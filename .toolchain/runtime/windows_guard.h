/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef WINDOWS_GUARD_H
    #define WINDOWS_GUARD_H

    #include <stddef.h>
    #include <stdint.h>

extern uintptr_t __stack_chk_guard;

void __stack_chk_fail(void);

[[gnu::dllimport]] int32_t process_prng(uint8_t *data, size_t len)
    __asm__("ProcessPrng");
[[gnu::dllimport, noreturn]] void raise_fail_fast(void *record, void *context,
    uint32_t flags) __asm__("RaiseFailFastException");

#endif

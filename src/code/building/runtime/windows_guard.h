/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

windows_guard.h declares the guard of the stack of Windows, and the table of
the binary that tells Windows where the guard is.

windows_guard_t     The start of IMAGE_LOAD_CONFIG_DIRECTORY64. Only size and
                    guard have a value here. Windows reads no field after
                    size bytes.
WINDOWS_GUARD       The compiler reads it in each function with a guard. No
                    code here writes it, but Windows does.
WINDOWS_GUARD_TABLE The linker puts the table with this symbol into the header
                    of the binary.

===============================================================================
*/
#ifndef WINDOWS_GUARD_H
    #define WINDOWS_GUARD_H

    #include <stddef.h>
    #include <stdint.h>

typedef struct {
    uint32_t size;
    uint32_t before[21];
    const volatile uintptr_t *guard;
    uint64_t after[2];
} windows_guard_t;
static_assert(offsetof(windows_guard_t, guard) == 88);

extern const volatile uintptr_t WINDOWS_GUARD __asm__("__stack_chk_guard");
extern const windows_guard_t WINDOWS_GUARD_TABLE __asm__("_load_config_used");

[[noreturn]] void stop_broken_stack(void) __asm__("__stack_chk_fail");

[[noreturn]] void raise_fail_fast(void *record, void *context, uint32_t flags)
    __asm__("RaiseFailFastException");

#endif

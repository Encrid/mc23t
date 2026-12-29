/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include "windows_guard.h"

uintptr_t __stack_chk_guard = (uintptr_t)0x2b992ddfa232U;

[[gnu::constructor(101), gnu::no_stack_protector]]
static void fill_guard(void)
{
    uintptr_t guard = 0;

    process_prng((uint8_t *)&guard, sizeof(guard));
    __stack_chk_guard = guard;
}

[[noreturn]] void __stack_chk_fail(void)
{
    raise_fail_fast(nullptr, nullptr, 0);
}

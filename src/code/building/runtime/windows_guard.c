/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

windows_guard.c gives each binary of Windows its guard of the stack. zig has a
guard too, but it is the same number in each binary, so a write past a buffer
can also write the guard.

Windows fills the guard with a random number when it loads the binary, before
any code of the binary runs. It does so only if the guard has the value below,
which is the value of a guard that nobody filled.

stop_broken_stack   The compiler calls it, under the name that its header has.
                    It stops the process at once with the status 0xC0000602. No
                    handler of the program runs.

Sources:

Load Configuration  The table of the binary, and its field SecurityCookie
                    https://learn.microsoft.com/windows/win32/debug/pe-format

===============================================================================
*/
#include "windows_guard.h"

const volatile uintptr_t WINDOWS_GUARD = 0x2b992ddfa232u;

const windows_guard_t WINDOWS_GUARD_TABLE = {
    .size = sizeof(windows_guard_t),
    .guard = &WINDOWS_GUARD,
};

void stop_broken_stack(void)
{
    raise_fail_fast(nullptr, nullptr, 0);
}

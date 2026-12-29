/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdint.h>
#include <stdio.h>

extern uintptr_t __stack_chk_guard;

int main(void)
{
    printf("%llx\n", (unsigned long long)__stack_chk_guard);
    return (0);
}

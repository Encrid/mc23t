/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include "pointed.h"

int name_known(void)
{
    return (GetProcAddress(GetModuleHandleW(NULL), "take_value") != nullptr);
}

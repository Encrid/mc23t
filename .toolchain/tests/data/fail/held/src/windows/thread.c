/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <windows.h>

#include "held.h"

static DWORD WINAPI run(LPVOID arg)
{
    worker();
    return (arg != nullptr);
}

int both(void)
{
    HANDLE thread = CreateThread(nullptr, 0, run, nullptr, 0, nullptr);

    if (!thread)
        return (-1);
    mine();
    WaitForSingleObject(thread, INFINITE);
    CloseHandle(thread);
    return (0);
}

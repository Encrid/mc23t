/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef SWEEP_H
    #define SWEEP_H

    #include <assert.h>
    #include <stdint.h>
    #include <stdio.h>
    #include <stdlib.h>
    #include <string.h>

    #ifndef _WIN32

int putenv(char *text);

    #endif

static inline void sweep_plan(const char *calls)
{
    static char plan[256];
    static uint32_t turn;

    assert(calls);
    turn++;
    (void)snprintf(plan, sizeof(plan), "C23_FAIL= turn=%u %s told=0", turn,
        calls);
    #ifdef _WIN32
    _putenv(plan);
    #else
    putenv(plan);
    #endif
}

static inline void sweep_refuse(const char *call, uint32_t at)
{
    char calls[128];

    (void)snprintf(calls, sizeof(calls), "%s=%u", call, at);
    sweep_plan(calls);
}

[[nodiscard]] static inline bool sweep_is_refused(void)
{
    const char *all = getenv("C23_FAIL");

    return (all && strstr(all, " told=1") != nullptr);
}

#endif

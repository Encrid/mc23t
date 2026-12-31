/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

plan_system.h is plan.h for a program: the plan is in C23_FAIL. sweep.h tells
why it is a variable.

===============================================================================
*/
#ifndef C23_PLAN_SYSTEM_H
    #define C23_PLAN_SYSTEM_H

    #include <assert.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdio.h>
    #include <stdlib.h>
    #include <string.h>

static constexpr size_t C23_PLAN_PART = 130u;

[[nodiscard]] static inline char *c23_plan_get(void)
{
    return (getenv("C23_FAIL"));
}

[[nodiscard]] static inline const char *c23_plan_find(const char *all,
    const char *key)
{
    const char *at = all ? strstr(all, key) : nullptr;

    return (at ? at + strlen(key) : nullptr);
}

static inline void c23_plan_require(bool is_right, const char *said)
{
    assert(said != nullptr);
    if (is_right)
        return;
    if (fputs(said, stderr) < 0)
        exit(2);
    abort();
}

[[nodiscard]] static inline int64_t c23_plan_get_number(const char *key)
{
    const char *at = c23_plan_find(getenv("C23_FAIL"), key);

    return (at ? atoll(at) : 0);
}

[[nodiscard]] static inline bool c23_plan_is_for(const char *parts)
{
    const char *at = getenv("C23_FAIL_PART");
    char want[C23_PLAN_PART];
    size_t length = 0;

    assert(parts != nullptr);
    if (!at)
        return (true);
    for (at += strspn(at, " "); *at; at += length + strspn(at + length, " ")) {
        length = strcspn(at, " ");
        if (length + 3u > sizeof(want))
            continue;
        want[0] = ' ';
        for (size_t i = 0; i < length; i++)
            want[i + 1u] = at[i];
        want[length + 1u] = ' ';
        want[length + 2u] = '\0';
        if (strstr(parts, want))
            return (true);
    }
    return (false);
}

#endif

/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

plan_wasm.h is plan.h for a wasm module. It has no environment and no library
of C, so the host writes the plan into the area of the module. The plan ends
with a byte 0, and the names of the parts follow it.

===============================================================================
*/
#ifndef C23_PLAN_WASM_H
    #define C23_PLAN_WASM_H

    #include <stdint.h>

    #include "area.h"

[[nodiscard]] static inline char *c23_plan_get(void)
{
    return (c23b_plan);
}

[[nodiscard]] static inline const char *c23_plan_find(const char *all,
    const char *key)
{
    for (; *all; all++) {
        uint32_t n = 0;

        while (key[n] && all[n] == key[n])
            n++;
        if (!key[n])
            return (all + n);
    }
    return (nullptr);
}

static inline void c23_plan_require(bool is_right,
    [[maybe_unused]] const char *said)
{
    if (!is_right)
        __builtin_trap();
}

[[nodiscard]] static inline int64_t c23_plan_get_number(const char *key)
{
    const char *at = c23_plan_find(c23b_plan, key);
    int64_t number = 0;

    while (at && *at >= '0' && *at <= '9')
        number = 10 * number + (*at++ - '0');
    return (number);
}

[[nodiscard]] static inline bool c23_plan_is_for(const char *parts)
{
    const char *part = c23b_plan;

    while (*part)
        part++;
    return (!part[1] || c23_plan_find(parts, part + 1) != nullptr);
}

#endif

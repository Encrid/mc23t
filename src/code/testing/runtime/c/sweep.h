/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

sweep.h lets a test program refuse the calls of its code one after the other,
in 1 run. The first turn refuses the first call of a function, the second turn
the second one:

    uint32_t at = 0;

    do {
        at++;
        sweep_refuse("malloc", at);
        run_the_code();
    } while (sweep_is_refused());

The loop ends when the code makes fewer calls than at. Then no call failed.

The plan is a variable of the environment, because the environment reaches
each shared library of the program. So a wasm module cannot have a sweep. No
other thread may run the code while the plan changes.

SWEEP_PLAN          The size of the plan in bytes.
sweep_set           The system copies the plan, so no text of the program must
                    stay. A program without the macros of the system sees no
                    such name in its headers, so it is declared here.
sweep_stop          Ends the program with 1, or with 2 if nobody can read why.
sweep_plan          Starts a turn, in which each call of the text fails. The
                    text is <function>=<number>, with a space between 2 of
                    them. A function whose results have names takes
                    <function>:<result>=<number>. An empty text refuses
                    nothing. A text that is too long ends the program.
sweep_get_turn      The number of the last turn stands in its plan.
sweep_refuse        Starts a turn for 1 function.
sweep_is_refused    The layer of failing_calls.py writes told=1 into the plan.

===============================================================================
*/
#ifndef SWEEP_H
    #define SWEEP_H

    #include <assert.h>
    #include <stdint.h>
    #include <stdio.h>
    #include <stdlib.h>
    #include <string.h>

    #ifdef _WIN32
int32_t sweep_set(const char *name, const char *text) __asm__("_putenv_s");
    #else
int32_t sweep_set(const char *name, const char *text, int32_t again)
    __asm__("setenv");
    #endif

constexpr int32_t SWEEP_PLAN = 1024;

[[noreturn]] static inline void sweep_stop(const char *reason)
{
    assert(reason);
    exit(printf("%s\n", reason) < 0 ? 2 : 1);
}

[[nodiscard]] static inline uint32_t sweep_get_turn(void)
{
    const char *all = getenv("MTC_FAIL");
    const char *turn = all ? strstr(all, " turn=") : nullptr;

    return (turn ? (uint32_t)strtoul(turn + 6, nullptr, 10) : 0);
}

static inline void sweep_plan(const char *calls)
{
    char plan[SWEEP_PLAN];
    int32_t len;

    assert(calls);
    len = snprintf(plan, sizeof(plan), " turn=%u %s told=0",
        sweep_get_turn() + 1, calls);
    if (len < 0 || len >= SWEEP_PLAN)
        sweep_stop("the plan of the refused calls is too long");
    #ifdef _WIN32
    if (sweep_set("MTC_FAIL", plan) != 0)
        sweep_stop("the system takes no plan of the refused calls");
    #else
    if (sweep_set("MTC_FAIL", plan, 1) != 0)
        sweep_stop("the system takes no plan of the refused calls");
    #endif
}

static inline void sweep_refuse(const char *call, uint32_t at)
{
    char calls[SWEEP_PLAN];
    int32_t len = snprintf(calls, sizeof(calls), "%s=%u", call, at);

    if (len < 0 || len >= SWEEP_PLAN)
        sweep_stop("the name of a refused call is too long");
    sweep_plan(calls);
}

[[nodiscard]] static inline bool sweep_is_refused(void)
{
    const char *all = getenv("MTC_FAIL");

    return (all && strstr(all, " told=1") != nullptr);
}

#endif

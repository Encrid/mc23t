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
sweep_put           putenv keeps the text that it gets, and copies nothing.
sweep_stop          Ends the program with 1, or with 2 if nobody can read why.
sweep_plan          Starts a turn, in which each call of the text fails. The
                    text is <function>=<number>, with a space between 2 of
                    them. A function whose results have names takes
                    <function>:<result>=<number>. An empty text refuses
                    nothing. A text that is too long ends the program.
                    The number of the turn is in 1 source file, so only 1
                    file may call it.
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

int32_t sweep_put(char *text) __asm__("putenv");

constexpr int32_t SWEEP_PLAN = 1024;

[[noreturn]] static inline void sweep_stop(const char *reason)
{
    assert(reason);
    exit(printf("%s\n", reason) < 0 ? 2 : 1);
}

static inline void sweep_plan(const char *calls)
{
    static char plan[SWEEP_PLAN];
    static uint32_t turn;
    int32_t len;

    assert(calls);
    turn++;
    len = snprintf(plan, sizeof(plan), "C23_FAIL= turn=%u %s told=0", turn,
        calls);
    if (len < 0 || len >= SWEEP_PLAN)
        sweep_stop("the plan of the refused calls is too long");
    if (sweep_put(plan) != 0)
        sweep_stop("the system takes no plan of the refused calls");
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
    const char *all = getenv("C23_FAIL");

    return (all && strstr(all, " told=1") != nullptr);
}

#endif

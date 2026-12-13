/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <errno.h>
#include <pthread.h>

#include "typed.h"

static void *run(void *arg)
{
    return (arg);
}

int thread_started(void)
{
    static int held;
    pthread_t thread;

    if (pthread_create(&thread, nullptr, run, &held))
        return (-1);
    pthread_join(thread, nullptr);
    return (0);
}

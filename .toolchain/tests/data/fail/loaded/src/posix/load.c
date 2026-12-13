/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <dlfcn.h>
#include <sys/types.h>
#include <unistd.h>

#include "loaded.h"

int pid_loaded(void)
{
    pid_t (*run)(void) = (pid_t (*)(void))dlsym(RTLD_DEFAULT, "getpid");

    if (!run)
        return (-1);
    return (run() < 1 ? -1 : 0);
}

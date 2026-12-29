/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdio.h>

#include "loaded.h"

static int said(const char *text, int status)
{
    puts(text);
    return (status);
}

int main(void)
{
    if (pid_loaded() < 0)
        return (said("no id", 1));
    return (said("one id through a pointer", 0));
}
